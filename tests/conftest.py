"""
tests/conftest.py — Configuración compartida de pytest
======================================================
Garantiza que exista una única instancia de QApplication viva durante
toda la sesión de pruebas. Sin ella, crear widgets (QWidget/QDialog)
después de que el recolector de basura destruye la app local de un test
previo provoca un fallo nativo (qFatal) en Qt.
"""

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest


@pytest.fixture(scope="session", autouse=True)
def app_qt():
    from PyQt6.QtWidgets import QApplication
    try:
        from PyQt6.QtWebEngineWidgets import QWebEngineView  # noqa: F401
    except ImportError:
        pass
    app = QApplication.instance() or QApplication([])
    yield app
