
# MathTutor AI - Entregable final
# Bloque 22.1: Agente inteligente reactivo

import json
import re
import unicodedata
import joblib
import numpy as np
import tensorflow as tf

from pathlib import Path
from PIL import Image
from nltk.tokenize import wordpunct_tokenize
from nltk.stem import SnowballStemmer


class AgenteMathTutor:

    def __init__(self, carpeta=None):

        carpeta = Path(carpeta) if carpeta is not None else Path(__file__).resolve().parent

        with open(
            carpeta / "configuracion.json",
            encoding="utf-8"
        ) as archivo:
            self.config = json.load(archivo)

        self.svm = joblib.load(
            carpeta / "modelo_svm.joblib"
        )

        self.vectorizador = joblib.load(
            carpeta / "vectorizador_tfidf.joblib"
        )

        self.modelo_visual = tf.keras.models.load_model(
            carpeta / "mathtutor_efficientnet.keras",
            compile=False
        )

        self.conocimiento = self.config["base_conocimiento"]
        self.clases = self.config["clases_visuales"]
        self.intenciones = self.config["intenciones"]
        self.alias = self.config["temas_alias"]
        self.stopwords = set(self.config["palabras_vacias"])
        self.stemmer = SnowballStemmer("spanish")

    @staticmethod
    def estado_inicial():

        return {
            "tema_actual": None,
            "paso_actual": 0,
            "ejercicio_activo": False,
            "pistas_solicitadas": 0
        }

    def normalizar(self, texto):

        texto = unicodedata.normalize(
            "NFD", texto.lower()
        )

        return "".join(
            c for c in texto
            if unicodedata.category(c) != "Mn"
        )

    def preprocesar(self, texto):

        tokens = wordpunct_tokenize(
            self.normalizar(texto)
        )

        return " ".join(
            self.stemmer.stem(palabra)
            for palabra in tokens
            if palabra.isalpha()
            and palabra not in self.stopwords
        )

    def detectar_tema(self, texto):

        texto = self.normalizar(texto)
        coincidencias = []

        for tema, palabras in self.alias.items():

            for palabra in palabras:

                patron = r"\b" + re.escape(palabra) + r"\b"

                if re.search(patron, texto):
                    coincidencias.append(
                        (tema, len(palabra))
                    )

        if coincidencias:
            return max(
                coincidencias,
                key=lambda x: x[1]
            )[0]

        return None

    def detectar_intencion(self, texto):

        texto = self.normalizar(texto)

        # Prioridad para las reglas conversacionales

        orden = [
            "pista", "practica", "orientacion",
            "explicacion", "despedida", "saludo"
        ]

        for intencion in orden:

            for frase in self.intenciones[intencion]:

                patron = r"\b" + re.escape(frase) + r"\b"

                if re.search(patron, texto):
                    return intencion, "Reglas"

        # SVM como mecanismo complementario

        vector = self.vectorizador.transform([
            self.preprocesar(texto)
        ])

        if vector.nnz == 0:
            return "desconocida", "Respaldo"

        return str(self.svm.predict(vector)[0]), "SVM"

    def clasificar_imagen(self, imagen):

        imagen = imagen.convert("RGB")

        imagen = imagen.resize(
            tuple(self.config["tamano_imagen"]),
            Image.Resampling.BILINEAR
        )

        arreglo = np.asarray(
            imagen,
            dtype=np.float32
        )

        prediccion = self.modelo_visual.predict(
            arreglo[np.newaxis, ...],
            verbose=0
        )[0]

        indice = int(np.argmax(prediccion))

        simbolos = {
            "suma": "+",
            "resta": "-",
            "multiplicacion": "×",
            "division": "÷"
        }

        categoria = self.clases[indice]

        return {
            "categoria": categoria,
            "simbolo": simbolos.get(categoria, ""),
            "puntuacion": float(prediccion[indice])
        }

    def procesar(self, texto="", imagen=None, estado=None):

        estado = (
            dict(estado)
            if estado is not None
            else self.estado_inicial()
        )

        resultado_visual = None

        def salida(respuesta, intencion, metodo):

            return {
                "respuesta": respuesta,
                "intencion": intencion,
                "metodo": metodo,
                "estado": estado,
                "resultado_visual": resultado_visual
            }

        # Procesamiento de imagenes

        if imagen is not None:

            resultado_visual = self.clasificar_imagen(imagen)

            if resultado_visual["puntuacion"] < 0.70:

                return salida(
                    "No pude identificar el simbolo con suficiente claridad.",
                    "desconocida",
                    "EfficientNetB0"
                )

            estado = self.estado_inicial()

            estado["tema_actual"] = (
                resultado_visual["categoria"]
            )

            if not texto.strip():

                tema = estado["tema_actual"]

                return salida(
                    "Operacion identificada: "
                    + tema.capitalize()
                    + "\n"
                    + self.conocimiento[tema]["explicacion"]
                    + "\nPuedes solicitar un ejercicio o una pista.",
                    "reconocimiento_visual",
                    "EfficientNetB0"
                )

        # Procesamiento de texto

        texto_normalizado = self.normalizar(
            texto
        ).strip(" ¿?¡!.")

        if texto_normalizado in [
            "reiniciar", "cancelar", "salir"
        ]:

            estado = self.estado_inicial()

            return salida(
                "Conversacion reiniciada.",
                "reinicio",
                "Reglas"
            )

        if texto_normalizado in [
            "siguiente", "siguiente paso", "continuar"
        ]:

            if not estado["ejercicio_activo"]:

                return salida(
                    "Primero debemos iniciar un ejercicio guiado.",
                    "orientacion",
                    "Reglas"
                )

            tema = estado["tema_actual"]
            pasos = self.conocimiento[tema]["pasos"]

            estado["paso_actual"] += 1
            estado["pistas_solicitadas"] = 0

            indice = estado["paso_actual"]

            if indice >= len(pasos):

                estado["ejercicio_activo"] = False

                return salida(
                    "Procedimiento finalizado. Comprueba tu resultado.",
                    "orientacion",
                    "Reglas"
                )

            return salida(
                f"Paso {indice + 1}: {pasos[indice]}"
                + "\nEscribe 'siguiente paso' cuando estes listo.",
                "orientacion",
                "Reglas"
            )

        intencion, metodo = self.detectar_intencion(texto)

        if intencion == "saludo":

            return salida(
                "Hola, soy MathTutor AI. "
                "Puedo explicarte matematicas, darte pistas "
                "y ayudarte a practicar.",
                intencion,
                metodo
            )

        if intencion == "despedida":

            estado = self.estado_inicial()

            return salida(
                "Hasta pronto. Recuerda seguir practicando.",
                intencion,
                metodo
            )

        tema_detectado = self.detectar_tema(texto)

        if tema_detectado is not None:

            if tema_detectado != estado["tema_actual"]:

                estado = self.estado_inicial()
                estado["tema_actual"] = tema_detectado

        tema = estado["tema_actual"]

        if intencion == "desconocida":

            if tema_detectado and texto_normalizado in self.alias[tema_detectado]:
                intencion = "explicacion"
                metodo = "Reglas"

            else:
                return salida(
                    "No comprendi tu consulta. "
                    "Intenta reformularla.",
                    intencion,
                    metodo
                )

        if tema is None:

            return salida(
                "Sobre que tema necesitas ayuda?\n"
                + ", ".join(self.conocimiento.keys()),
                intencion,
                metodo
            )

        datos = self.conocimiento[tema]

        if intencion == "explicacion":

            respuesta = (
                datos["explicacion"]
                + "\nEjemplo: "
                + datos["ejemplo"]
            )

        elif intencion == "practica":

            estado["ejercicio_activo"] = False
            estado["paso_actual"] = 0
            estado["pistas_solicitadas"] = 0

            respuesta = (
                datos["ejercicio"]
                + "\nIntenta resolverlo por tu cuenta. "
                + "Puedes solicitar una pista."
            )

        elif intencion == "orientacion":

            estado["ejercicio_activo"] = True
            estado["paso_actual"] = 0
            estado["pistas_solicitadas"] = 0

            respuesta = (
                datos["ejercicio"]
                + "\nVamos a resolverlo juntos."
                + "\nPaso 1: "
                + datos["pasos"][0]
                + "\nEscribe 'siguiente paso' para continuar."
            )

        elif intencion == "pista":

            estado["pistas_solicitadas"] += 1
            nivel = estado["pistas_solicitadas"]

            if nivel == 1 and estado["paso_actual"] == 0:

                respuesta = "Pista: " + datos["pista"]

            elif nivel <= 2 and estado["ejercicio_activo"]:

                respuesta = (
                    "Concentremonos en este paso: "
                    + datos["pasos"][estado["paso_actual"]]
                )

            else:

                respuesta = (
                    "Revisa este ejemplo similar: "
                    + datos["ejemplo"]
                )

        else:

            respuesta = "Puedes solicitar ayuda matematica."

        return salida(respuesta, intencion, metodo)
