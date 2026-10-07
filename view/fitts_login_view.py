from datetime import datetime
import csv
import os
import re
import subprocess
import sys

from PyQt6.QtWidgets import (
    QWidget, QDialog, QVBoxLayout, QHBoxLayout, QLabel,
    QLineEdit, QPushButton, QListWidget, QListWidgetItem,
    QSpinBox, QComboBox, QDateEdit, QFormLayout, QFrame,
    QGraphicsDropShadowEffect, QSizePolicy, QFileDialog,
    QHeaderView, QSplitter, QTableWidget, QTableWidgetItem
)
from PyQt6.QtCore import Qt, QTimer, QDate, QSize, pyqtSignal
from PyQt6.QtGui import QFont, QCursor, QColor
import qtawesome as qta

from model.fitts_validadores import (
    validar_url, validar_correo, mensaje_error_url, mensaje_error_correo,
    quitar_barra_final, primer_termino, validar_fecha_registro, mensaje_error_fecha,
    validar_sin_caracteres_especiales, mensaje_error_caracteres_especiales
)

import view.fitts_toast as fitts_toast
from config.theme import (
    ESTILO_DIALOGO, PRIMARIO, FONDO, CARD, BORDE, OSCURO, TEXTO, FUENTE, ERROR,
    qss_titulo, qss_subtitulo, qss_mensaje_card,
    qss_btn_primario, qss_btn_secundario,
)
from view.fitts_logo_helper import configurar_logo_dinamico, obtener_pixmap_logo_ux
try:
    import db.fitts_db as fitts_db
except ImportError:
    fitts_db = None

ESTILO_BIENVENIDA = f"""
QWidget#root {{
    background-color: {OSCURO};
}}
QFrame#panel_central {{
    background-color: {FONDO};
    border: 1px solid {BORDE};
    border-radius: 10px;
}}
QLabel#logo_inicio {{
    background-color: {CARD};
    border: 1px solid {BORDE};
    border-radius: 12px;
    padding: 8px 14px;
}}
QFrame#logo_box {{
    background-color: {CARD};
    border: 1px solid {BORDE};
    border-radius: 8px;
}}
QFrame#card {{
    background-color: {CARD};
    border: 1px solid {BORDE};
    border-radius: 6px;
}}
QFrame#card:hover {{
    border-color: {PRIMARIO};
    background-color: #F4F8FC;
}}
QLabel#card_label {{
    color: {TEXTO};
    font-family: {FUENTE};
    font-size: 14px;
    font-weight: 700;
    letter-spacing: 2px;
    background: transparent;
}}
QLabel#fitts_label {{
    color: #FFFFFF;
    font-family: {FUENTE};
    font-size: 22px;
    font-weight: 900;
    letter-spacing: 3px;
    background: transparent;
}}
QFrame#login_card {{
    background-color: {CARD};
    border: 1px solid {BORDE};
    border-radius: 12px;
}}
QWidget#root QLineEdit {{
    background-color: {FONDO};
    border: 3px solid transparent;
    border-radius: 8px;
    padding: 0px 14px;
    color: {TEXTO};
    font-family: {FUENTE};
    font-size: 13px;
    font-weight: 600;
}}
QWidget#root QLineEdit:focus {{
    border: 3px solid {PRIMARIO};
}}
"""

_ESTILO = ESTILO_DIALOGO


