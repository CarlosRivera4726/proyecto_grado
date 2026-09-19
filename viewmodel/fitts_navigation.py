"""
viewmodel/fitts_navigation.py — Controlador Central de Navegación
=================================================================
Utiliza un QStackedWidget central para contener las vistas principales
(Login / Inicio, Tester Web, Usuario Web) y gestiona la transición
de pantallas mediante señales de PyQt6 (pyqtSignal) emitidas por los ViewModels.
Opera exclusivamente con el navegador web interactivo (DOM).
"""

from PyQt6.QtWidgets import QStackedWidget, QApplication
from PyQt6.QtCore import Qt, QTimer

from view.fitts_icono import icono_fitts
from view.fitts_login_view import FittsLoginView, ESTILO_BIENVENIDA
from view.fitts_web_tester_view import FittsWebTesterView
from view.fitts_web_usuario_view import FittsWebUsuarioView
from viewmodel.fitts_login_vm import FittsLoginViewModel
from viewmodel.fitts_web_tester_vm import FittsWebTesterViewModel
from viewmodel.fitts_web_usuario_vm import FittsWebUsuarioViewModel
from config.theme import ESTILO_APP
from model.fitts_model import FittsModel


class FittsNavigationController(QStackedWidget):
    """
    Contenedor principal que maneja el cambio de pantallas e inyecta
    las dependencias de vista y modelo a cada ViewModel, operando por
    defecto con el navegador web (DOM) para evaluar la Ley de Fitts.
    """
    def __init__(self, modelo_global=None):
        super().__init__()
        self.modelo = modelo_global or FittsModel()
        self.setWindowTitle("Fitts Lab")
        self.setWindowIcon(icono_fitts())
        self.setMinimumSize(960, 600)

        # 1. Inicializar Vistas
        self.vista_login = FittsLoginView(self)
        self.vista_web_tester = FittsWebTesterView(self)
        self.vista_web_usuario = FittsWebUsuarioView(self)

        # Aliases de compatibilidad
        self.vista_tester = self.vista_web_tester
        self.vista_usuario = self.vista_web_usuario

        # 2. Inicializar ViewModels con inyección de dependencias
        self.login_vm = FittsLoginViewModel(self.vista_login, self.modelo)
        self.web_tester_vm = FittsWebTesterViewModel(self.vista_web_tester, self.modelo)
        self.web_usuario_vm = FittsWebUsuarioViewModel(self.vista_web_usuario, self.modelo)

        # Aliases de compatibilidad
        self.tester_vm = self.web_tester_vm
        self.usuario_vm = self.web_usuario_vm

        # 3. Añadir vistas al contenedor indexado
        self.addWidget(self.vista_login)        # Índice 0: Inicio / Login
        self.addWidget(self.vista_web_tester)   # Índice 1: Módulo Tester (Navegador Web)
        self.addWidget(self.vista_web_usuario)  # Índice 2: Módulo Usuario (Navegador Web)

        # 4. Escuchar eventos de cambio de pantalla mediante pyqtSignal
        self.login_vm.solicitar_usuario.connect(self.ir_a_web_usuario)
        self.login_vm.solicitar_tester.connect(self.ir_a_web_tester)
        if hasattr(self.login_vm, "tester_autenticado"):
            self.login_vm.tester_autenticado.connect(self._on_tester_autenticado)
        self.login_vm.login_exitoso.connect(self.ir_a_web_usuario)

        self.web_tester_vm.volver_a_inicio.connect(self.ir_a_inicio)
        self.web_usuario_vm.volver_a_inicio.connect(self.ir_a_inicio)

        # Iniciar en la pantalla de bienvenida
        self.ir_a_inicio()

    def _on_tester_autenticado(self, datos_tester: dict):
        self.ir_a_web_tester(datos_tester=datos_tester)

    def ir_a_inicio(self):
        """Cambia a la pantalla de Inicio / Bienvenida (Índice 0)."""
        self.setCurrentIndex(0)
        self.setWindowTitle("Fitts Lab — Inicio")
        app = QApplication.instance()
        if app:
            app.setStyleSheet(ESTILO_BIENVENIDA)

    def ir_a_web_tester(self, datos_tester=None):
        """Cambia a la pantalla de Tester Web (Índice 1) con navegador embebido."""
        self.setCurrentIndex(1)
        self.setWindowTitle("Fitts Lab — Módulo Tester")
        app = QApplication.instance()
        if app:
            app.setStyleSheet(ESTILO_APP)
        QTimer.singleShot(0, lambda: self.web_tester_vm.arrancar(datos_tester=datos_tester))

    def ir_a_tester(self, datos_tester=None):
        """Alias para ir a tester."""
        self.ir_a_web_tester(datos_tester=datos_tester)

    def ir_a_web_usuario(self, tareas=None, datos_usuario=None, conjunto_id=None, conjunto_nombre=""):
        """Cambia a la pantalla de Usuario Web (Índice 2) con navegador de pruebas."""
        self.setCurrentIndex(2)
        self.setWindowTitle("Fitts Lab — Módulo Usuario")
        app = QApplication.instance()
        if app:
            app.setStyleSheet(ESTILO_APP)
        QTimer.singleShot(0, lambda: self.web_usuario_vm.arrancar(
            tareas=tareas,
            datos_usuario=datos_usuario,
            conjunto_id=conjunto_id,
            conjunto_nombre=conjunto_nombre
        ))

    def ir_a_usuario(self, tareas=None, datos_usuario=None, conjunto_id=None, conjunto_nombre=""):
        """Alias para ir a usuario."""
        self.ir_a_web_usuario(tareas, datos_usuario, conjunto_id, conjunto_nombre)

    def closeEvent(self, event):
        idx = self.currentIndex()
        if idx == 1:  # Módulo Tester Web
            event.ignore()
            self.web_tester_vm._volver_al_inicio()
            return

        elif idx == 2:  # Módulo Usuario Web
            event.ignore()
            self.web_usuario_vm._volver_al_inicio()
            return

        # Si está en la pantalla de Inicio / Bienvenida (Índice 0)
        event.accept()
