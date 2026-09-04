"""
viewmodel/fitts_navigation.py — Controlador Central de Navegación
=================================================================
Utiliza un QStackedWidget central para contener las tres vistas principales
(Login / Inicio, Usuario, Tester) y gestiona la transición de pantallas
mediante señales de PyQt6 (pyqtSignal) emitidas por los ViewModels.
"""

from PyQt6.QtWidgets import QStackedWidget, QApplication
from PyQt6.QtCore import Qt, QTimer


from view.fitts_icono import icono_fitts
import view.fitts_toast as fitts_toast
from view.fitts_login_view import FittsLoginView, ESTILO_BIENVENIDA
from view.fitts_usuario_view import FittsUsuarioView, ESTILO as ESTILO_USUARIO
from view.fitts_tester_view import FittsTesterView, ESTILO as ESTILO_TESTER

from viewmodel.fitts_login_vm import FittsLoginViewModel
from viewmodel.fitts_usuario_vm import FittsUsuarioViewModel
from viewmodel.fitts_tester_vm import FittsTesterViewModel
from view.fitts_web_tester_view import FittsWebTesterView
from view.fitts_web_usuario_view import FittsWebUsuarioView
from viewmodel.fitts_web_tester_vm import FittsWebTesterViewModel
from viewmodel.fitts_web_usuario_vm import FittsWebUsuarioViewModel
from view.fitts_modalidad_dialog import DialogoModalidad
from model.fitts_model import FittsModel


