"""
view/fitts_usuario_view.py — Redirección al Módulo Usuario Web
==============================================================
La modalidad de escritorio basada en imágenes y capturas fijas fue eliminada.
Esta vista delega directamente en FittsWebUsuarioView.
"""

from view.fitts_web_usuario_view import (
    FittsWebUsuarioView as FittsUsuarioView,
)
from config.theme import ESTILO_APP as ESTILO

__all__ = ["FittsUsuarioView", "ESTILO"]
