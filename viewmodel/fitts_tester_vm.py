"""
viewmodel/fitts_tester_vm.py — Redirección al ViewModel Tester Web
==================================================================
La modalidad de escritorio basada en imágenes fue eliminada.
Delega directamente en FittsWebTesterViewModel.
"""

from viewmodel.fitts_web_tester_vm import (
    FittsWebTesterViewModel as FittsTesterViewModel,
)

__all__ = ["FittsTesterViewModel"]
