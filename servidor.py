# ============================================================
#  API Flask - Digital Twin Fábrica Inteligente
#  Proyecto 2 - Informática Gráfica
# ============================================================

# Importamos Flask (el framework web) y utilidades:
#   - Flask        : la clase principal para crear la app
#   - jsonify      : convierte un dict de Python a respuesta JSON
#   - request      : permite leer datos enviados por el cliente (POST)
from flask import Flask, jsonify, request
from flask_cors import CORS   # permite que Unity (u otro origen) consuma la API
from datetime import datetime

# Creamos la aplicación Flask. __name__ ayuda a Flask a localizar recursos.
app = Flask(__name__)
CORS(app)  # habilita CORS para todos los endpoints

# ------------------------------------------------------------
#  ESTADO GLOBAL DE LA FÁBRICA
#  Esto simula una "base de datos" en memoria.
#  En un proyecto real estaría en una BD o vendría de sensores.
# ------------------------------------------------------------
estado_fabrica = {
    "puerta": {
        "estado": "cerrada",           # abierta | cerrada | bloqueada | denegado
        "ultimo_acceso": None,         # timestamp del último acceso
        "usuario": None                # último usuario que pasó (RFID/tag)
    },
    "prensa": {
        "estado": "apagada",           # apagada | encendida | trabajando | error | mantenimiento
        "ciclos": 0,                   # nº de ciclos realizados
        "error": False
    },
    "generador": {
        "estado": "normal",            # normal | bajo | critico
        "nivel_energia": 100,          # 0-100 (%)
        "consumo": 0.0                 # kW actuales
    },
    "alarma": {
        "activa": False,               # True/False -> bloquea puerta, luces rojas
        "nivel": "verde",              # verde | naranja | rojo
        "mensaje": ""
    }
}

# ============================================================
#  ENDPOINTS GET  -> los consume Unity con UnityWebRequest.Get
# ============================================================

@app.route("/", methods=["GET"])
def home():
    """Endpoint raíz: comprueba que la API está viva."""
    return jsonify({
        "api": "Digital Twin Fábrica",
        "version": "1.0",
        "estado": "online"
    })


@app.route("/estado", methods=["GET"])
def estado_general():
    """Devuelve TODO el estado de la fábrica de una sola vez.
       Útil si el scriptAPI.cs quiere una sola corrutina que actualice todo."""
    return jsonify(estado_fabrica)


@app.route("/puerta", methods=["GET"])
def get_puerta():
    """Estado de la puerta industrial. Lo consume Puerta.cs / SensorPuerta.cs."""
    return jsonify(estado_fabrica["puerta"])


@app.route("/prensa", methods=["GET"])
def get_prensa():
    """Estado de la prensa hidráulica. Lo consume PrensaHidraulica.cs."""
    return jsonify(estado_fabrica["prensa"])


@app.route("/generador", methods=["GET"])
def get_generador():
    """Nivel energético y estado del generador. Lo consume Generador.cs."""
    return jsonify(estado_fabrica["generador"])


@app.route("/alerta", methods=["GET"])
def get_alerta():
    """Alerta general de la fábrica (idéntico al ejemplo del profesor)."""
    return jsonify({
        "actual": {
            "nivel": estado_fabrica["alarma"]["nivel"],
            "proxima": 1 if estado_fabrica["alarma"]["activa"] else 0,
            "mensaje": estado_fabrica["alarma"]["mensaje"]
        }
    })


# ============================================================
#  ENDPOINTS POST -> permiten cambiar el estado desde fuera
#  (Postman, panel web, otra parte de tu Unity, etc.)
# ============================================================

@app.route("/puerta", methods=["POST"])
def set_puerta():
    """Cambia el estado de la puerta. Body JSON:
       { "estado": "abierta" | "cerrada" | "bloqueada" | "denegado",
         "usuario": "tag_12345" }"""
    data = request.get_json(silent=True) or {}
    nuevo = data.get("estado")
    if nuevo not in ["abierta", "cerrada", "bloqueada", "denegado"]:
        return jsonify({"error": "estado inválido"}), 400

    estado_fabrica["puerta"]["estado"] = nuevo
    if nuevo == "abierta":
        estado_fabrica["puerta"]["ultimo_acceso"] = datetime.now().isoformat()
        estado_fabrica["puerta"]["usuario"] = data.get("usuario", "desconocido")
    return jsonify(estado_fabrica["puerta"])


