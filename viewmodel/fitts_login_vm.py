"""
fitts_login_vm.py — ViewModel para la pantalla de inicio y bienvenida
=====================================================================
Hereda de QObject, recibe la vista y el modelo.
Maneja los eventos de selección de rol (Tester / Usuario) y emite
señales hacia el controlador de navegación.
"""
from PyQt6.QtCore import QObject, pyqtSignal


class FittsLoginViewModel(QObject):
    solicitar_tester = pyqtSignal()
    solicitar_usuario = pyqtSignal()
    login_exitoso = pyqtSignal()

    def __init__(self, view, model=None):
        super().__init__()
        self.view = view
        self.model = model

        # Conectar señales de la vista
        if hasattr(self.view, "tester_solicitado"):
            self.view.tester_solicitado.connect(self._on_solicitar_tester)
        if hasattr(self.view, "usuario_solicitado"):
            self.view.usuario_solicitado.connect(self._on_solicitar_usuario)

    def _on_solicitar_tester(self):
        self.solicitar_tester.emit()

    def _on_solicitar_usuario(self):
        self.solicitar_usuario.emit()

