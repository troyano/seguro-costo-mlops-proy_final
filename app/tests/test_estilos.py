"""Pruebas de la hoja de estilos y del tema."""

import tomllib
from pathlib import Path

from seguro_ui.styles import CSS_PATH, read_css

RAIZ = Path(__file__).parents[1]


def test_css_existe_y_define_paleta_y_cabecera() -> None:
    css = read_css()
    assert CSS_PATH.name == "styles.css"
    for clave in ("--dx-blue: #5657ec", "--dx-lime: #e3ea55", "--dx-primary: #8586f7", ".dx-hero"):
        assert clave in css


def test_tema_streamlit() -> None:
    config = tomllib.loads((RAIZ / ".streamlit" / "config.toml").read_text(encoding="utf-8"))
    assert config["theme"]["base"] == "dark"
    assert config["theme"]["primaryColor"] == "#8586F7"
    assert config["theme"]["backgroundColor"] == "#0C0C14"