@app.route("/prensa", methods=["POST"])
def set_prensa():
    """Cambia el estado de la prensa. Body JSON:
       { "estado": "trabajando", "ciclos": 12, "error": false }"""
    data = request.get_json(silent=True) or {}
    if "estado" in data:
        if data["estado"] not in ["apagada", "encendida", "trabajando", "error", "mantenimiento"]:
            return jsonify({"error": "estado inválido"}), 400
        estado_fabrica["prensa"]["estado"] = data["estado"]
        estado_fabrica["prensa"]["error"] = (data["estado"] == "error")
    if "ciclos" in data:
        estado_fabrica["prensa"]["ciclos"] = int(data["ciclos"])
    if "error" in data:
        estado_fabrica["prensa"]["error"] = bool(data["error"])
    return jsonify(estado_fabrica["prensa"])


@app.route("/prensa/ciclo", methods=["POST"])
def sumar_ciclo():
    """Incrementa en 1 el contador de ciclos (lo llama PrensaHidraulica
       cada vez que termina la corrutina ProcesoPrensa)."""
    estado_fabrica["prensa"]["ciclos"] += 1
    return jsonify(estado_fabrica["prensa"])


@app.route("/generador", methods=["POST"])
def set_generador():
    """Cambia el nivel de energía y recalcula automáticamente el estado.
       Body JSON: { "nivel_energia": 30, "consumo": 4.5 }"""
    data = request.get_json(silent=True) or {}
    if "nivel_energia" in data:
        nivel = max(0, min(100, float(data["nivel_energia"])))
        estado_fabrica["generador"]["nivel_energia"] = nivel
        # Misma lógica que Generador.cs (ActualizarEstado)
        if nivel > 50:
            estado_fabrica["generador"]["estado"] = "normal"
        elif nivel > 25:
            estado_fabrica["generador"]["estado"] = "bajo"
        else:
            estado_fabrica["generador"]["estado"] = "critico"
    if "consumo" in data:
        estado_fabrica["generador"]["consumo"] = float(data["consumo"])
    return jsonify(estado_fabrica["generador"])


@app.route("/alerta", methods=["POST"])
def set_alerta():
    """Activa/desactiva la alarma global. Body JSON:
       { "activa": true, "nivel": "rojo", "mensaje": "Temperatura crítica" }"""
    data = request.get_json(silent=True) or {}
    if "activa" in data:
        estado_fabrica["alarma"]["activa"] = bool(data["activa"])
    if "nivel" in data and data["nivel"] in ["verde", "naranja", "rojo"]:
        estado_fabrica["alarma"]["nivel"] = data["nivel"]
    if "mensaje" in data:
        estado_fabrica["alarma"]["mensaje"] = str(data["mensaje"])

    # Si se activa alarma roja -> la puerta se bloquea automáticamente
    if estado_fabrica["alarma"]["activa"] and estado_fabrica["alarma"]["nivel"] == "rojo":
        estado_fabrica["puerta"]["estado"] = "bloqueada"

    return jsonify(estado_fabrica["alarma"])


@app.route("/reset", methods=["POST"])
def reset():
    """Devuelve la fábrica al estado inicial (útil al reiniciar la escena Unity)."""
    estado_fabrica["puerta"] = {"estado": "cerrada", "ultimo_acceso": None, "usuario": None}
    estado_fabrica["prensa"] = {"estado": "apagada", "ciclos": 0, "error": False}
    estado_fabrica["generador"] = {"estado": "normal", "nivel_energia": 100, "consumo": 0.0}
    estado_fabrica["alarma"] = {"activa": False, "nivel": "verde", "mensaje": ""}
    return jsonify(estado_fabrica)


# ============================================================
#  ARRANQUE DEL SERVIDOR
# ============================================================
if __name__ == "__main__":
    # host="0.0.0.0" permite que Unity en otra máquina (o Render) lo alcance.
    # Si solo lo usas en tu propio PC puedes dejar "127.0.0.1".
    app.run(host="0.0.0.0", port=5000, debug=True)