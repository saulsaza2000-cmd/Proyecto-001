from monitoreo import registrar_monitoreo
from preprocesamiento import preprocesar_simbolo

# MathTutor AI - Entregable final
# E 4.1 - API REST con Flask

from flask import Flask, request, jsonify
from agente import AgenteMathTutor
from PIL import Image
from io import BytesIO
from threading import Lock

import json


def crear_app(agente=None):

    app = Flask(__name__)

    app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024

    if agente is None:
        agente = AgenteMathTutor()

    bloqueo = Lock()

    # Validacion del estado conversacional

    def validar_estado(estado):

        if estado is None:
            return agente.estado_inicial()

        inicial = agente.estado_inicial()

        if not isinstance(estado, dict):
            raise ValueError("Estado invalido.")

        if set(estado) != set(inicial):
            raise ValueError("Estado incompleto o invalido.")

        tema = estado["tema_actual"]

        if tema is not None:

            if not isinstance(tema, str):
                raise ValueError("Tema invalido.")

            if tema not in agente.conocimiento:
                raise ValueError("Tema no disponible.")

        for campo in ["paso_actual", "pistas_solicitadas"]:

            if type(estado[campo]) is not int:
                raise ValueError("Estado invalido.")

            if estado[campo] < 0:
                raise ValueError("Estado invalido.")

        if type(estado["ejercicio_activo"]) is not bool:
            raise ValueError("Estado invalido.")

        if estado["ejercicio_activo"]:

            if tema is None:
                raise ValueError("Falta el tema del ejercicio.")

            if estado["paso_actual"] >= len(
                agente.conocimiento[tema]["pasos"]
            ):
                raise ValueError("Paso invalido.")

        return estado

    # Endpoint 1: Estado del servicio

    @app.get("/api/salud")
    def salud():

        return jsonify({
            "sistema": "MathTutor AI",
            "estado": "activo",
            "version": "1.0",
            "temas_disponibles": len(agente.conocimiento),
            "categorias_visuales": agente.clases
        })

    # Endpoint 2: Procesamiento conversacional

    @app.post("/api/chat")
    def chat():

        datos = request.get_json(silent=True)

        if not isinstance(datos, dict):
            return jsonify({
                "error": "Se requiere una solicitud JSON."
            }), 400

        texto = datos.get("texto", "")

        if not isinstance(texto, str) or not texto.strip():
            return jsonify({
                "error": "Debes introducir un mensaje."
            }), 400

        if len(texto) > 2000:
            return jsonify({
                "error": "Mensaje demasiado largo."
            }), 400

        try:

            estado = validar_estado(datos.get("estado"))

            with bloqueo:
                resultado = agente.procesar(
                    texto=texto,
                    estado=estado
                )

            return jsonify(resultado)

        except ValueError:
            return jsonify({
                "error": "Datos de conversacion invalidos."
            }), 400

        except Exception:

            app.logger.error("Error en procesamiento textual.")

            return jsonify({
                "error": "Error interno del asistente."
            }), 500

    # Endpoint 3: Procesamiento de imagenes

    @app.post("/api/imagen")
    def imagen():

        archivo = request.files.get("imagen")

        if archivo is None or not archivo.filename:

            return jsonify({
                "error": "No se recibio ninguna imagen."
            }), 400

        try:

            imagen_recibida = Image.open(
                BytesIO(archivo.read())
            )

            if imagen_recibida.format not in ["PNG", "JPEG"]:
                raise ValueError("Formato no admitido.")

            if imagen_recibida.width * imagen_recibida.height > 16000000:
                raise ValueError("Imagen demasiado grande.")

            imagen_recibida = preprocesar_simbolo(imagen_recibida)

            estado = validar_estado(
                json.loads(
                    request.form.get("estado", "null")
                )
            )

            texto = request.form.get("texto", "")

            if len(texto) > 2000:
                raise ValueError("Mensaje demasiado largo.")

        except Exception:

            return jsonify({
                "error": "Imagen o datos invalidos."
            }), 400

        try:

            with bloqueo:
                resultado = agente.procesar(
                    texto=texto,
                    imagen=imagen_recibida,
                    estado=estado
                )

            return jsonify(resultado)

        except Exception:

            app.logger.error("Error en procesamiento visual.")

            return jsonify({
                "error": "No fue posible procesar la imagen."
            }), 500

    # Manejo de archivos demasiado grandes

    @app.errorhandler(413)
    def archivo_grande(error):

        return jsonify({
            "error": "El archivo supera el limite permitido."
        }), 413

    registrar_monitoreo(app)

    return app


if __name__ == "__main__":

    app = crear_app()

    app.run(
        host="0.0.0.0",
        port=5000,
        debug=False
    )