class BotonVolver(QPushButton):
    """Botón de retroceso estándar: icono lineal centrado, 40x40,
    transparente con hover claro e icono primario al pasar el cursor."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("btn_back")
        self.setToolTip("Volver")
        self.setFixedSize(40, 40)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self.setAutoDefault(False)
        self.setDefault(False)
        self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self._ico = qta.icon("fa5s.arrow-left", color=TEXTO)
        self._ico_h = qta.icon("fa5s.arrow-left", color=PRIMARIO)
        self.setIcon(self._ico)
        self.setIconSize(QSize(18, 18))

    def enterEvent(self, e):
        self.setIcon(self._ico_h)
        super().enterEvent(e)

    def leaveEvent(self, e):
        self.setIcon(self._ico)
        super().leaveEvent(e)



def _fila_back(lay, on_click):
    """Fila superior con botón volver estándar (izquierda, 40x40)."""
    top = QHBoxLayout()
    top.setContentsMargins(0, 0, 0, 0)
    btn = BotonVolver()
    btn.clicked.connect(on_click)
    top.addWidget(btn, alignment=Qt.AlignmentFlag.AlignLeft)
    top.addStretch()
    lay.addLayout(top)
    return btn


def _icono_avanzar():
    """Icono de avance (suffix) blanco para botones primarios."""
    return qta.icon("fa5s.arrow-right", color="#FFFFFF")


def _suffix_avanzar(btn):
    """Añade flecha de avance como sufijo (texto izq, icono der)."""
    btn.setIcon(_icono_avanzar())
    btn.setIconSize(QSize(18, 18))
    btn.setLayoutDirection(Qt.LayoutDirection.RightToLeft)



class LoginDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Fitts Lab — Iniciar Sesión")
        self.setFixedSize(450, 480)
        self.setStyleSheet(_ESTILO)
        self.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.MSWindowsFixedSizeDialogHint)
        self.datos_usuario = {}
        self._build()

    def _build(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(32, 20, 32, 28)
        lay.setSpacing(12)
        _fila_back(lay, self.reject)

        lbl_t = QLabel("Iniciar Sesión")
        lbl_t.setStyleSheet(qss_titulo())
        lay.addWidget(lbl_t)

        lbl_s = QLabel("Ingresa tus datos para continuar.")
        lbl_s.setStyleSheet(qss_subtitulo())
        lbl_s.setWordWrap(True)
        lay.addWidget(lbl_s)

        form_lay = QFormLayout()
        form_lay.setSpacing(10)
        form_lay.setLabelAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

        # Configurar campos
        self.inp_nombre = QLineEdit()
        self.inp_apellido = QLineEdit()
        self.inp_edad = QSpinBox()
        self.inp_edad.setRange(3, 120)
        self.inp_edad.setValue(20)
        self.inp_edad.setStyleSheet(self.inp_nombre.styleSheet())
        
        self.cmb_escolaridad = QComboBox()
        self.cmb_escolaridad.addItems(["Primaria", "Secundaria", "Pregrado", "Posgrado", "Otro"])

        self.inp_correo = QLineEdit()
        self.inp_sitioweb = QLineEdit()

        self.cmb_navegador = QComboBox()
        self.cmb_navegador.addItems(["Chrome", "Firefox", "Edge", "Safari", "Opera", "Otro"])
        
        self.inp_fecha = QDateEdit()
        self.inp_fecha.setDate(QDate.currentDate())
        self.inp_fecha.setDisplayFormat("dd/MM/yyyy")
        self.inp_fecha.setCalendarPopup(True)
        # Rango normal de fecha: año > actual−2 y fecha ≤ actual + 1 mes
        self.inp_fecha.setMinimumDate(QDate(QDate.currentDate().year() - 1, 1, 1))
        self.inp_fecha.setMaximumDate(QDate.currentDate().addMonths(1))

        form_lay.addRow("Nombre:", self.inp_nombre)
        form_lay.addRow("Apellido:", self.inp_apellido)
        form_lay.addRow("Edad:", self.inp_edad)
        form_lay.addRow("Escolaridad:", self.cmb_escolaridad)
        form_lay.addRow("Correo:", self.inp_correo)
        form_lay.addRow("Sitio web:", self.inp_sitioweb)
        form_lay.addRow("Navegador:", self.cmb_navegador)
        form_lay.addRow("Fecha:", self.inp_fecha)
        
        lay.addLayout(form_lay)

        fila = QHBoxLayout()
        btn_cancelar = QPushButton("Atrás")
        btn_cancelar.setObjectName("sec")
        btn_cancelar.clicked.connect(self.reject)
        btn_entrar = QPushButton("Entrar")
        _suffix_avanzar(btn_entrar)
        btn_entrar.clicked.connect(self._aceptar)
        btn_entrar.setDefault(True)
        fila.addWidget(btn_cancelar)
        fila.addStretch()
        fila.addWidget(btn_entrar)
        lay.addLayout(fila)

        # Enter en cualquier campo = presionar Entrar/Siguiente
        for ed in (self.inp_nombre, self.inp_apellido, self.inp_correo, self.inp_sitioweb):
            ed.returnPressed.connect(self._aceptar)

    def _aceptar(self):
        nombre = self.inp_nombre.text().strip()
        if not nombre:
            fitts_toast.mostrar_toast(
                self.parent() or self, "DEBE INGRESAR EL NOMBRE DEL USUARIO PARA CONTINUAR", exito=False)
            self.inp_nombre.setStyleSheet(self.inp_nombre.styleSheet() + f"border-color:{ERROR};")
            return
        if not validar_sin_caracteres_especiales(nombre, permitir_numeros=False):
            fitts_toast.mostrar_toast(
                self.parent() or self, "NO SE ACEPTAN CARACTERES ESPECIALES EN EL CAMPO NOMBRE", exito=False)
            return
        if len(nombre) > 255:
            fitts_toast.mostrar_toast(
                self.parent() or self, "EL NOMBRE DEL USUARIO NO DEBE SUPERAR LOS 255 CARACTERES", exito=False)
            return

        apellido = self.inp_apellido.text().strip()
        if not apellido:
            fitts_toast.mostrar_toast(
                self.parent() or self, "DEBE INGRESAR EL APELLIDO DEL USUARIO PARA CONTINUAR", exito=False)
            return
        if not validar_sin_caracteres_especiales(apellido, permitir_numeros=False):
            fitts_toast.mostrar_toast(
                self.parent() or self, "NO SE ACEPTAN CARACTERES ESPECIALES EN EL CAMPO APELLIDO", exito=False)
            return

        correo = self.inp_correo.text().strip()
        if correo and not validar_correo(correo):
            fitts_toast.mostrar_toast(self.parent() or self, mensaje_error_correo(), exito=False)
            return

        sitio_web = self.inp_sitioweb.text().strip()
        if sitio_web and not validar_url(sitio_web):
            fitts_toast.mostrar_toast(self.parent() or self, mensaje_error_url(), exito=False)
            return

        if not validar_fecha_registro(self.inp_fecha.date().toPyDate()):
            fitts_toast.mostrar_toast(self.parent() or self, mensaje_error_fecha(), exito=False)
            self.inp_fecha.setStyleSheet(self.inp_fecha.styleSheet() + f"border-color:{ERROR};")
            return

        self.datos_usuario = {
            "nombre": nombre,
            "apellido": apellido,
            "edad": self.inp_edad.value(),
            "escolaridad": self.cmb_escolaridad.currentText(),
            "correo": correo,
            "sitio_web": sitio_web,
            "navegador": self.cmb_navegador.currentText(),
            "fecha_evaluacion": self.inp_fecha.date().toString(Qt.DateFormat.ISODate)
        }
        self.accept()


class SelectorConjuntoDialog(QDialog):
    def __init__(self, conjuntos: list, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Seleccionar Conjunto de Prueba")
        self.setMinimumSize(540, 440)
        self.setStyleSheet(_ESTILO)
        self.conjuntos = conjuntos
        self.conjunto_id_seleccionado = None
        self._build()

    def _build(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 16, 24, 20)
        lay.setSpacing(12)
        _fila_back(lay, self.reject)

        lbl = QLabel("Selecciona el conjunto de tareas a ejecutar:")
        lbl.setStyleSheet(qss_titulo())
        lay.addWidget(lbl)

        self.lista = QListWidget()
        self.lista.itemDoubleClicked.connect(self._aceptar)
        for c in self.conjuntos:
            fecha = c.get("creado_en")
            fecha_str = (
                fecha.strftime("%d/%m/%Y %H:%M")
                if isinstance(fecha, datetime)
                else str(fecha)[:16]
            )
            item = QListWidgetItem(
                f"  {c.get('nombre', 'Sin nombre')}\n"
                f"  Creado por: {c.get('creado_por', '?')}  |  {fecha_str}"
            )
            item.setData(Qt.ItemDataRole.UserRole, str(c["_id"]))
            item.setFont(QFont("Inter", 11))
            self.lista.addItem(item)
        if self.conjuntos:
            self.lista.setCurrentRow(0)
        lay.addWidget(self.lista, 1)

        fila = QHBoxLayout()
        btn_cancelar = QPushButton("Atrás")
        btn_cancelar.setObjectName("sec")
        btn_cancelar.clicked.connect(self.reject)
        btn_sel = QPushButton("Cargar conjunto")
        _suffix_avanzar(btn_sel)
        btn_sel.clicked.connect(self._aceptar)
        btn_sel.setDefault(True)
        fila.addWidget(btn_cancelar)
        fila.addStretch()
        fila.addWidget(btn_sel)
        lay.addLayout(fila)

    def _aceptar(self):
        item = self.lista.currentItem()
        if not item:
            fitts_toast.mostrar_toast(
                self.parent() or self, "SELECCIONA UN CONJUNTO PARA CONTINUAR", exito=False)
            return
        self.conjunto_id_seleccionado = item.data(Qt.ItemDataRole.UserRole)
        self.accept()


class DialogoTiempoAgotado(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Tiempo agotado")
        self.setFixedSize(460, 260)
        self.setStyleSheet(_ESTILO)
        self.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.MSWindowsFixedSizeDialogHint)
        self._build()

    def _build(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(28, 16, 28, 28)
        lay.setSpacing(12)
        _fila_back(lay, self.reject)

        lbl_nom = QLabel("Tiempo máximo")
        lbl_nom.setStyleSheet(qss_titulo())
        lay.addWidget(lbl_nom)

        lbl_msg = QLabel("Se ha terminado el tiempo máximo para completar la tarea")
        lbl_msg.setWordWrap(True)
        lbl_msg.setStyleSheet(qss_mensaje_card())
        lay.addWidget(lbl_msg)

        lay.addStretch()
        fila = QHBoxLayout()
        fila.addStretch()
        btn_ok = QPushButton("Aceptar")
        btn_ok.clicked.connect(self.accept)
        fila.addWidget(btn_ok)
        lay.addLayout(fila)


class DialogoFinalizado(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Finalizado")
        self.setFixedSize(500, 300)
        self.setStyleSheet(_ESTILO)
        self.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.MSWindowsFixedSizeDialogHint)
        self._build()

    def _build(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(28, 16, 28, 28)
        lay.setSpacing(12)
        _fila_back(lay, self.reject)

        lbl_main = QLabel("¡Has finalizado con éxito todas las tareas!")
        lbl_main.setStyleSheet("font-size:18px; font-weight:800; color:#111827;")
        lbl_main.setWordWrap(True)
        lay.addWidget(lbl_main)

        lbl_sub = QLabel("Por favor indícale a la persona encargada que has finalizado.")
        lbl_sub.setStyleSheet(qss_subtitulo())
        lbl_sub.setWordWrap(True)
        lay.addWidget(lbl_sub)

        lay.addStretch()
        fila = QHBoxLayout()
        fila.addStretch()
        btn_sig = QPushButton("Siguiente")
        _suffix_avanzar(btn_sig)
        btn_sig.clicked.connect(self.accept)
        btn_sig.setDefault(True)
        fila.addWidget(btn_sig)
        lay.addLayout(fila)


class DescripcionCountdownDialog(QDialog):
    def __init__(self, tarea_nombre: str, descripcion: str, segundos: int = 5, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Instrucciones de la Tarea")
        self.setFixedSize(500, 320)
        self.setStyleSheet(_ESTILO)
        self.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.MSWindowsFixedSizeDialogHint)
        self._segundos_total = segundos
        self._restantes = segundos
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._build(tarea_nombre, descripcion)

    def showEvent(self, e):
        super().showEvent(e)
        # Auto-iniciar cuenta regresiva al mostrar
        QTimer.singleShot(0, self._iniciar_cuenta)

    def _build(self, nombre, descripcion):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        self.lbl_countdown = QLabel("")
        self.lbl_countdown.setStyleSheet(
            f"font-size:120px;font-weight:800;color:{PRIMARIO};background:{FONDO};"
        )
        self.lbl_countdown.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(self.lbl_countdown)

    def _iniciar_cuenta(self):
        self._restantes = self._segundos_total
        self.lbl_countdown.setText(str(self._restantes))
        self.lbl_countdown.show()
        self._timer.start(1000)

    def _tick(self):
        self._restantes -= 1
        if self._restantes <= 0:
            self._timer.stop()
            self.accept()
        else:
            self.lbl_countdown.setText(str(self._restantes))


class DialogoRegistrarPrueba(QDialog):
    """
    Ventana "REGISTRAR PRUEBA": pide el nombre de la prueba al tester
    antes de usar el dashboard. Resultado via self.nombre ("" si canceló).
    """

    _ESTILO_MODAL = ESTILO_DIALOGO

    def __init__(self, es_web=True, parent=None, url_predefinida=""):
        super().__init__(parent)
        self.es_web = es_web
        self.setWindowTitle("Tester — Registrar prueba web")
        self.setFixedSize(440, 400)
        self.setStyleSheet(self._ESTILO_MODAL)
        self.setWindowFlags(
            Qt.WindowType.Dialog | Qt.WindowType.MSWindowsFixedSizeDialogHint
        )
        self.nombre = ""
        self.url = ""
        self.url_predefinida = (url_predefinida or "").strip()
        self._build()

    def _build(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(28, 16, 28, 24)
        lay.setSpacing(12)
        _fila_back(lay, self.reject)

        lbl = QLabel("Registrar prueba")
        lbl.setStyleSheet(qss_titulo())
        lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(lbl)

        sub = QLabel("Ingresa el nombre de la prueba: este nombre identificará\nlas métricas guardadas en MongoDB.")
        sub.setStyleSheet(qss_subtitulo())
        sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(sub)

        sub_nombre = QLabel("Nombre de la prueba:")
        sub_nombre.setStyleSheet(qss_subtitulo())
        sub_nombre.setAlignment(Qt.AlignmentFlag.AlignLeft)
        lay.addWidget(sub_nombre)

        self.inp = QLineEdit()
        self.inp.setPlaceholderText("Ej: Prueba página principal v1")
        lay.addWidget(self.inp)

        if self.es_web:
            sub_url = QLabel("URL principal (página inicial de la prueba):")
            sub_url.setStyleSheet(qss_subtitulo())
            sub_url.setAlignment(Qt.AlignmentFlag.AlignLeft)
            lay.addWidget(sub_url)
            
            self.inp_url = QLineEdit()
            self.inp_url.setPlaceholderText("Ej: https://ejemplo.com")
            # La página que ya está abierta en el navegador de la app es la
            # URL que se está evaluando: se ofrece como valor inicial.
            if self.url_predefinida:
                self.inp_url.setText(quitar_barra_final(self.url_predefinida))
            self.inp_url.returnPressed.connect(self._siguiente)
            lay.addWidget(self.inp_url)
        else:
            self.inp.returnPressed.connect(self._siguiente)

        lay.addStretch(1)

        fila = QHBoxLayout()
        fila.setAlignment(Qt.AlignmentFlag.AlignCenter)
        btn_cancelar = QPushButton("Atrás")
        btn_cancelar.setObjectName("sec")
        btn_cancelar.clicked.connect(self.reject)

        btn_sig = QPushButton("Siguiente")
        _suffix_avanzar(btn_sig)
        btn_sig.clicked.connect(self._siguiente)
        btn_sig.setDefault(True)
        fila.addWidget(btn_cancelar)
        fila.addSpacing(20)
        fila.addWidget(btn_sig)
        lay.addLayout(fila)

        self.inp.setFocus()

    def _siguiente(self):
        nombre = self.inp.text().strip()
        if not nombre:
            fitts_toast.mostrar_toast(
                self.parent() or self, "DEBE INGRESAR UN NOMBRE PRUEBA PARA PODER CONTINUAR", exito=False)
            return
        if not validar_sin_caracteres_especiales(nombre, permitir_numeros=True):
            fitts_toast.mostrar_toast(
                self.parent() or self, "NO SE ACEPTAN CARACTERES ESPECIALES EN EL NOMBRE DE LA PRUEBA", exito=False)
            return
        if len(nombre) > 255:
            fitts_toast.mostrar_toast(
                self.parent() or self, "EL NOMBRE DE LA PRUEBA NO DEBE SUPERAR LOS 255 CARACTERES", exito=False)
            return
        self.nombre = nombre
        if self.es_web:
            url = self.inp_url.text().strip()
            if not url:
                fitts_toast.mostrar_toast(
                    self.parent() or self, "DEBE INGRESAR UNA URL PARA PODER CONTINUAR", exito=False)
                return
            if not validar_url(url):
                fitts_toast.mostrar_toast(self.parent() or self, mensaje_error_url(), exito=False)
                return
            self.url = quitar_barra_final(url)
            self.url_principal = self.url
        self.accept()


# ─────────────────────────────────────────────────────────────────────────────
#  DIÁLOGO CARGAR DATOS — INICIO DEL FLUJO USUARIO
# ─────────────────────────────────────────────────────────────────────────────
class DialogoCargarDatos(QDialog):
    """Primera pantalla del flujo usuario: CARGAR DATOS desde JSON o MongoDB.
    ← → reject (volver al inicio). SIGUIENTE → accept (exige datos cargados)."""

    def __init__(self, parent=None, cargar_json=None, cargar_mongo=None, tiene_tareas=None):
        super().__init__(parent)
        self.setWindowTitle("Cargar Datos")
        self.setFixedSize(560, 340)
        self.setStyleSheet(_ESTILO)
        self.setWindowFlags(
            Qt.WindowType.Dialog | Qt.WindowType.MSWindowsFixedSizeDialogHint
        )
        self._cargar_json_callback = cargar_json
        self._cargar_mongo_callback = cargar_mongo
        self._tiene_tareas = tiene_tareas
        self._build()

    def _build(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(28, 16, 28, 24)
        lay.setSpacing(14)
        _fila_back(lay, self.reject)

        lbl = QLabel("Cargar datos")
        lbl.setStyleSheet(qss_titulo())
        lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(lbl)

        cent = QVBoxLayout()
        cent.setSpacing(14)
        cent.setAlignment(Qt.AlignmentFlag.AlignCenter)

        btn_json = QPushButton("Cargar conjunto desde JSON")
        btn_json.setFixedWidth(340)
        btn_json.clicked.connect(self._cargar_json)
        cent.addWidget(btn_json)

        btn_mongo = QPushButton("Seleccionar conjunto desde MongoDB")
        btn_mongo.setFixedWidth(340)
        btn_mongo.clicked.connect(self._cargar_mongo)
        cent.addWidget(btn_mongo)

        lay.addLayout(cent, 1)

        fila = QHBoxLayout()
        fila.addStretch()
        self.btn_siguiente = QPushButton("Siguiente")
        _suffix_avanzar(self.btn_siguiente)
        self.btn_siguiente.clicked.connect(self._siguiente)
        self.btn_siguiente.setDefault(True)
        fila.addWidget(self.btn_siguiente)
        lay.addLayout(fila)

    def _hay_tareas(self):
        if self._tiene_tareas:
            return bool(self._tiene_tareas())
        parent = self.parent()
        return bool(parent and getattr(parent, "tareas", []))

    def _cargar_json(self):
        parent = self.parent()
        callback = self._cargar_json_callback or getattr(parent, "_cargar_json", None)
        if not callback:
            return
        resultado = callback()
        if resultado is True:
            fitts_toast.mostrar_toast(self, "DATOS CARGADOS CON ÉXITO DESDE JSON")
        elif resultado is None and not self._hay_tareas():
            fitts_toast.mostrar_toast(self, "NO SE CARGARON DATOS", exito=False)

    def _cargar_mongo(self):
        parent = self.parent()
        callback = self._cargar_mongo_callback or getattr(parent, "_cargar_mongodb", None)
        if not callback:
            return
        resultado = callback()
        if resultado is True:
            fitts_toast.mostrar_toast(self, "DATOS CARGADOS CON ÉXITO DESDE MONGODB")
        elif resultado is None and not self._hay_tareas():
            fitts_toast.mostrar_toast(self, "NO SE CARGARON DATOS", exito=False)

    def _siguiente(self):
        if not self._hay_tareas():
            fitts_toast.mostrar_toast(
                self,
                "PRIMERO DEBES CARGAR UN CONJUNTO DESDE JSON O MONGODB",
                exito=False)
            return
        self.accept()


# ─────────────────────────────────────────────────────────────────────────────
#  DIÁLOGO DE INICIO DEL TESTER: ¿Registrar o Importar conjunto?
# ─────────────────────────────────────────────────────────────────────────────
class DialogInicioTester(QDialog):
    """
    Aparece al abrir el módulo Tester.
    Resultado via self.eleccion:
      'importar'       → el usuario quiere cargar un JSON existente
      'importar_mongo' → el usuario quiere cargar un conjunto desde MongoDB
      'registrar'      → el usuario quiere empezar desde cero
      None             → cerró sin elegir (volver al inicio)
    """

    # Estilo propio del diálogo (usa el tema centralizado)
    _ESTILO_MODAL = ESTILO_DIALOGO

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Inicio Tester")
        self.setFixedSize(560, 300)
        self.setStyleSheet(self._ESTILO_MODAL)
        self.setWindowFlags(
            Qt.WindowType.Dialog | Qt.WindowType.MSWindowsFixedSizeDialogHint
        )
        self.eleccion = None
        self._build()

    def _build(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 20, 24, 24)
        lay.setSpacing(16)

        # Fila superior: botón volver + (vacío)
        _fila_back(lay, self.reject)

        # Pregunta central
        lbl = QLabel("¿Deseas registrar o\nimportar un conjunto ya existente?")
        lbl.setStyleSheet(qss_titulo())
        lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl.setWordWrap(True)
        lay.addWidget(lbl)

        # Botones de acción apilados: los rótulos completos no caben en fila
        cent = QVBoxLayout()
        cent.setSpacing(12)
        cent.setAlignment(Qt.AlignmentFlag.AlignCenter)

        btn_json = QPushButton("Importar Conjunto desde JSON")
        btn_json.setFixedWidth(380)
        btn_json.clicked.connect(self._elegir_importar)

        btn_mongo = QPushButton("Importar conjunto desde MongoDB")
        btn_mongo.setFixedWidth(380)
        btn_mongo.clicked.connect(self._elegir_importar_mongo)

        btn_registrar = QPushButton("Registrar")
        btn_registrar.setObjectName("sec")
        btn_registrar.setFixedWidth(380)
        btn_registrar.clicked.connect(self._elegir_registrar)

        cent.addWidget(btn_json)
        cent.addWidget(btn_mongo)
        cent.addWidget(btn_registrar)
        lay.addLayout(cent, 1)

    def _elegir_importar(self):
        self.eleccion = "importar"
        self.accept()

    def _elegir_importar_mongo(self):
        self.eleccion = "importar_mongo"
        self.accept()

    def _elegir_registrar(self):
        self.eleccion = "registrar"
        self.accept()


# ─────────────────────────────────────────────────────────────────────────────
#  DIÁLOGO ELIMINAR TAREA — "¿ESTÁS SEGURO DE ELIMINAR LA TAREA - X?"
# ─────────────────────────────────────────────────────────────────────────────
class DialogoConfirmarEliminar(QDialog):
    """Confirmación con botones VOLVER (reject) y ELIMINAR (accept)."""

    def __init__(self, nombre_tarea: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Eliminar tarea")
        self.setFixedSize(440, 210)
        self.setStyleSheet(_ESTILO)
        self.setWindowFlags(
            Qt.WindowType.Dialog | Qt.WindowType.MSWindowsFixedSizeDialogHint
        )
        self._build(nombre_tarea)

    def _build(self, nombre_tarea):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(28, 16, 28, 24)
        lay.setSpacing(12)
        _fila_back(lay, self.reject)

        lbl = QLabel(f"¿Estás seguro de eliminar la tarea - {nombre_tarea}?")
        lbl.setStyleSheet(qss_titulo())
        lbl.setWordWrap(True)
        lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(lbl)

        lay.addStretch()

        fila = QHBoxLayout()
        fila.setAlignment(Qt.AlignmentFlag.AlignRight)
        btn_volver = QPushButton("Volver")
        btn_volver.setObjectName("sec")
        btn_volver.clicked.connect(self.reject)
        btn_eliminar = QPushButton("Eliminar")
        btn_eliminar.setObjectName("btn_eliminar")
        btn_eliminar.clicked.connect(self.accept)
        fila.addWidget(btn_volver)
        fila.addSpacing(10)
        fila.addWidget(btn_eliminar)
        lay.addLayout(fila)


# ─────────────────────────────────────────────────────────────────────────────
#  DIÁLOGO EXPORTAR + MONGODB — "¿GUARDAR TAMBIEN CONJUNTO EN MongoDB?"
# ─────────────────────────────────────────────────────────────────────────────
class DialogoExportarMongo(QDialog):
    """Pregunta si además del JSON se guarda el conjunto en MongoDB.
    Botones VOLVER (reject) y SI (accept)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Guardar en MongoDB")
        self.setFixedSize(440, 200)
        self.setStyleSheet(_ESTILO)
        self.setWindowFlags(
            Qt.WindowType.Dialog | Qt.WindowType.MSWindowsFixedSizeDialogHint
        )
        self._build()

    def _build(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(28, 16, 28, 24)
        lay.setSpacing(12)
        _fila_back(lay, self.reject)

        lbl = QLabel("¿Guardar también conjunto en MongoDB?")
        lbl.setStyleSheet(qss_titulo())
        lbl.setWordWrap(True)
        lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(lbl)

        lay.addStretch()

        fila = QHBoxLayout()
        fila.setAlignment(Qt.AlignmentFlag.AlignRight)
        btn_volver = QPushButton("Volver")
        btn_volver.setObjectName("sec")
        btn_volver.clicked.connect(self.reject)
        btn_si = QPushButton("Sí")
        btn_si.clicked.connect(self.accept)
        fila.addWidget(btn_volver)
        fila.addSpacing(10)
        fila.addWidget(btn_si)
        lay.addLayout(fila)


# ─────────────────────────────────────────────────────────────────────────────
#  DIÁLOGO CONFIRMAR SALIDA — "¿DESEAS SALIR AL MENÚ PRINCIPAL?"
# ─────────────────────────────────────────────────────────────────────────────
class DialogoConfirmarSalir(QDialog):
    """Confirmación de salida del módulo tester: VOLVER (reject) o SALIR (accept)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Salir del Módulo Tester Web")
        self.setFixedSize(460, 230)
        self.setStyleSheet(_ESTILO)
        self.setWindowFlags(
            Qt.WindowType.Dialog | Qt.WindowType.MSWindowsFixedSizeDialogHint
        )
        self._build()

    def _build(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(28, 16, 28, 24)
        lay.setSpacing(12)

        lbl = QLabel("Salir del Módulo Tester Web")
        lbl.setStyleSheet(qss_titulo())
        lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(lbl)

        lbl_msg = QLabel(
            "¿Deseas salir al menú principal?\nLos cambios no guardados se perderán."
        )
        lbl_msg.setWordWrap(True)
        lbl_msg.setStyleSheet(qss_mensaje_card())
        lbl_msg.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(lbl_msg)

        lay.addStretch()

        fila = QHBoxLayout()
        fila.setAlignment(Qt.AlignmentFlag.AlignRight)
        btn_volver = QPushButton("Volver")
        btn_volver.setObjectName("sec")
        btn_volver.clicked.connect(self.reject)
        btn_salir = QPushButton("Salir")
        btn_salir.setObjectName("btn_eliminar")
        btn_salir.clicked.connect(self.accept)
        fila.addWidget(btn_volver)
        fila.addSpacing(10)
        fila.addWidget(btn_salir)
        lay.addLayout(fila)


# ─────────────────────────────────────────────────────────────────────────────
#  DIÁLOGO REGISTRO EXITOSO — "REGISTRO DE CONJUNTO EXITOSO"
# ─────────────────────────────────────────────────────────────────────────────
class DialogoRegistroExitoso(QDialog):
    """Confirma el guardado en MongoDB y ofrece VOLVER AL INICIO.
    Cualquier forma de cerrar (←, botón, X) → el tester vuelve al inicio."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("MongoDB")
        self.setFixedSize(440, 220)
        self.setStyleSheet(_ESTILO)
        self.setWindowFlags(
            Qt.WindowType.Dialog | Qt.WindowType.MSWindowsFixedSizeDialogHint
        )
        self._build()

    def _build(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(28, 16, 28, 24)
        lay.setSpacing(12)
        _fila_back(lay, self.accept)

        lbl = QLabel("Registro de conjunto exitoso")
        lbl.setStyleSheet("font-size:15px;font-weight:800;color:#0F7B3F;letter-spacing:0.5px;")
        lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(lbl)

        sub = QLabel("¿Deseas volver al inicio?")
        sub.setStyleSheet(qss_subtitulo())
        sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(sub)

        lay.addStretch()

        fila = QHBoxLayout()
        fila.setAlignment(Qt.AlignmentFlag.AlignCenter)
        btn_volver = QPushButton("Volver al inicio")
        btn_volver.clicked.connect(self.accept)
        fila.addWidget(btn_volver)
        lay.addLayout(fila)


# ─────────────────────────────────────────────────────────────────────────────
#  WIDGET: Tarjeta clickeable de selección de Rol
# ─────────────────────────────────────────────────────────────────────────────
class RoleCard(QFrame):
    clicked = pyqtSignal()

    def __init__(self, texto: str, parent=None):
        super().__init__(parent)
        self.setObjectName("card")
        self.setFixedSize(160, 130)
        self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))

        lay = QVBoxLayout(self)
        lay.setAlignment(Qt.AlignmentFlag.AlignCenter)

        lbl = QLabel(texto)
        lbl.setObjectName("card_label")
        lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(lbl)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(event)

    def enterEvent(self, event):
        fx = QGraphicsDropShadowEffect(self)
        fx.setBlurRadius(18)
        fx.setOffset(0, 6)
        fx.setColor(QColor(0, 0, 0, 70))
        self.setGraphicsEffect(fx)
        super().enterEvent(event)

    def leaveEvent(self, event):
        self.setGraphicsEffect(None)
        super().leaveEvent(event)


