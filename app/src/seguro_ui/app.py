"""Interfaz Streamlit: formulario, costo estimado y últimas predicciones."""

from html import escape
from typing import Any

import streamlit as st

from seguro_ui import client
from seguro_ui.config import get_api_url, get_timeout
from seguro_ui.formato import FUMA, REGION, SEXO, armar_payload, filas_tabla, formatear_costo
from seguro_ui.styles import inject_styles

LIMITE_TABLA = 10


def _hero(ambiente: str | None, version: str | None) -> str:
    if ambiente is None:
        derecha = (
            "<strong>API no disponible</strong><span>No se pudo leer el estado del servicio.</span>"
        )
    else:
        derecha = (
            f"<strong>Ambiente: {escape(ambiente)}</strong>"
            f"<span>Versión del modelo: {escape(version or '?')}</span>"
        )
    return (
        '<header class="dx-hero">'
        '<div class="dx-hero-a"><div class="dx-eyebrow">MLOps · Proyecto final</div>'
        "<h1>Estimación del costo médico anual</h1></div>"
        f'<div class="dx-hero-b">{derecha}</div></header>'
    )


def _encabezado(api_url: str) -> None:
    try:
        estado = client.health(api_url, timeout=get_timeout())
    except client.ApiError:
        st.markdown(_hero(None, None), unsafe_allow_html=True)
        st.warning("La API no está disponible en este momento. Intenta de nuevo más tarde.")
        return
    ambiente, version = str(estado.get("ambiente", "?")), str(estado.get("version_modelo", "?"))
    st.markdown(_hero(ambiente, version), unsafe_allow_html=True)


def _estimar(api_url: str, payload: dict[str, Any]) -> None:
    ss = st.session_state
    ss.errores = []
    try:
        ss.resultado = client.predecir(api_url, payload, timeout=get_timeout())
    except client.ApiValidationError as exc:
        ss.resultado, ss.errores = None, exc.messages
    except client.ApiError as exc:
        ss.resultado, ss.errores = None, [str(exc)]


def _formulario(api_url: str) -> None:
    with st.form("asegurado"):
        c1, c2, c3 = st.columns(3)
        edad = c1.number_input("Edad", min_value=18, max_value=64, value=30, step=1, key="edad")
        sexo = c2.selectbox("Sexo", list(SEXO), key="sexo")
        imc = c3.number_input(
            "IMC", min_value=15.0, max_value=55.0, value=25.0, step=0.1, format="%.1f", key="imc"
        )
        c4, c5, c6 = st.columns(3)
        hijos = c4.number_input("Hijos", min_value=0, max_value=5, value=0, step=1, key="hijos")
        fuma = c5.selectbox("¿Fuma?", list(FUMA), index=1, key="fuma")
        region = c6.selectbox("Región", list(REGION), key="region")
        enviar = st.form_submit_button("Estimar costo", type="primary")
    if enviar and sexo and fuma and region:
        _estimar(api_url, armar_payload(int(edad), sexo, float(imc), int(hijos), fuma, region))


def _resultado() -> None:
    ss = st.session_state
    if ss.errores:
        st.error("\n".join(f"- {m}" for m in ss.errores))
    resultado: dict[str, Any] | None = ss.resultado
    if resultado is None:
        return
    st.subheader("Costo estimado")
    st.metric("Costo médico anual", formatear_costo(float(resultado["costo_estimado"])))
    st.caption(
        f"Modelo {resultado.get('version_modelo', '?')} · "
        f"ambiente {resultado.get('ambiente', '?')} · "
        f"latencia {resultado.get('latencia_ms', '?')} ms"
    )


def _tabla(api_url: str) -> None:
    st.subheader("Últimas predicciones")
    try:
        filas = client.predicciones(api_url, LIMITE_TABLA, timeout=get_timeout())
    except client.ApiError as exc:
        st.warning(f"No se pudo cargar la tabla: {exc}")
        return
    if not filas:
        st.info("Aún no hay predicciones registradas.")
        return
    st.dataframe(filas_tabla(filas), hide_index=True, width="stretch")


def main() -> None:
    st.set_page_config(page_title="Costo médico anual", page_icon="🩺")
    inject_styles()
    st.session_state.setdefault("resultado", None)
    st.session_state.setdefault("errores", [])
    api_url = get_api_url()
    # El formulario se procesa antes de la tabla para que la nueva predicción aparezca ya.
    _encabezado(api_url)
    _formulario(api_url)
    _resultado()
    _tabla(api_url)


main()
