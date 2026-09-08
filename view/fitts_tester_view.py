"""
view/fitts_tester_view.py — Redirección al Módulo Tester Web
============================================================
La modalidad de escritorio basada en imágenes y capturas fijas fue eliminada.
Esta vista delega directamente en FittsWebTesterView.
"""

from view.fitts_web_tester_view import (
    FittsWebTesterView as FittsTesterView,
    TarjetaMetrica,
)
from config.theme import ESTILO_APP as ESTILO

TesterWindow = FittsTesterView

__all__ = ["FittsTesterView", "TesterWindow", "TarjetaMetrica", "ESTILO"]