class DialogoLoginTester(QDialog):
    """
    Diálogo de autenticación para el Tester.
    Si no hay ningún tester registrado en MongoDB, habilita el formulario
    de registro para el primer Super Tester (Super Administrador).
    Si ya existen testers, solicita Usuario/Correo y Contraseña.
    """
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Fitts Lab — Acceso Tester")
        self.setStyleSheet(_ESTILO)
        self.datos_tester = None
        self._es_primer_registro = False

        if fitts_db:
            try:
                total = fitts_db.contar_testers()
                self._es_primer_registro = (total == 0)
            except Exception:
                self._es_primer_registro = False

        if self._es_primer_registro:
            self.setFixedSize(480, 520)
            self._build_primer_super_tester()
        else:
            self.setFixedSize(440, 360)
            self._build_login_estandar()

    def _build_primer_super_tester(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(28, 20, 28, 24)
        lay.setSpacing(12)
        _fila_back(lay, self.reject)

        lbl_t = QLabel("Registro de Super Tester Inicial")
        lbl_t.setStyleSheet(qss_titulo())
        lbl_t.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(lbl_t)

        lbl_s = QLabel(
            "No hay evaluadores registrados en el sistema.\n"
            "El primer usuario asumirá el rol de Super Administrador (super_tester)."
        )
        lbl_s.setStyleSheet(qss_subtitulo())
        lbl_s.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_s.setWordWrap(True)
        lay.addWidget(lbl_s)

        form = QFormLayout()
        form.setSpacing(10)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

        self.inp_nombre = QLineEdit()
        self.inp_nombre.setPlaceholderText("Nombre completo")

        self.inp_usuario = QLineEdit()
        self.inp_usuario.setPlaceholderText("Nombre de usuario (ej: admin)")

        self.inp_correo = QLineEdit()
        self.inp_correo.setPlaceholderText("correo@unimayor.edu.co")

        self.inp_pass1 = QLineEdit()
        self.inp_pass1.setEchoMode(QLineEdit.EchoMode.Password)
        self.inp_pass1.setPlaceholderText("Mínimo 4 caracteres")

        self.inp_pass2 = QLineEdit()
        self.inp_pass2.setEchoMode(QLineEdit.EchoMode.Password)
        self.inp_pass2.setPlaceholderText("Repite la contraseña")

        form.addRow("Nombre:", self.inp_nombre)
        form.addRow("Usuario:", self.inp_usuario)
        form.addRow("Correo:", self.inp_correo)
        form.addRow("Contraseña:", self.inp_pass1)
        form.addRow("Confirmar:", self.inp_pass2)

        lay.addLayout(form)
        lay.addStretch()

        fila = QHBoxLayout()
        fila.setSpacing(12)
        btn_cancelar = QPushButton("Atrás")
        btn_cancelar.setObjectName("sec")
        btn_cancelar.clicked.connect(self.reject)

        btn_crear = QPushButton("Crear Super Tester e Ingresar")
        _suffix_avanzar(btn_crear)
        btn_crear.clicked.connect(self._crear_super_tester_inicial)
        btn_crear.setDefault(True)
        for ed in (self.inp_nombre, self.inp_usuario, self.inp_correo, self.inp_pass1, self.inp_pass2):
            ed.returnPressed.connect(self._crear_super_tester_inicial)

        fila.addWidget(btn_cancelar)
        fila.addStretch()
        fila.addWidget(btn_crear)
        lay.addLayout(fila)

    def _crear_super_tester_inicial(self):
        usuario = self.inp_usuario.text().strip()
        nombre = self.inp_nombre.text().strip()
        correo = self.inp_correo.text().strip()
        p1 = self.inp_pass1.text().strip()
        p2 = self.inp_pass2.text().strip()

        if not usuario:
            fitts_toast.mostrar_toast(self, "DEBES INGRESAR UN NOMBRE DE USUARIO", exito=False)
            return
        if not validar_sin_caracteres_especiales(usuario, permitir_numeros=True):
            fitts_toast.mostrar_toast(self, "NO SE ACEPTAN CARACTERES ESPECIALES EN EL CAMPO USUARIO", exito=False)
            return
        if len(usuario) < 3:
            fitts_toast.mostrar_toast(self, "EL USUARIO DEBE TENER AL MENOS 3 CARACTERES", exito=False)
            return
        if not nombre:
            fitts_toast.mostrar_toast(self, "DEBES INGRESAR EL NOMBRE DEL TESTER", exito=False)
            return
        if not validar_sin_caracteres_especiales(nombre, permitir_numeros=False):
            fitts_toast.mostrar_toast(self, "NO SE ACEPTAN CARACTERES ESPECIALES EN EL CAMPO NOMBRE", exito=False)
            return
        if len(nombre) > 255:
            fitts_toast.mostrar_toast(self, "EL NOMBRE NO DEBE SUPERAR LOS 255 CARACTERES", exito=False)
            return
        if not correo:
            fitts_toast.mostrar_toast(self, "DEBES INGRESAR EL CORREO ELECTRÓNICO DEL TESTER", exito=False)
            return
        if not validar_correo(correo):
            fitts_toast.mostrar_toast(self, mensaje_error_correo(), exito=False)
            return
        if not p1 or len(p1) < 4:
            fitts_toast.mostrar_toast(self, "LA CONTRASEÑA DEBE TENER AL MENOS 4 CARACTERES", exito=False)
            return
        if p1 != p2:
            fitts_toast.mostrar_toast(self, "LAS CONTRASEÑAS NO COINCIDEN", exito=False)
            return

        if not fitts_db:
            fitts_toast.mostrar_toast(self, "NO HAY CONEXIÓN A LA BASE DE DATOS", exito=False)
            return

        try:
            doc = fitts_db.registrar_tester(
                usuario=usuario,
                contrasena=p1,
                nombre=nombre,
                correo=correo,
                rol="super_tester",
                creado_por="sistema"
            )
            self.datos_tester = doc
            fitts_toast.mostrar_toast(self, f"¡BIENVENIDO SUPER TESTER @{usuario}!")
            self.accept()
        except Exception as exc:
            fitts_toast.mostrar_toast(self, f"ERROR AL REGISTRAR:\n{exc}", exito=False)

    def _build_login_estandar(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(28, 20, 28, 24)
        lay.setSpacing(12)
        _fila_back(lay, self.reject)

        lbl_t = QLabel("Inicio de Sesión — Tester")
        lbl_t.setStyleSheet(qss_titulo())
        lbl_t.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(lbl_t)

        lbl_s = QLabel("Ingresa tus credenciales de evaluador para acceder:")
        lbl_s.setStyleSheet(qss_subtitulo())
        lbl_s.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(lbl_s)

        form = QFormLayout()
        form.setSpacing(12)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

        self.inp_usuario = QLineEdit()
        self.inp_usuario.setPlaceholderText("Usuario o correo electrónico")

        self.inp_password = QLineEdit()
        self.inp_password.setEchoMode(QLineEdit.EchoMode.Password)
        self.inp_password.setPlaceholderText("Contraseña")
        self.inp_password.returnPressed.connect(self._iniciar_sesion)

        form.addRow("Usuario / Correo:", self.inp_usuario)
        form.addRow("Contraseña:", self.inp_password)

        lay.addLayout(form)
        lay.addStretch()

        fila = QHBoxLayout()
        fila.setSpacing(12)

        btn_cancelar = QPushButton("Atrás")
        btn_cancelar.setObjectName("sec")
        btn_cancelar.clicked.connect(self.reject)

        btn_entrar = QPushButton("Entrar")
        _suffix_avanzar(btn_entrar)
        btn_entrar.clicked.connect(self._iniciar_sesion)
        btn_entrar.setDefault(True)
        for ed in (self.inp_usuario, self.inp_password):
            ed.returnPressed.connect(self._iniciar_sesion)

        fila.addWidget(btn_cancelar)
        fila.addStretch()
        fila.addWidget(btn_entrar)
        lay.addLayout(fila)

        self.inp_usuario.setFocus()

    def _iniciar_sesion(self):
        identificador = self.inp_usuario.text().strip()
        contrasena = self.inp_password.text().strip()

        if not identificador:
            fitts_toast.mostrar_toast(self, "INGRESA TU USUARIO O CORREO", exito=False)
            return
        if not contrasena:
            fitts_toast.mostrar_toast(self, "INGRESA TU CONTRASEÑA", exito=False)
            return

        if not fitts_db:
            fitts_toast.mostrar_toast(self, "NO HAY CONEXIÓN A LA BASE DE DATOS", exito=False)
            return

        try:
            doc = fitts_db.autenticar_tester(identificador, contrasena)
            if not doc:
                fitts_toast.mostrar_toast(self, "CREDENCIALES INCORRECTAS", exito=False)
                return

            self.datos_tester = doc
            rol_txt = "Super Tester" if doc.get("rol") == "super_tester" else "Tester"
            fitts_toast.mostrar_toast(self, f"SESIÓN INICIADA: {doc.get('nombre') or doc.get('usuario')} ({rol_txt})")
            self.accept()
        except ValueError as exc:
            # Casos de negocio (p.ej. cuenta inactiva): mostrar mensaje tal cual
            fitts_toast.mostrar_toast(self, str(exc).upper(), exito=False)
        except Exception:
            # Fallos de red/servidor (p.ej. cluster pausado, sin internet)
            fitts_toast.mostrar_toast(
                self,
                "SIN CONEXIÓN A LA BASE DE DATOS:\n"
                "REVISA TU INTERNET O QUE EL CLUSTER DE MONGODB ESTÉ ACTIVO",
                exito=False,
            )


# ─────────────────────────────────────────────────────────────────────────────
#  VISTA PRINCIPAL: FittsLoginView / Pantalla de Bienvenida
# ─────────────────────────────────────────────────────────────────────────────
class FittsLoginView(QWidget):
    tester_solicitado = pyqtSignal()
    tester_autenticado = pyqtSignal(dict)
    usuario_solicitado = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("root")
        self.setStyleSheet(ESTILO_BIENVENIDA)
        self.datos_tester_activo = None
        self._build_ui()

    def _build_ui(self):
        root_lay = QVBoxLayout(self)
        root_lay.setContentsMargins(0, 0, 0, 0)

        panel = QFrame()
        panel.setObjectName("panel_central")

        panel_lay = QVBoxLayout(panel)
        panel_lay.setContentsMargins(40, 40, 40, 40)
        panel_lay.setSpacing(0)

        panel_lay.addStretch(3)

        fila_logos = QHBoxLayout()
        fila_logos.setAlignment(Qt.AlignmentFlag.AlignCenter)
        fila_logos.setSpacing(20)

        self.lbl_logo = QLabel()
        self.lbl_logo.setObjectName("logo_inicio")
        self.lbl_logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        configurar_logo_dinamico(self.lbl_logo, max_w=190, max_h=120, parent_widget=self)
        fila_logos.addWidget(self.lbl_logo)

        self.lbl_logo_ux = QLabel()
        self.lbl_logo_ux.setObjectName("logo_inicio")
        self.lbl_logo_ux.setAlignment(Qt.AlignmentFlag.AlignCenter)
        px_ux = obtener_pixmap_logo_ux(max_w=140, max_h=90)
        if px_ux and not px_ux.isNull():
            self.lbl_logo_ux.setPixmap(px_ux)
        fila_logos.addWidget(self.lbl_logo_ux)

        panel_lay.addLayout(fila_logos)
        panel_lay.addSpacing(24)

        # Tarjeta de login: todo el formulario dentro de un cuadro blanco
        form_w = QFrame()
        form_w.setObjectName("login_card")
        form_w.setFixedWidth(400)
        form_w.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Maximum)
        form_lay = QVBoxLayout(form_w)
        form_lay.setContentsMargins(30, 26, 30, 26)
        form_lay.setSpacing(0)

        lbl_t = QLabel("Iniciar Sesión")
        lbl_t.setStyleSheet(qss_titulo())
        lbl_t.setAlignment(Qt.AlignmentFlag.AlignCenter)
        form_lay.addWidget(lbl_t)
        form_lay.addSpacing(8)

        lbl_s = QLabel("Ingresa tus credenciales de evaluador\no continúa como usuario.")
        lbl_s.setStyleSheet(qss_subtitulo())
        lbl_s.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_s.setWordWrap(True)
        form_lay.addWidget(lbl_s)
        form_lay.addSpacing(20)

        self.inp_usuario = QLineEdit()
        self.inp_usuario.setPlaceholderText("Usuario o correo electrónico")
        self.inp_usuario.setFixedHeight(46)
        self.inp_usuario.returnPressed.connect(self._iniciar_sesion)
        form_lay.addWidget(self.inp_usuario)
        form_lay.addSpacing(10)

        self.inp_password = QLineEdit()
        self.inp_password.setEchoMode(QLineEdit.EchoMode.Password)
        self.inp_password.setPlaceholderText("Contraseña")
        self.inp_password.setFixedHeight(46)
        self.inp_password.returnPressed.connect(self._iniciar_sesion)
        form_lay.addWidget(self.inp_password)
        form_lay.addSpacing(16)

        btn_ingresar = QPushButton("Ingresar")
        btn_ingresar.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        btn_ingresar.setStyleSheet(qss_btn_primario())
        _suffix_avanzar(btn_ingresar)
        btn_ingresar.clicked.connect(self._iniciar_sesion)
        btn_ingresar.setDefault(True)
        form_lay.addWidget(btn_ingresar)
        form_lay.addSpacing(18)

        sep = QFrame()
        sep.setFixedHeight(1)
        sep.setStyleSheet(f"background:{BORDE}; border:none;")
        form_lay.addWidget(sep)
        form_lay.addSpacing(18)

        btn_usuario = QPushButton("USUARIO")
        btn_usuario.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        btn_usuario.setStyleSheet(qss_btn_secundario())
        btn_usuario.clicked.connect(self.usuario_solicitado.emit)
        form_lay.addWidget(btn_usuario)

        panel_lay.addWidget(form_w, alignment=Qt.AlignmentFlag.AlignHCenter)
        panel_lay.addStretch(4)

        root_lay.addWidget(panel)

    def showEvent(self, e):
        super().showEvent(e)
        self.inp_usuario.setFocus()

    def _iniciar_sesion(self):
        """Autenticación del Tester directamente desde la pantalla principal."""
        identificador = self.inp_usuario.text().strip()
        contrasena = self.inp_password.text().strip()

        if not identificador:
            fitts_toast.mostrar_toast(self, "INGRESA TU USUARIO O CORREO", exito=False)
            return
        if not contrasena:
            fitts_toast.mostrar_toast(self, "INGRESA TU CONTRASEÑA", exito=False)
            return

        if not fitts_db:
            fitts_toast.mostrar_toast(self, "NO HAY CONEXIÓN A LA BASE DE DATOS", exito=False)
            return

        try:
            doc = fitts_db.autenticar_tester(identificador, contrasena)
            if not doc:
                fitts_toast.mostrar_toast(self, "CREDENCIALES INCORRECTAS", exito=False)
                return

            self.datos_tester_activo = doc
            rol_txt = "Super Tester" if doc.get("rol") == "super_tester" else "Tester"
            fitts_toast.mostrar_toast(self, f"SESIÓN INICIADA: {doc.get('nombre') or doc.get('usuario')} ({rol_txt})")
            self.tester_autenticado.emit(doc)
        except ValueError as exc:
            # Casos de negocio (p.ej. cuenta inactiva): mostrar mensaje tal cual
            fitts_toast.mostrar_toast(self, str(exc).upper(), exito=False)
        except Exception:
            # Fallos de red/servidor (p.ej. cluster pausado, sin internet)
            fitts_toast.mostrar_toast(
                self,
                "SIN CONEXIÓN A LA BASE DE DATOS:\n"
                "REVISA TU INTERNET O QUE EL CLUSTER DE MONGODB ESTÉ ACTIVO",
                exito=False,
            )


BienvenidaWindow = FittsLoginView


class DialogoDatosAdicionales(QDialog):
    """Formulario de datos de prueba: SITIO WEB, NAVEGADOR, FECHA.
    - ATRÁS vuelve al Formulario de Registro
    - SIGUIENTE acepta y devuelve datos"""

    def __init__(self, parent=None, url_predefinida=""):
        super().__init__(parent)
        self.setWindowTitle("Formulario de Registro - Datos Prueba")
        self.setFixedSize(500, 380)
        self.setStyleSheet(_ESTILO)
        self.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.MSWindowsFixedSizeDialogHint)
        self.datos = {}
        self.url_predefinida = url_predefinida
        self._build()

    def closeEvent(self, e):
        self.done(QDialog.DialogCode.Rejected)
        e.accept()

    def _build(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(28, 16, 28, 24)
        lay.setSpacing(12)
        _fila_back(lay, self.reject)

        titulo = QLabel("Datos prueba")
        titulo.setStyleSheet("font-size:18px;font-weight:800; color:#111827;")
        titulo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(titulo)

        sub = QLabel("Información de la prueba")
        sub.setStyleSheet(qss_subtitulo())
        sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(sub)

        form = QFormLayout()
        form.setSpacing(10)

        self.inp_sitio = QLineEdit()
        self.inp_sitio.setPlaceholderText("https://ejemplo.com")
        self.inp_sitio.returnPressed.connect(self._validar)
        if self.url_predefinida:
            self.inp_sitio.setText(quitar_barra_final(self.url_predefinida))

        self.cmb_navegador = QComboBox()
        self.cmb_navegador.addItems(["Chrome","Firefox","Edge","Safari","Opera","Brave"])

        self.date_eval = QDateEdit()
        self.date_eval.setCalendarPopup(True)
        self.date_eval.setDate(QDate.currentDate())
        # Mismo rango normal de fecha que el registro del usuario
        self.date_eval.setMinimumDate(QDate(QDate.currentDate().year() - 1, 1, 1))
        self.date_eval.setMaximumDate(QDate.currentDate().addMonths(1))

        form.addRow("SITIO WEB A MEDIR", self.inp_sitio)
        form.addRow("NAVEGADOR USADO", self.cmb_navegador)
        form.addRow("FECHA DE EVALUACIÓN", self.date_eval)

        lay.addLayout(form)
        lay.addStretch()

        fila = QHBoxLayout()
        fila.setAlignment(Qt.AlignmentFlag.AlignCenter)
        btn_atras = QPushButton("Atrás")
        btn_atras.setObjectName("sec")
        btn_atras.clicked.connect(self.reject)

        btn_sig = QPushButton("Siguiente")
        _suffix_avanzar(btn_sig)
        btn_sig.clicked.connect(self._validar)
        btn_sig.setDefault(True)

        fila.addWidget(btn_atras)
        fila.addSpacing(20)
        fila.addWidget(btn_sig)
        lay.addLayout(fila)

    def _validar(self):
        ventana_modulo = self.parent() or self
        sitio = self.inp_sitio.text().strip()
        if not sitio:
            fitts_toast.mostrar_toast(ventana_modulo, "COMPLETA EL CAMPO SITIO WEB A MEDIR", exito=False)
            return
        if not validar_url(sitio):
            fitts_toast.mostrar_toast(ventana_modulo, mensaje_error_url(), exito=False)
            return
        if not validar_fecha_registro(self.date_eval.date().toPyDate()):
            fitts_toast.mostrar_toast(ventana_modulo, mensaje_error_fecha(), exito=False)
            self.date_eval.setStyleSheet(self.date_eval.styleSheet() + f"border-color:{ERROR};")
            return
        navegador = self.cmb_navegador.currentText()
        self.datos = {
            "sitio_web": sitio,
            "navegador": navegador,
            "fecha_evaluacion": self.date_eval.date().toString("yyyy-MM-dd"),
        }
        self.accept()


# ─────────────────────────────────────────────────────────────────────────────
#  DIÁLOGO ESCOLARIDAD Y CORREO — paso intermedio del registro
# ─────────────────────────────────────────────────────────────────────────────
class DialogoEscolaridadCorreo(QDialog):
    """Formulario intermedio: NIVEL DE ESCOLARIDAD, CORREO ELECTRÓNICO.
    - ATRÁS vuelve al DialogoFormularioRegistro
    - SIGUIENTE abre DialogoDatosAdicionales"""

    def __init__(self, parent=None, url_predefinida=""):
        super().__init__(parent)
        self.setWindowTitle("Formulario de Registro - Nivel de Escolaridad")
        self.setFixedSize(460, 300)
        self.setStyleSheet(_ESTILO)
        self.setWindowFlags(
            Qt.WindowType.Dialog | Qt.WindowType.MSWindowsFixedSizeDialogHint
        )
        self.datos = {}
        self.url_predefinida = url_predefinida
        self._build()

    def closeEvent(self, e):
        self.done(QDialog.DialogCode.Rejected)
        e.accept()

    def _build(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(28, 16, 28, 24)
        lay.setSpacing(12)
        _fila_back(lay, self.reject)

        titulo = QLabel("Nivel de escolaridad")
        titulo.setStyleSheet("font-size:18px;font-weight:800; color:#111827;")
        titulo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(titulo)

        sub = QLabel("Datos académicos")
        sub.setStyleSheet(qss_subtitulo())
        sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(sub)

        form = QFormLayout()
        form.setSpacing(10)

        self.cmb_escolaridad = QComboBox()
        self.cmb_escolaridad.addItems(["Primaria", "Secundaria", "Pregrado", "Posgrado", "Otro"])

        self.inp_correo = QLineEdit()
        self.inp_correo.setPlaceholderText("correo@ejemplo.com")
        self.inp_correo.returnPressed.connect(self._validar)

        form.addRow("NIVEL DE ESCOLARIDAD", self.cmb_escolaridad)
        form.addRow("CORREO ELECTRÓNICO", self.inp_correo)

        lay.addLayout(form)
        lay.addStretch()

        fila = QHBoxLayout()
        fila.setAlignment(Qt.AlignmentFlag.AlignCenter)
        btn_atras = QPushButton("Atrás")
        btn_atras.setObjectName("sec")
        btn_atras.clicked.connect(self.reject)

        btn_sig = QPushButton("Siguiente")
        _suffix_avanzar(btn_sig)
        btn_sig.clicked.connect(self._validar)
        btn_sig.setDefault(True)

        fila.addWidget(btn_atras)
        fila.addSpacing(20)
        fila.addWidget(btn_sig)
        lay.addLayout(fila)

    def _validar(self):
        ventana_modulo = self.parent() or self
        if not self.inp_correo.text().strip():
            fitts_toast.mostrar_toast(ventana_modulo, "COMPLETA EL CAMPO CORREO ELECTRÓNICO", exito=False)
            return
        correo = self.inp_correo.text().strip()
        if not validar_correo(correo):
            fitts_toast.mostrar_toast(ventana_modulo, mensaje_error_correo(), exito=False)
            return
        self.datos = {
            "escolaridad": self.cmb_escolaridad.currentText(),
            "correo": correo,
        }
        dlg = DialogoDatosAdicionales(self.parent() or self, self.url_predefinida)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self.datos.update(dlg.datos)
            self.accept()


# ─────────────────────────────────────────────────────────────────────────────
#  DIÁLOGO FORMULARIO DE REGISTRO — "FORMULARIO DE REGISTRO"
# ─────────────────────────────────────────────────────────────────────────────
class DialogoFormularioRegistro(QDialog):
    """Formulario de registro con NOMBRES, APELLIDOS, EDAD.
    - ATRÁS vuelve al DialogoRegistroUsuario
    - SIGUIENTE acepta y devuelve datos"""

    def __init__(self, parent=None, url_predefinida=""):
        super().__init__(parent)
        self.setWindowTitle("Formulario de Registro")
        self.setFixedSize(460, 360)
        self.setStyleSheet(_ESTILO)
        self.setWindowFlags(
            Qt.WindowType.Dialog | Qt.WindowType.MSWindowsFixedSizeDialogHint
        )
        self.datos = {}
        self.url_predefinida = url_predefinida
        self._build()

    def closeEvent(self, e):
        self.done(QDialog.DialogCode.Rejected)
        e.accept()

    def _build(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(28, 16, 28, 24)
        lay.setSpacing(12)
        _fila_back(lay, self.reject)

        titulo = QLabel("Formulario de registro")
        titulo.setStyleSheet("font-size:18px;font-weight:800; color:#111827;")
        titulo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(titulo)

        sub = QLabel("Datos personales")
        sub.setStyleSheet(qss_subtitulo())
        sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(sub)

        form = QFormLayout()
        form.setSpacing(10)

        self.inp_nombres = QLineEdit()
        self.inp_apellidos = QLineEdit()
        self.inp_edad = QSpinBox()
        self.inp_nombres.returnPressed.connect(self._validar)
        self.inp_apellidos.returnPressed.connect(self._validar)
        self.inp_edad.setRange(3, 120)
        self.inp_edad.setValue(20)

        form.addRow("NOMBRES", self.inp_nombres)
        form.addRow("APELLIDOS", self.inp_apellidos)
        form.addRow("EDAD", self.inp_edad)

        lay.addLayout(form)
        lay.addStretch()

        fila = QHBoxLayout()
        fila.setAlignment(Qt.AlignmentFlag.AlignCenter)
        btn_atras = QPushButton("Atrás")
        btn_atras.setObjectName("sec")
        btn_atras.clicked.connect(self.reject)

        btn_sig = QPushButton("Siguiente")
        _suffix_avanzar(btn_sig)
        btn_sig.clicked.connect(self._validar)
        btn_sig.setDefault(True)

        fila.addWidget(btn_atras)
        fila.addSpacing(20)
        fila.addWidget(btn_sig)
        lay.addLayout(fila)

    def _validar(self):
        ventana_modulo = self.parent() or self
        if not self.inp_nombres.text().strip():
            fitts_toast.mostrar_toast(ventana_modulo, "COMPLETA EL CAMPO NOMBRES", exito=False)
            return
        if not validar_sin_caracteres_especiales(self.inp_nombres.text().strip(), permitir_numeros=False):
            fitts_toast.mostrar_toast(ventana_modulo, "NO SE ACEPTAN CARACTERES ESPECIALES EN EL CAMPO NOMBRES", exito=False)
            return
        if not self.inp_apellidos.text().strip():
            fitts_toast.mostrar_toast(ventana_modulo, "COMPLETA EL CAMPO APELLIDOS", exito=False)
            return
        if not validar_sin_caracteres_especiales(self.inp_apellidos.text().strip(), permitir_numeros=False):
            fitts_toast.mostrar_toast(ventana_modulo, "NO SE ACEPTAN CARACTERES ESPECIALES EN EL CAMPO APELLIDOS", exito=False)
            return

        self.datos = {
            "nombres": self.inp_nombres.text().strip(),
            "apellidos": self.inp_apellidos.text().strip(),
            "edad": self.inp_edad.value(),
        }

        dlg = DialogoEscolaridadCorreo(self.parent() or self, self.url_predefinida)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self.datos.update(dlg.datos)
            self.accept()





# ─────────────────────────────────────────────────────────────────────────────
#  DIÁLOGO REGISTRO DE USUARIO — "REGISTRE UN USUARIO"
# ─────────────────────────────────────────────────────────────────────────────
class DialogoRegistroUsuario(QDialog):
    """Ventana que aparece tras pulsar SIGUIENTE en CARGAR DATOS.
    Muestra el texto 'REGISTRE UN USUARIO' y un botón 'REGISTRAR USUARIO'
    que abre el formulario de registro."""

    def __init__(self, parent=None, url_predefinida=""):
        super().__init__(parent)
        self.setWindowTitle("Registrar Usuario")
        self.setFixedSize(420, 240)
        self.setStyleSheet(_ESTILO)
        self.setWindowFlags(
            Qt.WindowType.Dialog | Qt.WindowType.MSWindowsFixedSizeDialogHint
        )
        self.datos_usuario = None
        self.url_predefinida = url_predefinida
        self._build()

    def _build(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(28, 16, 28, 24)
        lay.setSpacing(12)
        _fila_back(lay, self.reject)

        lbl = QLabel("Registre un usuario")
        lbl.setStyleSheet("font-size:16px;font-weight:800; color:#111827; letter-spacing:0.5px;")
        lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(lbl)

        lay.addStretch()

        fila = QHBoxLayout()
        fila.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.btn_registrar = QPushButton("Registrar usuario")
        self.btn_registrar.setFixedWidth(200)
        self.btn_registrar.setDefault(True)
        self.btn_registrar.setAutoDefault(True)
        self.btn_registrar.clicked.connect(self._abrir_formulario)
        fila.addWidget(self.btn_registrar)
        lay.addLayout(fila)
        self.btn_registrar.setFocus()

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self._abrir_formulario()
            event.accept()
            return
        super().keyPressEvent(event)

    def _abrir_formulario(self):
        # pasar la ventana del módulo como padre del formulario para que los toast aparezcan ahí
        dlg = DialogoFormularioRegistro(self.parent(), self.url_predefinida)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self.datos_usuario = dlg.datos
            self.accept()


class DialogoHistorialPruebasTester(QDialog):
    def __init__(self, sesiones: list, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Resultados de pruebas de usuarios — MongoDB")
        self.setMinimumSize(980, 640)
        self.setStyleSheet(_ESTILO)
        self.sesiones = sesiones or []
        self.sesiones_filtradas = list(self.sesiones)
        self.sesion_seleccionada = None
        self._build_ui()
        self._cargar_sesiones()

    def _build_ui(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 16, 20, 20)
        lay.setSpacing(12)

        top_bar = QHBoxLayout()
        btn_back = BotonVolver()
        btn_back.clicked.connect(self.reject)
        top_bar.addWidget(btn_back)
        top_bar.addSpacing(10)

        lbl_titulo = QLabel("Historial de pruebas de usuarios")
        lbl_titulo.setStyleSheet(qss_titulo())
        top_bar.addWidget(lbl_titulo)
        top_bar.addStretch()

        self.inp_buscar = QLineEdit()
        self.inp_buscar.setPlaceholderText("Buscar por usuario, correo o conjunto...")
        self.inp_buscar.setFixedWidth(300)
        self.inp_buscar.textChanged.connect(self._filtrar_sesiones)
        top_bar.addWidget(self.inp_buscar)
        lay.addLayout(top_bar)

        splitter = QSplitter(Qt.Orientation.Vertical)

        panel_sesiones = QWidget()
        sesiones_lay = QVBoxLayout(panel_sesiones)
        sesiones_lay.setContentsMargins(0, 0, 0, 0)
        sesiones_lay.setSpacing(6)
        lbl_sesiones = QLabel("Sesiones evaluadas")
        lbl_sesiones.setStyleSheet(qss_subtitulo())
        sesiones_lay.addWidget(lbl_sesiones)

        self.tabla_sesiones = QTableWidget()
        self.tabla_sesiones.setColumnCount(8)
        self.tabla_sesiones.setHorizontalHeaderLabels([
            "Fecha", "Usuario", "Correo", "Conjunto",
            "Tareas", "Completadas", "MT real prom.", "Δ promedio",
        ])
        header = self.tabla_sesiones.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.tabla_sesiones.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.tabla_sesiones.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.tabla_sesiones.itemSelectionChanged.connect(self._on_sesion_seleccionada)
        sesiones_lay.addWidget(self.tabla_sesiones)
        splitter.addWidget(panel_sesiones)

        panel_detalle = QWidget()
        detalle_lay = QVBoxLayout(panel_detalle)
        detalle_lay.setContentsMargins(0, 8, 0, 0)
        detalle_lay.setSpacing(8)

        self.card_info = QFrame()
        self.card_info.setStyleSheet(
            f"background:{CARD};border:1px solid {BORDE};border-radius:8px;padding:8px 12px;"
        )
        info_lay = QHBoxLayout(self.card_info)
        info_lay.setContentsMargins(8, 4, 8, 4)
        self.lbl_info_usuario = QLabel("Seleccione una sesión para ver el desglose detallado.")
        self.lbl_info_usuario.setStyleSheet(f"color:{TEXTO};font-size:12px;font-weight:600;")
        self.lbl_info_usuario.setWordWrap(True)
        info_lay.addWidget(self.lbl_info_usuario)
        detalle_lay.addWidget(self.card_info)

        self.tabla_tareas = QTableWidget()
        self.tabla_tareas.setColumnCount(9)
        self.tabla_tareas.setHorizontalHeaderLabels([
            "Tarea", "Estado", "A (px)", "W (px)", "ID (bits)",
            "MT teórico (ms)", "MT real (ms)", "Δ (ms)", "Clics",
        ])
        self.tabla_tareas.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.tabla_tareas.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        detalle_lay.addWidget(self.tabla_tareas)
        splitter.addWidget(panel_detalle)
        splitter.setSizes([260, 260])
        lay.addWidget(splitter, 1)

        acciones = QHBoxLayout()
        acciones.setSpacing(12)
        self.btn_csv = QPushButton("Exportar CSV de sesión")
        self.btn_csv.setObjectName("sec")
        self.btn_csv.setEnabled(False)
        self.btn_csv.clicked.connect(self._exportar_csv)
        self.btn_pdf = QPushButton("Generar PDF de sesión")
        self.btn_pdf.setEnabled(False)
        self.btn_pdf.clicked.connect(self._generar_pdf)
        btn_cerrar = QPushButton("Cerrar")
        btn_cerrar.setObjectName("sec")
        btn_cerrar.clicked.connect(self.accept)
        acciones.addWidget(self.btn_csv)
        acciones.addWidget(self.btn_pdf)
        acciones.addStretch()
        acciones.addWidget(btn_cerrar)
        lay.addLayout(acciones)

    def _cargar_sesiones(self):
        self.tabla_sesiones.setRowCount(0)
        self.tabla_tareas.setRowCount(0)
        self.btn_csv.setEnabled(False)
        self.btn_pdf.setEnabled(False)
        self.lbl_info_usuario.setText("Seleccione una sesión para ver el desglose detallado.")

        for row, sesion in enumerate(self.sesiones_filtradas):
            self.tabla_sesiones.insertRow(row)
            fecha = sesion.get("fecha")
            if isinstance(fecha, datetime):
                fecha_texto = fecha.strftime("%d/%m/%Y %H:%M")
            else:
                fecha_texto = str(fecha or "")[:16]

            resultados = sesion.get("resultados", [])
            resumen = sesion.get("resumen", {})
            total = resumen.get("total_tareas", len(resultados))
            completadas = resumen.get("completadas", total)
            mt_prom = float(resumen.get('mt_real_promedio') or 0.0)
            delta_prom = float(resumen.get('delta_promedio') or 0.0)
            valores = [
                fecha_texto,
                sesion.get("usuario", "Anónimo"),
                sesion.get("correo", "—"),
                sesion.get("conjunto_nombre", "—"),
                str(total),
                f"{completadas} / {total}",
                f"{mt_prom:.1f} ms",
                f"{delta_prom:+.1f} ms",
            ]
            for columna, texto in enumerate(valores):
                item = QTableWidgetItem(texto)
                item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                if columna in (0, 4, 5, 6, 7):
                    item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.tabla_sesiones.setItem(row, columna, item)

        if self.sesiones_filtradas:
            self.tabla_sesiones.selectRow(0)

    def _filtrar_sesiones(self, query: str):
        query = query.strip().lower()
        if not query:
            self.sesiones_filtradas = list(self.sesiones)
        else:
            self.sesiones_filtradas = [
                sesion for sesion in self.sesiones
                if query in str(sesion.get("usuario", "")).lower()
                or query in str(sesion.get("correo", "")).lower()
                or query in str(sesion.get("conjunto_nombre", "")).lower()
            ]
        self._cargar_sesiones()

    def _on_sesion_seleccionada(self):
        filas = self.tabla_sesiones.selectionModel().selectedRows()
        if not filas:
            self.sesion_seleccionada = None
            self.btn_csv.setEnabled(False)
            self.btn_pdf.setEnabled(False)
            return

        indice = filas[0].row()
        if not 0 <= indice < len(self.sesiones_filtradas):
            return

        sesion = self.sesiones_filtradas[indice]
        self.sesion_seleccionada = sesion
        self.btn_csv.setEnabled(True)
        self.btn_pdf.setEnabled(True)
        self.lbl_info_usuario.setText(
            f"<b>Usuario:</b> {sesion.get('usuario', '—')}   |   "
            f"<b>Correo:</b> {sesion.get('correo') or '—'}   |   "
            f"<b>Edad:</b> {sesion.get('edad') or '—'}   |   "
            f"<b>Escolaridad:</b> {sesion.get('escolaridad') or '—'}   |   "
            f"<b>Navegador:</b> {sesion.get('navegador') or '—'}   |   "
            f"<b>Sitio web:</b> {sesion.get('sitio_web') or '—'}"
        )

        self.tabla_tareas.setRowCount(0)
        for fila, tarea in enumerate(sesion.get("resultados", [])):
            self.tabla_tareas.insertRow(fila)
            if "exito" in tarea:
                estado = "Éxito" if tarea["exito"] else "Fallo"
                color_estado = "#0F7B3F" if tarea["exito"] else ERROR
            elif tarea.get("timeout"):
                estado = "Tiempo agotado"
                color_estado = ERROR
            else:
                estado = "Completada"
                color_estado = "#0F7B3F"
            valores = [
                tarea.get("nombre", f"Tarea {fila + 1}"),
                estado,
                self._formatear_numero(tarea.get("A"), ".0f"),
                self._formatear_numero(tarea.get("W"), ".0f"),
                self._formatear_numero(tarea.get("ID"), ".3f"),
                self._formatear_numero(tarea.get("mt_teorico"), ".1f"),
                self._formatear_numero(tarea.get("mt_real"), ".0f"),
                self._formatear_numero(tarea.get("delta"), "+.0f"),
                str(tarea.get("clics", 0)),
            ]
            for columna, texto in enumerate(valores):
                item = QTableWidgetItem(texto)
                item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                if columna == 1:
                    item.setForeground(QColor(color_estado))
                if columna > 0:
                    item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.tabla_tareas.setItem(fila, columna, item)

    @staticmethod
    def _formatear_numero(valor, formato):
        return format(valor, formato) if isinstance(valor, (int, float)) else str(valor or "")

    @staticmethod
    def _estado_tarea(tarea):
        if "exito" in tarea:
            return "Éxito" if tarea["exito"] else "Fallo"
        return "Tiempo agotado" if tarea.get("timeout") else "Completada"

    def _exportar_csv(self):
        if not self.sesion_seleccionada:
            return
        sesion = self.sesion_seleccionada
        usuario = str(sesion.get("usuario", "usuario")).replace(" ", "_")
        nombre = f"Reporte_{usuario}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        ruta, _ = QFileDialog.getSaveFileName(self, "Exportar reporte CSV", nombre, "CSV (*.csv)")
        if not ruta:
            return
        try:
            with open(ruta, "w", encoding="utf-8-sig", newline="") as archivo:
                writer = csv.writer(archivo)
                writer.writerow(["FITTS LAB - REPORTE DE EVALUACIÓN DE USUARIO"])
                for etiqueta, clave in (
                    ("Usuario", "usuario"), ("Correo", "correo"),
                    ("Edad", "edad"), ("Escolaridad", "escolaridad"),
                    ("Navegador", "navegador"), ("Sitio web", "sitio_web"),
                    ("Conjunto de pruebas", "conjunto_nombre"),
                ):
                    writer.writerow([etiqueta, sesion.get(clave, "")])
                writer.writerow([])
                writer.writerow([
                    "Tarea", "Estado", "A (px)", "W (px)", "ID (bits)",
                    "MT teórico (ms)", "MT real (ms)", "Delta (ms)", "Clics",
                ])
                for tarea in sesion.get("resultados", []):
                    writer.writerow([
                        tarea.get("nombre", ""), self._estado_tarea(tarea),
                        tarea.get("A", ""), tarea.get("W", ""), tarea.get("ID", ""),
                        tarea.get("mt_teorico", ""), tarea.get("mt_real", ""),
                        tarea.get("delta", ""), tarea.get("clics", 1),
                    ])
            fitts_toast.mostrar_toast(self, f"CSV EXPORTADO EXITOSAMENTE:\n{os.path.basename(ruta)}")
        except Exception as exc:
            fitts_toast.mostrar_toast(self, f"ERROR AL EXPORTAR CSV:\n{exc}", exito=False)

    def _generar_pdf(self):
        if not self.sesion_seleccionada:
            return
        sesion = self.sesion_seleccionada

        nombre_usr = str(sesion.get("nombre_pila") or sesion.get("usuario", "usuario")).replace(" ", "_")
        fecha_str = datetime.now().strftime("%Y%m%d_%H%M%S")
        sug_nom = f"Reporte_Web_Fitts_{nombre_usr}_{fecha_str}.pdf"
        ruta, _ = QFileDialog.getSaveFileName(self, "Guardar Reporte PDF", sug_nom, "PDF (*.pdf)")
        if not ruta:
            return

        try:
            import os
            import sys
            import tempfile
            from reportlab.lib import colors as rl_colors
            from reportlab.lib.pagesizes import LETTER
            from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
            from reportlab.lib.units import inch
            from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle, Image as RLImage, PageBreak

            estilos = getSampleStyleSheet()

            title_style = ParagraphStyle(
                'CustomTitle', parent=estilos['Title'],
                fontSize=22, textColor=rl_colors.HexColor("#111827"),
                spaceAfter=5, fontName="Helvetica-Bold"
            )
            subtitle_style = ParagraphStyle(
                'SubTitle', parent=estilos['Title'], 
                fontSize=14, textColor=rl_colors.HexColor("#4B5563"), 
                spaceAfter=25, fontName="Helvetica"
            )
            h2_style = ParagraphStyle(
                'CustomH2', parent=estilos['Heading2'],
                fontSize=14, textColor=rl_colors.HexColor("#111827"),
                spaceAfter=12, spaceBefore=20, fontName="Helvetica-Bold",
                borderPadding=6, backColor=rl_colors.HexColor("#F7F7F8")
            )

            elementos = []

            # Encabezado
            elementos.append(Paragraph("<b>Reporte de Evaluación - Ley de Fitts</b>", title_style))
            elementos.append(Paragraph("Módulo de Evaluación Web", subtitle_style))

            # Información General (en una tabla)
            nombre_pila = sesion.get("nombre_pila") or ""
            apellido = sesion.get("apellido") or ""
            if nombre_pila or apellido:
                nom_completo = f"{nombre_pila} {apellido}".strip()
            else:
                nom_completo = str(sesion.get("usuario", "") or "Anónimo")

            edad = sesion.get("edad", "N/A")
            escolaridad = sesion.get("escolaridad", "N/A")
            edad_esc = f"{edad} años / {escolaridad}" if str(edad) != "N/A" else f"{escolaridad}"

            fecha_eval = sesion.get("fecha_evaluacion")
            if not fecha_eval:
                fecha_obj = sesion.get("fecha")
                if isinstance(fecha_obj, datetime):
                    fecha_eval = fecha_obj.strftime("%Y-%m-%d")
                else:
                    fecha_eval = str(fecha_obj or "")[:10] or datetime.now().strftime("%Y-%m-%d")

            info_data = [
                ["Información del Participante", ""],
                ["Nombre Completo:", nom_completo],
                ["Edad / Escolaridad:", edad_esc],
                ["Correo Electrónico:", f"{sesion.get('correo', 'N/A')}"],
                ["Información de la Prueba", ""],
                ["Conjunto de Tareas:", f"{sesion.get('conjunto_nombre', 'N/A')}"],
                ["Navegador Utilizado:", f"{sesion.get('navegador', 'N/A')}"],
                ["Fecha de Evaluación:", f"{fecha_eval}"],
            ]

            info_table = Table(info_data, colWidths=[2.5*inch, 4.4*inch])
            info_table.setStyle(TableStyle([
                # Secciones headers
                ('SPAN', (0, 0), (1, 0)),
                ('SPAN', (0, 4), (1, 4)),
                ('BACKGROUND', (0, 0), (1, 0), rl_colors.HexColor("#E5E7EB")),
                ('BACKGROUND', (0, 4), (1, 4), rl_colors.HexColor("#E5E7EB")),
                ('TEXTCOLOR', (0, 0), (1, 0), rl_colors.HexColor("#111827")),
                ('TEXTCOLOR', (0, 4), (1, 4), rl_colors.HexColor("#111827")),
                ('FONTNAME', (0, 0), (1, 0), 'Helvetica-Bold'),
                ('FONTNAME', (0, 4), (1, 4), 'Helvetica-Bold'),
                ('ALIGN', (0, 0), (1, 0), 'CENTER'),
                ('ALIGN', (0, 4), (1, 4), 'CENTER'),
                ('BOTTOMPADDING', (0, 0), (1, 0), 6),
                ('BOTTOMPADDING', (0, 4), (1, 4), 6),
                # Datos
                ('FONTNAME', (0, 1), (0, 3), 'Helvetica-Bold'),
                ('FONTNAME', (0, 5), (0, 7), 'Helvetica-Bold'),
                ('TEXTCOLOR', (0, 1), (1, -1), rl_colors.HexColor("#4B5563")),
                ('ALIGN', (0, 1), (0, -1), 'RIGHT'),
                ('ALIGN', (1, 1), (1, -1), 'LEFT'),
                ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
                ('LINEBELOW', (0, 1), (1, 3), 0.5, rl_colors.HexColor("#F7F7F8")),
                ('LINEBELOW', (0, 5), (1, 7), 0.5, rl_colors.HexColor("#F7F7F8")),
                ('BOTTOMPADDING', (0, 1), (-1, -1), 5),
                ('TOPPADDING', (0, 1), (-1, -1), 5),
            ]))
            elementos.append(info_table)
            elementos.append(Spacer(1, 20))

            # Resumen de Resultados
            elementos.append(Paragraph("Resultados por Tarea", h2_style))

            datos = [["Tarea", "A (px)", "W (px)", "ID (bits)", "MT Teo.", "MT Real", "Clics"]]
            for r in sesion.get("resultados", []):
                try:
                    a_val = f"{float(r.get('A', 0) or 0):.1f}"
                except Exception:
                    a_val = str(r.get('A', 0))
                try:
                    w_val = f"{float(r.get('W', 0) or 0):.1f}"
                except Exception:
                    w_val = str(r.get('W', 0))
                try:
                    id_val = f"{float(r.get('ID', 0) or 0):.2f}"
                except Exception:
                    id_val = str(r.get('ID', 0))
                try:
                    mt_teo = f"{float(r.get('mt_teorico', 0) or 0):.0f}ms"
                except Exception:
                    mt_teo = f"{r.get('mt_teorico', 0)}ms"
                try:
                    mt_real = f"{float(r.get('mt_real', 0) or 0):.0f}ms"
                except Exception:
                    mt_real = f"{r.get('mt_real', 0)}ms"

                nom_t = str(r.get("nombre", ""))
                datos.append([
                    nom_t[:15] + ("..." if len(nom_t) > 15 else ""),
                    a_val,
                    w_val,
                    id_val,
                    mt_teo,
                    mt_real,
                    str(r.get("clics", 0))
                ])

            tabla_res = Table(datos, repeatRows=1, colWidths=[1.8*inch, 0.7*inch, 0.7*inch, 0.7*inch, 0.8*inch, 0.8*inch, 0.8*inch])
            tabla_res.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), rl_colors.HexColor("#0A66C2")),
                ("TEXTCOLOR", (0, 0), (-1, 0), rl_colors.white),
                ("FONTNAME", (0, 0), (-1, 0), 'Helvetica-Bold'),
                ("ALIGN", (0, 0), (-1, 0), 'CENTER'),
                ("BOTTOMPADDING", (0, 0), (-1, 0), 8),
                ("TOPPADDING", (0, 0), (-1, 0), 8),

                ("GRID", (0, 0), (-1, -1), 0.5, rl_colors.HexColor("#E5E7EB")),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("ALIGN", (1, 0), (-1, -1), "CENTER"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [rl_colors.HexColor("#F7F7F8"), rl_colors.white])
            ]))

            elementos.append(tabla_res)
            elementos.append(PageBreak())

            # Mapas de calor
            _tmp_pdf_slices = []
            conjunto_id = sesion.get("conjunto_id")
            tareas_conjunto = []
            if conjunto_id:
                try:
                    from db import fitts_db
                    conj_doc = fitts_db.obtener_conjunto(str(conjunto_id))
                    if conj_doc and "tareas" in conj_doc:
                        tareas_conjunto = conj_doc["tareas"]
                except Exception:
                    pass

            for idx, r in enumerate(sesion.get("resultados", [])):
                hm = r.get("heatmap")
                b64 = r.get("heatmap_b64") or r.get("imagen_b64") or r.get("captura_b64")
                if (not hm or not os.path.exists(str(hm))) and not b64:
                    try:
                        from db import fitts_db
                        t_ref = tareas_conjunto[idx] if idx < len(tareas_conjunto) else {}
                        u_p = r.get("url_principal") or t_ref.get("url_principal") or sesion.get("sitio_web") or ""
                        u_o = r.get("url_objetivo") or r.get("url") or t_ref.get("url_objetivo") or t_ref.get("url") or ""
                        pag_doc = fitts_db.obtener_pagina_objetivo(u_p, u_o)
                        if pag_doc and pag_doc.get("captura_b64"):
                            b64 = pag_doc["captura_b64"]
                    except Exception as exc_doc:
                        print("[fitts_login_view] Error recuperando página objetivo de colección:", exc_doc)

                if (not hm or not os.path.exists(str(hm))) and b64:
                    import base64
                    try:
                        raw = base64.b64decode(str(b64).split(",")[-1])
                        fd, tmp_b64_path = tempfile.mkstemp(suffix='.png', prefix='heatmap_b64_')
                        os.close(fd)
                        with open(tmp_b64_path, 'wb') as f_out:
                            f_out.write(raw)
                        hm = tmp_b64_path
                        _tmp_pdf_slices.append(tmp_b64_path)
                    except Exception:
                        hm = None

                if hm and os.path.exists(str(hm)):
                    if idx > 0:
                        elementos.append(PageBreak())

                    elementos.append(Paragraph("Mapa de Calor y Análisis Visual", h2_style))

                    task_title = ParagraphStyle('TaskTitle', parent=estilos['Heading3'], textColor=rl_colors.HexColor("#111827"), spaceBefore=10, spaceAfter=4)
                    elementos.append(Paragraph(f"<b>Tarea {idx+1}:</b> {r.get('nombre', '')}", task_title))

                    t_url = r.get("url")
                    t_sel = r.get("selector_css")
                    if (not t_url or not t_sel) and idx < len(tareas_conjunto):
                        t_ref = tareas_conjunto[idx]
                        if not t_url:
                            t_url = t_ref.get("url")
                        if not t_sel:
                            t_sel = t_ref.get("selector_css")
                    url_display = t_url or "N/A"
                    sel_display = t_sel or "N/A"

                    meta_style = ParagraphStyle('Meta', parent=estilos['Normal'], fontSize=9, textColor=rl_colors.HexColor("#6B7280"), spaceAfter=6)
                    elementos.append(Paragraph(f"<b>URL:</b> {url_display} &nbsp;&nbsp;|&nbsp;&nbsp; <b>Selector:</b> {sel_display}", meta_style))

                    try:
                        mt_r_val = f"{float(r.get('mt_real', 0) or 0):.0f}"
                    except Exception:
                        mt_r_val = str(r.get('mt_real', 0))
                    try:
                        mt_t_val = f"{float(r.get('mt_teorico', 0) or 0):.0f}"
                    except Exception:
                        mt_t_val = str(r.get('mt_teorico', 0))

                    stats = f"<b>MT Real:</b> {mt_r_val} ms &nbsp;&nbsp;|&nbsp;&nbsp; <b>MT Teórico:</b> {mt_t_val} ms &nbsp;&nbsp;|&nbsp;&nbsp; <b>Clics:</b> {r.get('clics', 0)}"
                    elementos.append(Paragraph(stats, ParagraphStyle('Stats', parent=estilos['Normal'], fontSize=10, textColor=rl_colors.HexColor("#4B5563"), spaceAfter=8)))

                    img_width = 6.5 * inch
                    import os as _os
                    import math as _math
                    import tempfile as _tempfile
                    from PIL import Image as PILImage
                    try:
                        with PILImage.open(hm) as _pil_img:
                            iw, ih = _pil_img.size
                        aspect = ih / max(1, iw)
                        img_height = img_width * aspect
                        max_parte = 6.9 * inch  # alto visual máximo por página

                        def _tabla_imagen(ruta_img, ancho, alto):
                            tabla = Table([[RLImage(ruta_img, width=ancho, height=alto)]],
                                          colWidths=[ancho + 4])
                            tabla.setStyle(TableStyle([
                                ('BOX', (0,0), (-1,-1), 1, rl_colors.HexColor("#cbd5e1")),
                                ('ALIGN', (0,0), (-1,-1), 'CENTER'),
                                ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
                                ('BOTTOMPADDING', (0,0), (-1,-1), 2),
                                ('TOPPADDING', (0,0), (-1,-1), 2),
                                ('LEFTPADDING', (0,0), (-1,-1), 2),
                                ('RIGHTPADDING', (0,0), (-1,-1), 2),
                            ]))
                            return tabla

                        if img_height > max_parte:
                            n = max(1, int(_math.ceil(img_height / max_parte)))
                            parte_px = max(1, int(_math.ceil(ih / n)))
                            with PILImage.open(hm) as _pil_img:
                                for k in range(n):
                                    top = k * parte_px
                                    bottom = min(ih, top + parte_px)
                                    _crop = _pil_img.crop((0, top, iw, bottom)).copy()
                                    _fd, _tmp = _tempfile.mkstemp(suffix='.png', prefix='heatmap_pdf_')
                                    _os.close(_fd)
                                    _crop.save(_tmp, "PNG")
                                    _tmp_pdf_slices.append(_tmp)
                                    _h_in = img_width * ((bottom - top) / max(1, iw))
                                    if k > 0:
                                        elementos.append(PageBreak())
                                    elementos.append(_tabla_imagen(_tmp, img_width, _h_in))
                        else:
                            elementos.append(_tabla_imagen(hm, img_width, max(img_height, 0.5 * inch)))

                        elementos.append(Spacer(1, 15))
                    finally:
                        pass

            def add_page_number(canvas_obj, doc):
                canvas_obj.saveState()
                canvas_obj.setFont('Helvetica', 9)
                canvas_obj.setFillColor(rl_colors.HexColor("#94a3b8"))
                page_num = f"Página {doc.page}"
                canvas_obj.drawRightString(7.7*inch, 0.4*inch, page_num)
                canvas_obj.drawString(0.8*inch, 0.4*inch, "Generado por Fitts Web Evaluator")
                canvas_obj.setStrokeColor(rl_colors.HexColor("#e2e8f0"))
                canvas_obj.line(0.8*inch, 0.6*inch, 7.7*inch, 0.6*inch)
                canvas_obj.restoreState()

            doc = SimpleDocTemplate(
                ruta, pagesize=LETTER,
                topMargin=0.8 * inch, bottomMargin=0.9 * inch,
                leftMargin=0.8 * inch, rightMargin=0.8 * inch
            )
            doc.build(elementos, onFirstPage=add_page_number, onLaterPages=add_page_number)

            for _s in _tmp_pdf_slices:
                try:
                    if os.path.exists(_s):
                        os.remove(_s)
                except Exception:
                    pass

            fitts_toast.mostrar_toast(self, f"PDF GENERADO:\n{os.path.basename(ruta)}")
            if sys.platform == "win32":
                os.startfile(ruta)
            elif sys.platform == "darwin":
                subprocess.Popen(["open", ruta])
            else:
                subprocess.Popen(["xdg-open", ruta])
        except ImportError:
            fitts_toast.mostrar_toast(
                self, "SE REQUIERE LA LIBRERÍA 'REPORTLAB' PARA GENERAR PDF", exito=False
            )
        except Exception as exc:
            fitts_toast.mostrar_toast(self, f"ERROR GENERANDO PDF: {exc}", exito=False)


