"""
viewmodel/fitts_usuario_vm.py — Redirección al ViewModel Usuario Web
====================================================================
La modalidad de escritorio basada en imágenes fue eliminada.
Delega directamente en FittsWebUsuarioViewModel.
"""

from viewmodel.fitts_web_usuario_vm import (
    FittsWebUsuarioViewModel as FittsUsuarioViewModel,
)

__all__ = ["FittsUsuarioViewModel"]
