
# MathTutor AI - Entregable final
# E6.4.1 - Modulo de monitoreo

from flask import request, g
from datetime import datetime, timezone
from pathlib import Path
from logging.handlers import RotatingFileHandler

import time
import logging
import json


def registrar_monitoreo(app):

    carpeta = Path(__file__).resolve().parent

    carpeta_logs = carpeta / "logs"
    carpeta_logs.mkdir(exist_ok=True)

    ruta_log = carpeta_logs / "monitoreo.jsonl"

    logger = logging.getLogger("mathtutor.monitoreo")

    logger.setLevel(logging.INFO)
    logger.propagate = False

    if not logger.handlers:

        manejador = RotatingFileHandler(
            ruta_log,
            maxBytes=2000000,
            backupCount=3,
            encoding="utf-8"
        )

        manejador.setFormatter(
            logging.Formatter("%(message)s")
        )

        logger.addHandler(manejador)

    @app.before_request
    def iniciar_medicion():

        g.inicio_solicitud = time.perf_counter()

    @app.after_request
    def registrar_solicitud(respuesta):

        inicio = getattr(
            g,
            "inicio_solicitud",
            time.perf_counter()
        )

        duracion = round(
            (time.perf_counter() - inicio) * 1000,
            2
        )

        registro = {
            "fecha": datetime.now(
                timezone.utc
            ).isoformat(),

            "servicio": (
                request.url_rule.rule
                if request.url_rule
                else "desconocido"
            ),

            "metodo": request.method,

            "codigo_http": respuesta.status_code,

            "tiempo_ms": duracion,

            "exitoso": (
                200 <= respuesta.status_code < 400
            )
        }

        logger.info(
            json.dumps(
                registro,
                ensure_ascii=False
            )
        )

        return respuesta

    return app
