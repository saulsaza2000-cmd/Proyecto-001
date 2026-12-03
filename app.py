
# MathTutor AI - Entregable final
# E5.2 - Interfaz grafica con Streamlit

import streamlit as st
import requests
import os
import json

# Configuracion general

st.set_page_config(
    page_title="MathTutor AI",
    page_icon="🎓",
    layout="centered"
)

# Conexion con la API REST

API_URL = os.getenv("MATHTUTOR_API_URL")

if not API_URL:
    try:
        API_URL = st.secrets["MATHTUTOR_API_URL"]
    except (FileNotFoundError, KeyError):
        API_URL = "http://127.0.0.1:5000"

API_URL = API_URL.rstrip("/")


# Inicializacion de la memoria

def mensaje_inicial():

    return [{
        "rol": "assistant",
        "contenido": (
            "¡Hola! Soy MathTutor AI, tu asistente "
            "para el aprendizaje de las matemáticas. "
            "¿Qué vamos a estudiar hoy?"
        )
    }]


if "historial" not in st.session_state:
    st.session_state.historial = mensaje_inicial()

if "estado_agente" not in st.session_state:
    st.session_state.estado_agente = None


# Panel lateral

with st.sidebar:

    st.title("🎓 MathTutor AI")

    st.caption("Asistente inteligente de matemáticas")

    st.divider()

    st.subheader("Panel de estudio")

    estado = st.session_state.estado_agente or {}

    tema = estado.get("tema_actual")

    st.write("**Tema actual:**")

    if tema:
        st.info(tema.capitalize())
    else:
        st.caption("Sin tema seleccionado")

    st.divider()

    st.subheader("¿Qué puedes hacer?")

    st.write("📖 Solicitar explicaciones")
    st.write("✏️ Practicar ejercicios")
    st.write("💡 Solicitar pistas")
    st.write("🧮 Aprender paso a paso")
    st.write("📷 Identificar símbolos matemáticos")

    st.divider()

    if st.button(
        "Nueva conversación",
        key="reiniciar",
        use_container_width=True
    ):

        st.session_state.historial = mensaje_inicial()

        st.session_state.estado_agente = None

        st.rerun()

    st.caption(
        "Proyecto educativo | MathTutor AI v1.0"
    )


# Encabezado principal

st.title("MathTutor AI")

st.caption(
    "Aprende, practica y desarrolla "
    "tu autonomía matemática."
)

st.divider()


# Mostrar historial conversacional

for mensaje in st.session_state.historial:

    with st.chat_message(mensaje["rol"]):

        st.markdown(mensaje["contenido"])

        if mensaje.get("metodo"):

            st.caption(
                "Método: " + str(mensaje["metodo"])
            )


# Comunicacion con Flask

def consultar_api(texto, archivo=None):

    estado = st.session_state.estado_agente

    if archivo is None:

        respuesta = requests.post(
            f"{API_URL}/api/chat",
            json={
                "texto": texto,
                "estado": estado
            },
            timeout=60
        )

    else:

        respuesta = requests.post(
            f"{API_URL}/api/imagen",
            files={
                "imagen": (
                    archivo.name,
                    archivo.getvalue(),
                    archivo.type
                )
            },
            data={
                "texto": texto,
                "estado": json.dumps(estado)
            },
            timeout=60
        )

    respuesta.raise_for_status()

    return respuesta.json()


# Entrada de texto e imagenes

consulta = st.chat_input(
    "Escribe tu consulta o adjunta un símbolo...",
    accept_file=True,
    file_type=["png", "jpg", "jpeg"],
    max_chars=2000
)

if consulta:

    texto = consulta.text.strip()

    archivo = (
        consulta.files[0]
        if consulta.files
        else None
    )

    if archivo is not None and archivo.size > 4 * 1024 * 1024:

        st.error(
            "La imagen debe pesar menos de 4 MB."
        )

    elif texto or archivo is not None:

        try:

            with st.spinner(
                "MathTutor AI está procesando tu consulta..."
            ):

                resultado = consultar_api(
                    texto,
                    archivo
                )

            contenido = texto

            if archivo is not None:

                contenido += (
                    "\n\n📎 Símbolo matemático adjunto."
                )

            st.session_state.historial.append({
                "rol": "user",
                "contenido": contenido
            })

            st.session_state.historial.append({
                "rol": "assistant",
                "contenido": resultado["respuesta"],
                "metodo": resultado.get("metodo")
            })

            st.session_state.estado_agente = (
                resultado["estado"]
            )

            st.rerun()

        except requests.exceptions.Timeout:

            st.error(
                "El asistente tardó demasiado en responder. "
                "Intenta nuevamente."
            )

        except requests.exceptions.ConnectionError:

            st.error(
                "No se pudo conectar con MathTutor AI. "
                "Verifica que la API esté activa."
            )

        except requests.exceptions.HTTPError:

            st.error(
                "La consulta no pudo ser procesada. "
                "Revisa los datos enviados."
            )

        except (ValueError, KeyError):

            st.error(
                "Se recibió una respuesta inválida "
                "del asistente."
            )