class FittsNavigationController(QStackedWidget):
    """
    Contenedor principal que maneja el cambio de pantallas e inyecta
    las dependencias de vista y modelo a cada ViewModel, tanto para
    modalidad de escritorio como para navegador web (DOM).
    """
    def __init__(self, modelo_global=None):
        super().__init__()
        self.modelo = modelo_global or FittsModel()
        self.setWindowTitle("Fitts Lab")
        self.setWindowIcon(icono_fitts())
        self.setMinimumSize(960, 600)

        # 1. Inicializar Vistas (Solo Maquetación y Widgets)
        self.vista_login = FittsLoginView(self)
        self.vista_usuario = FittsUsuarioView(self)
        self.vista_tester = FittsTesterView(self)
        self.vista_web_tester = FittsWebTesterView(self)
        self.vista_web_usuario = FittsWebUsuarioView(self)

        # 2. Inicializar ViewModels con inyección de dependencias
        self.login_vm = FittsLoginViewModel(self.vista_login, self.modelo)
        self.usuario_vm = FittsUsuarioViewModel(self.vista_usuario, self.modelo)
        self.tester_vm = FittsTesterViewModel(self.vista_tester, self.modelo)
        self.web_tester_vm = FittsWebTesterViewModel(self.vista_web_tester, self.modelo)
        self.web_usuario_vm = FittsWebUsuarioViewModel(self.vista_web_usuario, self.modelo)

        # 3. Añadir vistas al contenedor indexado
        self.addWidget(self.vista_login)        # Índice 0: Inicio / Login
        self.addWidget(self.vista_usuario)      # Índice 1: Módulo Usuario (Escritorio)
        self.addWidget(self.vista_tester)       # Índice 2: Módulo Tester (Escritorio)
        self.addWidget(self.vista_web_tester)   # Índice 3: Módulo Tester (Navegador Web)
        self.addWidget(self.vista_web_usuario)  # Índice 4: Módulo Usuario (Navegador Web)

        # 4. Escuchar eventos de cambio de pantalla mediante pyqtSignal
        self.login_vm.solicitar_usuario.connect(self._seleccionar_modalidad_usuario)
        self.login_vm.solicitar_tester.connect(self._seleccionar_modalidad_tester)
        self.login_vm.login_exitoso.connect(self._seleccionar_modalidad_usuario)

        self.usuario_vm.volver_a_inicio.connect(self.ir_a_inicio)
        self.tester_vm.volver_a_inicio.connect(self.ir_a_inicio)
        self.web_tester_vm.volver_a_inicio.connect(self.ir_a_inicio)
        self.web_usuario_vm.volver_a_inicio.connect(self.ir_a_inicio)

        # Iniciar en la pantalla de bienvenida
        self.ir_a_inicio()

    def _seleccionar_modalidad_tester(self):
        """Muestra el diálogo para elegir entre Navegador Web y Escritorio."""
        dlg = DialogoModalidad(rol="TESTER", parent=self)
        if dlg.exec() == DialogoModalidad.DialogCode.Accepted:
            if dlg.modalidad_seleccionada == "web":
                self.ir_a_web_tester()
            elif dlg.modalidad_seleccionada == "escritorio":
                self.ir_a_tester()

    def _seleccionar_modalidad_usuario(self):
        """Muestra el diálogo para elegir entre Navegador Web y Escritorio."""
        dlg = DialogoModalidad(rol="USUARIO", parent=self)
        if dlg.exec() == DialogoModalidad.DialogCode.Accepted:
            if dlg.modalidad_seleccionada == "web":
                self.ir_a_web_usuario()
            elif dlg.modalidad_seleccionada == "escritorio":
                self.ir_a_usuario()

    def ir_a_inicio(self):
        """Cambia a la pantalla de Inicio / Bienvenida (Índice 0)."""
        self.setCurrentIndex(0)
        self.setWindowTitle("Fitts Lab — Inicio")
        app = QApplication.instance()
        if app:
            app.setStyleSheet(ESTILO_BIENVENIDA)

    def ir_a_usuario(self):
        """Cambia a la pantalla de Usuario Escritorio (Índice 1) y arranca la sesión."""
        self.setCurrentIndex(1)
        self.setWindowTitle("Fitts Lab — Módulo Usuario (Escritorio)")
        app = QApplication.instance()
        if app:
            app.setStyleSheet(ESTILO_USUARIO)
        QTimer.singleShot(0, self.usuario_vm.arrancar)

    def ir_a_tester(self):
        """Cambia a la pantalla de Tester Escritorio (Índice 2) y arranca el flujo."""
        self.setCurrentIndex(2)
        self.setWindowTitle("Fitts Lab — Módulo Tester (Escritorio)")
        app = QApplication.instance()
        if app:
            app.setStyleSheet(ESTILO_TESTER)
        QTimer.singleShot(0, self.tester_vm.arrancar)

    def ir_a_web_tester(self):
        """Cambia a la pantalla de Tester Web (Índice 3) con navegador embebido."""
        self.setCurrentIndex(3)
        self.setWindowTitle("Fitts Lab — Módulo Tester (Navegador Web)")
        app = QApplication.instance()
        if app:
            app.setStyleSheet(ESTILO_TESTER)
        QTimer.singleShot(0, self.web_tester_vm.arrancar)

    def ir_a_web_usuario(self, tareas=None, datos_usuario=None, conjunto_id=None, conjunto_nombre=""):
        """Cambia a la pantalla de Usuario Web (Índice 4) con navegador de pruebas."""
        self.setCurrentIndex(4)
        self.setWindowTitle("Fitts Lab — Módulo Usuario (Navegador Web)")
        app = QApplication.instance()
        if app:
            app.setStyleSheet(ESTILO_USUARIO)
        QTimer.singleShot(0, lambda: self.web_usuario_vm.arrancar(
            tareas=tareas,
            datos_usuario=datos_usuario,
            conjunto_id=conjunto_id,
            conjunto_nombre=conjunto_nombre
        ))

    def closeEvent(self, event):
        idx = self.currentIndex()
        if idx == 1:  # Módulo Usuario Escritorio
            if hasattr(self.vista_usuario, "canvas") and getattr(self.vista_usuario.canvas, "fase", 0) in (1, 2):
                fitts_toast.mostrar_toast(
                    self.vista_usuario,
                    "DEBE FINALIZAR LA TAREA ACTUAL ANTES DE SALIR",
                    exito=False
                )
                event.ignore()
                return

            event.ignore()
            self.usuario_vm._cerrar_y_guardar_sesion()
            return

        elif idx == 2:  # Módulo Tester Escritorio
            event.ignore()
            self.tester_vm._volver_al_inicio()
            return

        elif idx == 3:  # Módulo Tester Web
            event.ignore()
            self.web_tester_vm._volver_al_inicio()
            return

        elif idx == 4:  # Módulo Usuario Web
            event.ignore()
            self.web_usuario_vm._volver_al_inicio()
            return

        # Si está en la pantalla de Inicio / Bienvenida (Índice 0)
        event.accept()

