from datetime import datetime
import re
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel,
    QLineEdit, QPushButton, QListWidget, QListWidgetItem,
    QSpinBox, QComboBox, QDateEdit, QFormLayout
)
from PyQt6.QtCore import Qt, QTimer, QDate, QSize
from PyQt6.QtGui import QFont

import fitts_toast
from fitts_icono import icono_flecha_atras

_ESTILO = """
QDialog {
    background: #D9D9D9;
    color: #000000;
    font-family: 'Inter';
}
QLabel { color: #000000; background: transparent; }
QLineEdit, QSpinBox, QComboBox, QDateEdit {
    background: #FFFFFF;
    border: 3px solid #000000;
    border-radius: 8px;
    color: #000000;
    padding: 10px 14px;
    font-size: 14px;
    font-weight: 600;
}
QLineEdit:focus, QSpinBox:focus, QComboBox:focus, QDateEdit:focus { border-color: #004E21; }
QComboBox::drop-down { border: none; }
QPushButton {
    border-radius: 8px; padding: 10px 20px;
    font-size: 13px; font-weight: 700; border: 3px solid #000000;
    background: #000000; color: #FFFFFF;
}
QPushButton:hover { background: #333333; }
QPushButton#sec { background: #FFFFFF; color: #000000; }
QPushButton#sec:hover { background: #E0E0E0; }
QPushButton#btn_back {
    background-color: #000000;
    color: #FFFFFF;
    border: 3px solid #000000;
    border-radius: 8px;
    font-size: 15px;
    font-weight: 700;
}
QPushButton#btn_back:hover { background-color: #333333; }
QPushButton#btn_eliminar {
    background-color: #830000;
    color: #FFFFFF;
    border: 3px solid #830000;
}
QPushButton#btn_eliminar:hover { background-color: #A00000; }
QListWidget {
    background: #FFFFFF; border: 3px solid #000000;
    border-radius: 8px; color: #000000;
}
QListWidget::item { padding: 12px 16px; border-bottom: 2px solid #D9D9D9; }
QListWidget::item:selected { background: #000000; color: #FFFFFF; }
QListWidget::item:hover { background: #F0F0F0; color: #000000; }
"""


def _fila_back(lay, on_click):
    """Fila superior con botón volver (icono ←, superior izquierda)."""
    top = QHBoxLayout()
    top.setContentsMargins(0, 0, 0, 0)
    btn = QPushButton()
    btn.setIcon(icono_flecha_atras())
    btn.setIconSize(QSize(26, 26))
    btn.setObjectName("btn_back")
    btn.setToolTip("Volver")
    btn.setFixedSize(42, 42)
    btn.clicked.connect(on_click)
    top.addWidget(btn, alignment=Qt.AlignmentFlag.AlignLeft)
    top.addStretch()
    lay.addLayout(top)
    return btn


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
        lbl_t.setStyleSheet("font-size:18px;font-weight:700;")
        lay.addWidget(lbl_t)

        lbl_s = QLabel("Ingresa tus datos para continuar.")
        lbl_s.setStyleSheet("font-size:12px; font-family: 'Inter';")
        lbl_s.setWordWrap(True)
        lay.addWidget(lbl_s)

        form_lay = QFormLayout()
        form_lay.setSpacing(10)
        form_lay.setLabelAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

        # Configurar campos
        self.inp_nombre = QLineEdit()
        self.inp_apellido = QLineEdit()
        self.inp_edad = QSpinBox()
        self.inp_edad.setRange(0, 120)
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
        btn_cancelar = QPushButton("Cancelar")
        btn_cancelar.setObjectName("sec")
        btn_cancelar.clicked.connect(self.reject)
        btn_entrar = QPushButton("Entrar →")
        btn_entrar.clicked.connect(self._aceptar)
        fila.addWidget(btn_cancelar)
        fila.addStretch()
        fila.addWidget(btn_entrar)
        lay.addLayout(fila)

    def _aceptar(self):
        nombre = self.inp_nombre.text().strip()
        if not nombre:
            fitts_toast.mostrar_toast(
                self.parent() or self, "DEBE INGRESAR EL NOMBRE DEL USUARIO PARA CONTINUAR", exito=False)
            self.inp_nombre.setStyleSheet(self.inp_nombre.styleSheet() + "border-color:#DA3633;")
            return
        
        self.datos_usuario = {
            "nombre": nombre,
            "apellido": self.inp_apellido.text().strip(),
            "edad": self.inp_edad.value(),
            "escolaridad": self.cmb_escolaridad.currentText(),
            "correo": self.inp_correo.text().strip(),
            "sitio_web": self.inp_sitioweb.text().strip(),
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
        lbl.setStyleSheet("font-size:14px;font-weight:700;")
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
        btn_cancelar = QPushButton("Cancelar")
        btn_cancelar.setObjectName("sec")
        btn_cancelar.clicked.connect(self.reject)
        btn_sel = QPushButton("Cargar Conjunto →")
        btn_sel.clicked.connect(self._aceptar)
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


class DialogoInfoTiempo(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Información")
        self.setFixedSize(500, 300)
        self.setStyleSheet(_ESTILO)
        self.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.MSWindowsFixedSizeDialogHint)
        self._build()

    def _build(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(28, 16, 28, 28)
        lay.setSpacing(12)
        _fila_back(lay, self.reject)

        lbl_nom = QLabel("INFORMACIÓN DE TIEMPO")
        lbl_nom.setStyleSheet("font-size:16px; font-weight:700;")
        lay.addWidget(lbl_nom)

        lbl_msg = QLabel(
            "Cuando inicies una tarea, habrá un contador de 3 segundos antes de iniciar, si te demoras más de 1 minuto realizando la tarea la aplicación detendrá la prueba automáticamente, si esto pasa puedes repetir la tarea o ir a la siguiente"
        )
        lbl_msg.setWordWrap(True)
        lbl_msg.setStyleSheet(
            "font-size:13px; color:#000000; padding:12px; background:#FFFFFF; border:3px solid #000000; border-radius:8px;"
        )
        lay.addWidget(lbl_msg)

        lay.addStretch()
        fila = QHBoxLayout()
        fila.addStretch()
        btn_atras = QPushButton("◀ Atrás")
        btn_aceptar = QPushButton("Aceptar →")
        btn_atras.clicked.connect(self.reject)
        btn_aceptar.clicked.connect(self.accept)
        fila.addWidget(btn_atras)
        fila.addWidget(btn_aceptar)
        lay.addLayout(fila)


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

        lbl_nom = QLabel("TIEMPO MÁXIMO")
        lbl_nom.setStyleSheet("font-size:16px; font-weight:700;")
        lay.addWidget(lbl_nom)

        lbl_msg = QLabel("Se ha terminado el tiempo máximo para completar la tarea")
        lbl_msg.setWordWrap(True)
        lbl_msg.setStyleSheet(
            "font-size:13px; color:#000000; padding:12px; background:#FFFFFF; border:3px solid #000000; border-radius:8px;"
        )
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

        lbl_main = QLabel("¡HAZ FINALIZADO CON ÉXITO TODAS LAS TAREAS!")
        lbl_main.setStyleSheet("font-size:18px; font-weight:800;")
        lbl_main.setWordWrap(True)
        lay.addWidget(lbl_main)

        lbl_sub = QLabel("POR FAVOR INDICALE A LA PERSONA ENCARGADA QUE HAZ FINALIZADO.")
        lbl_sub.setStyleSheet("font-size:12px; color:#000000;")
        lbl_sub.setWordWrap(True)
        lay.addWidget(lbl_sub)

        lay.addStretch()
        fila = QHBoxLayout()
        fila.addStretch()
        btn_sig = QPushButton("SIGUIENTE →")
        btn_sig.clicked.connect(self.accept)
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
            "font-size:120px;font-weight:800;color:#1F6FEB;background:#D9D9D9;"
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

    _ESTILO_MODAL = """
    QDialog {
        background-color: #D9D9D9;
        font-family: 'Inter';
    }
    QLabel#titulo {
        color: #000000;
        font-size: 14px;
        font-weight: 800;
        background: transparent;
    }
    QLabel#sub {
        color: #000000;
        font-size: 11px;
        font-weight: 500;
    }
    QLineEdit {
        background-color: #FFFFFF;
        color: #000000;
        border: 2.5px solid #000000;
        border-radius: 8px;
        padding: 8px 12px;
        font-size: 13px;
        font-weight: 600;
    }
    QPushButton#btn_siguiente {
        background-color: #000000;
        color: #FFFFFF;
        border: 3px solid #000000;
        border-radius: 8px;
        padding: 8px 22px;
        font-size: 13px;
        font-weight: 700;
        letter-spacing: 1px;
    }
    QPushButton#btn_siguiente:hover { background-color: #333333; }
    QPushButton#btn_cancelar {
        background-color: #FFFFFF;
        color: #000000;
        border: 2.5px solid #000000;
        border-radius: 8px;
        padding: 8px 22px;
        font-size: 13px;
        font-weight: 700;
    }
    QPushButton#btn_cancelar:hover {
        background-color: #000000;
        color: #FFFFFF;
    }
    QPushButton#btn_back {
        background-color: #000000;
        color: #FFFFFF;
        border: 3px solid #000000;
        border-radius: 8px;
        font-size: 15px;
        font-weight: 700;
    }
    QPushButton#btn_back:hover { background-color: #333333; }
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Tester — Registrar prueba")
        self.setFixedSize(440, 245)
        self.setStyleSheet(self._ESTILO_MODAL)
        self.setWindowFlags(
            Qt.WindowType.Dialog | Qt.WindowType.MSWindowsFixedSizeDialogHint
        )
        self.nombre = ""
        self._build()

    def _build(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(28, 16, 28, 24)
        lay.setSpacing(12)
        _fila_back(lay, self.reject)

        lbl = QLabel("REGISTRAR PRUEBA")
        lbl.setObjectName("titulo")
        lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(lbl)

        sub = QLabel("Ingresa el nombre de la prueba: este nombre identificará\nlas métricas guardadas en MongoDB.")
        sub.setObjectName("sub")
        sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(sub)

        self.inp = QLineEdit()
        self.inp.setPlaceholderText("Ej: Prueba página principal v1")
        self.inp.returnPressed.connect(self._siguiente)
        lay.addWidget(self.inp)

        fila = QHBoxLayout()
        btn_cancelar = QPushButton("Cancelar")
        btn_cancelar.setObjectName("btn_cancelar")
        btn_cancelar.clicked.connect(self.reject)
        btn_sig = QPushButton("Siguiente →")
        btn_sig.setObjectName("btn_siguiente")
        btn_sig.clicked.connect(self._siguiente)
        fila.addWidget(btn_cancelar)
        fila.addStretch()
        fila.addWidget(btn_sig)
        lay.addLayout(fila)

        self.inp.setFocus()

    def _siguiente(self):
        nombre = self.inp.text().strip()
        if not nombre:
            fitts_toast.mostrar_toast(
                self.parent() or self, "DEBE INGRESAR UN NOMBRE PRUEBA PARA PODER CONTINUAR", exito=False)
            return
        self.nombre = nombre
        self.accept()


# ─────────────────────────────────────────────────────────────────────────────
#  DIÁLOGO CARGAR DATOS — INICIO DEL FLUJO USUARIO
# ─────────────────────────────────────────────────────────────────────────────
class DialogoCargarDatos(QDialog):
    """Primera pantalla del flujo usuario: CARGAR DATOS desde JSON o MongoDB.
    ← → reject (volver al inicio). SIGUIENTE → accept (exige datos cargados)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Cargar Datos")
        self.setFixedSize(560, 340)
        self.setStyleSheet(_ESTILO)
        self.setWindowFlags(
            Qt.WindowType.Dialog | Qt.WindowType.MSWindowsFixedSizeDialogHint
        )
        self._build()

    def _build(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(28, 16, 28, 24)
        lay.setSpacing(14)
        _fila_back(lay, self.reject)

        lbl = QLabel("CARGAR DATOS")
        lbl.setStyleSheet("font-size:16px;font-weight:800;letter-spacing:1px;")
        lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(lbl)

        cent = QVBoxLayout()
        cent.setSpacing(14)
        cent.setAlignment(Qt.AlignmentFlag.AlignCenter)

        btn_json = QPushButton("CARGAR CONJUNTO DESDE JSON")
        btn_json.setFixedWidth(340)
        btn_json.clicked.connect(self._cargar_json)
        cent.addWidget(btn_json)

        btn_mongo = QPushButton("SELECCIONAR CONJUNTO DESDE MONGO DB")
        btn_mongo.setFixedWidth(340)
        btn_mongo.clicked.connect(self._cargar_mongo)
        cent.addWidget(btn_mongo)

        lay.addLayout(cent, 1)

        fila = QHBoxLayout()
        fila.addStretch()
        self.btn_siguiente = QPushButton("SIGUIENTE →")
        self.btn_siguiente.clicked.connect(self._siguiente)
        fila.addWidget(self.btn_siguiente)
        lay.addLayout(fila)

    def _cargar_json(self):
        parent = self.parent()
        if not hasattr(parent, "_cargar_json"):
            return
        destino = parent or self
        resultado = parent._cargar_json()
        if resultado is True:
            fitts_toast.mostrar_toast(
                destino, "DATOS CARGADOS CON ÉXITO DESDE JSON")
        elif resultado is None and not parent.tareas:
            fitts_toast.mostrar_toast(
                destino, "NO SE CARGARON DATOS", exito=False)

    def _cargar_mongo(self):
        parent = self.parent()
        if not hasattr(parent, "_cargar_mongodb"):
            return
        destino = parent or self
        resultado = parent._cargar_mongodb()
        if resultado is True:
            fitts_toast.mostrar_toast(
                destino, "DATOS CARGADOS CON ÉXITO DESDE MONGODB")
        elif resultado is None and not parent.tareas:
            fitts_toast.mostrar_toast(
                destino, "NO SE CARGARON DATOS", exito=False)

    def _siguiente(self):
        parent = self.parent()
        destino = parent or self
        if not parent or not parent.tareas:
            fitts_toast.mostrar_toast(
                destino,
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
      'importar'  → el usuario quiere cargar un JSON existente
      'registrar' → el usuario quiere empezar desde cero
      None        → cerró sin elegir (volver al inicio)
    """

    # Estilo propio del diálogo (sigue paleta del proyecto)
    _ESTILO_MODAL = """
    QDialog {
        background-color: #D9D9D9;
        font-family: 'Inter';
    }
    QLabel#titulo {
        color: #000000;
        font-size: 14px;
        font-weight: 800;
        background: transparent;
    }
    QPushButton {
        background-color: #000000;
        color: #FFFFFF;
        border: 3px solid #000000;
        border-radius: 8px;
        font-size: 13px;
        font-weight: 700;
    }
    QPushButton:hover { background-color: #333333; }
    QPushButton#btn_importar, QPushButton#btn_registrar {
        background-color: #FFFFFF;
        color: #000000;
        border: 2.5px solid #000000;
        border-radius: 8px;
        padding: 10px 24px;
        font-size: 13px;
        font-weight: 700;
        letter-spacing: 1px;
    }
    QPushButton#btn_importar:hover, QPushButton#btn_registrar:hover {
        background-color: #000000;
        color: #FFFFFF;
    }
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Tester — Inicio")
        self.setFixedSize(460, 200)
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
        lbl = QLabel("¿DESEAS REGISTRAR O\nIMPORTAR UN CONJUNTO YA EXISTENTE?")
        lbl.setObjectName("titulo")
        lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl.setWordWrap(True)
        lay.addWidget(lbl)

        # Fila de botones de acción
        fila_btn = QHBoxLayout()
        fila_btn.setSpacing(20)
        fila_btn.setAlignment(Qt.AlignmentFlag.AlignCenter)

        btn_importar = QPushButton("IMPORTAR")
        btn_importar.setObjectName("btn_importar")
        btn_importar.setFixedWidth(140)
        btn_importar.clicked.connect(self._elegir_importar)

        btn_registrar = QPushButton("REGISTRAR")
        btn_registrar.setObjectName("btn_registrar")
        btn_registrar.setFixedWidth(140)
        btn_registrar.clicked.connect(self._elegir_registrar)

        fila_btn.addWidget(btn_importar)
        fila_btn.addWidget(btn_registrar)
        lay.addLayout(fila_btn)

    def _elegir_importar(self):
        self.eleccion = "importar"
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

        lbl = QLabel(f"¿ESTÁS SEGURO DE ELIMINAR LA TAREA - {nombre_tarea}?")
        lbl.setStyleSheet("font-size:14px;font-weight:800;letter-spacing:0.5px;")
        lbl.setWordWrap(True)
        lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(lbl)

        lay.addStretch()

        fila = QHBoxLayout()
        fila.setAlignment(Qt.AlignmentFlag.AlignRight)
        btn_volver = QPushButton("VOLVER")
        btn_volver.clicked.connect(self.reject)
        btn_eliminar = QPushButton("ELIMINAR")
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

        lbl = QLabel("¿GUARDAR TAMBIEN CONJUNTO EN MongoDB?")
        lbl.setStyleSheet("font-size:14px;font-weight:800;letter-spacing:0.5px;")
        lbl.setWordWrap(True)
        lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(lbl)

        lay.addStretch()

        fila = QHBoxLayout()
        fila.setAlignment(Qt.AlignmentFlag.AlignRight)
        btn_volver = QPushButton("VOLVER")
        btn_volver.clicked.connect(self.reject)
        btn_si = QPushButton("SI")
        btn_si.clicked.connect(self.accept)
        fila.addWidget(btn_volver)
        fila.addSpacing(10)
        fila.addWidget(btn_si)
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

        lbl = QLabel("REGISTRO DE CONJUNTO EXITOSO")
        lbl.setStyleSheet("font-size:15px;font-weight:800;color:#004F21;letter-spacing:0.5px;")
        lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(lbl)

        sub = QLabel("¿DESEAS VOLVER AL INICIO?")
        sub.setStyleSheet("font-size:12px;font-weight:600;")
        sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(sub)

        lay.addStretch()

        fila = QHBoxLayout()
        fila.setAlignment(Qt.AlignmentFlag.AlignCenter)
        btn_volver = QPushButton("VOLVER AL INICIO")
        btn_volver.clicked.connect(self.accept)
        fila.addWidget(btn_volver)
        lay.addLayout(fila)


class DialogoDatosAdicionales(QDialog):
    """Formulario de datos de prueba: SITIO WEB, NAVEGADOR, FECHA.
    - ATRÁS vuelve al Formulario de Registro
    - SIGUIENTE acepta y devuelve datos"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Formulario de Registro - Datos Prueba")
        self.setFixedSize(500, 380)
        self.setStyleSheet(_ESTILO)
        self.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.MSWindowsFixedSizeDialogHint)
        self.datos = {}
        self._build()

    def closeEvent(self, e):
        self.done(QDialog.DialogCode.Rejected)
        e.accept()

    def _build(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(28, 16, 28, 24)
        lay.setSpacing(12)
        _fila_back(lay, self.reject)

        titulo = QLabel("DATOS PRUEBA")
        titulo.setStyleSheet("font-size:18px;font-weight:800;")
        titulo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(titulo)

        sub = QLabel("INFORMACIÓN DE LA PRUEBA")
        sub.setStyleSheet("font-size:12px;font-weight:600;")
        sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(sub)

        form = QFormLayout()
        form.setSpacing(10)

        self.inp_sitio = QLineEdit()
        self.inp_sitio.setPlaceholderText("https://ejemplo.com")

        self.cmb_navegador = QComboBox()
        self.cmb_navegador.addItems(["Chrome","Firefox","Edge","Safari","Opera","Brave"])

        self.date_eval = QDateEdit()
        self.date_eval.setCalendarPopup(True)
        self.date_eval.setDate(QDate.currentDate())

        form.addRow("SITIO WEB A MEDIR", self.inp_sitio)
        form.addRow("NAVEGADOR USADO", self.cmb_navegador)
        form.addRow("FECHA DE EVALUACIÓN", self.date_eval)

        lay.addLayout(form)
        lay.addStretch()

        fila = QHBoxLayout()
        fila.setAlignment(Qt.AlignmentFlag.AlignCenter)
        btn_atras = QPushButton("ATRÁS")
        btn_atras.setFixedWidth(140)
        btn_atras.clicked.connect(self.reject)

        btn_sig = QPushButton("SIGUIENTE")
        btn_sig.setFixedWidth(140)
        btn_sig.clicked.connect(self._validar)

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
        patron = r'^https://.+\.com$'
        if not re.match(patron, sitio):
            fitts_toast.mostrar_toast(ventana_modulo, "FORMATO DE SITIO WEB INVALIDO, DEBE INICIAR CON https:// Y TERMINAR CON .com", exito=False)
            return
        navegador = self.cmb_navegador.currentText()
        self.datos = {
            "sitio_web": sitio,
            "navegador_usado": navegador,
            "fecha_evaluacion": self.date_eval.date().toString("yyyy-MM-dd"),
        }
        self.accept()


# ─────────────────────────────────────────────────────────────────────────────
#  DIÁLOGO FORMULARIO DE REGISTRO — "FORMULARIO DE REGISTRO"
# ─────────────────────────────────────────────────────────────────────────────
class DialogoFormularioRegistro(QDialog):
    """Formulario de registro con NOMBRES, APELLIDOS, EDAD.
    - ATRÁS vuelve al DialogoRegistroUsuario
    - SIGUIENTE acepta y devuelve datos"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Formulario de Registro")
        self.setFixedSize(460, 360)
        self.setStyleSheet(_ESTILO)
        self.setWindowFlags(
            Qt.WindowType.Dialog | Qt.WindowType.MSWindowsFixedSizeDialogHint
        )
        self.datos = {}
        self._build()

    def closeEvent(self, e):
        self.done(QDialog.DialogCode.Rejected)
        e.accept()

    def _build(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(28, 16, 28, 24)
        lay.setSpacing(12)
        _fila_back(lay, self.reject)

        titulo = QLabel("FORMULARIO DE REGISTRO")
        titulo.setStyleSheet("font-size:18px;font-weight:800;")
        titulo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(titulo)

        sub = QLabel("DATOS PERSONALES")
        sub.setStyleSheet("font-size:12px;font-weight:600;")
        sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(sub)

        form = QFormLayout()
        form.setSpacing(10)

        self.inp_nombres = QLineEdit()
        self.inp_apellidos = QLineEdit()
        self.inp_edad = QSpinBox()
        self.inp_edad.setRange(0, 120)
        self.inp_edad.setValue(20)

        form.addRow("NOMBRES", self.inp_nombres)
        form.addRow("APELLIDOS", self.inp_apellidos)
        form.addRow("EDAD", self.inp_edad)

        lay.addLayout(form)
        lay.addStretch()

        fila = QHBoxLayout()
        fila.setAlignment(Qt.AlignmentFlag.AlignCenter)
        btn_atras = QPushButton("ATRÁS")
        btn_atras.setFixedWidth(140)
        btn_atras.clicked.connect(self.reject)

        btn_sig = QPushButton("SIGUIENTE")
        btn_sig.setFixedWidth(140)
        btn_sig.clicked.connect(self._validar)

        fila.addWidget(btn_atras)
        fila.addSpacing(20)
        fila.addWidget(btn_sig)
        lay.addLayout(fila)

    def _validar(self):
        ventana_modulo = self.parent() or self
        if not self.inp_nombres.text().strip():
            fitts_toast.mostrar_toast(ventana_modulo, "COMPLETA EL CAMPO NOMBRES", exito=False)
            return
        if not self.inp_apellidos.text().strip():
            fitts_toast.mostrar_toast(ventana_modulo, "COMPLETA EL CAMPO APELLIDOS", exito=False)
            return

        self.datos = {
            "nombres": self.inp_nombres.text().strip(),
            "apellidos": self.inp_apellidos.text().strip(),
            "edad": self.inp_edad.value(),
        }

        dlg = DialogoDatosAdicionales(self.parent() or self)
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

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Registrar Usuario")
        self.setFixedSize(420, 240)
        self.setStyleSheet(_ESTILO)
        self.setWindowFlags(
            Qt.WindowType.Dialog | Qt.WindowType.MSWindowsFixedSizeDialogHint
        )
        self.datos_usuario = None
        self._build()

    def _build(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(28, 16, 28, 24)
        lay.setSpacing(12)
        _fila_back(lay, self.reject)

        lbl = QLabel("REGISTRE UN USUARIO")
        lbl.setStyleSheet("font-size:16px;font-weight:800;letter-spacing:1px;")
        lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(lbl)

        lay.addStretch()

        fila = QHBoxLayout()
        fila.setAlignment(Qt.AlignmentFlag.AlignCenter)
        btn = QPushButton("REGISTRAR USUARIO")
        btn.setFixedWidth(200)
        btn.clicked.connect(self._abrir_formulario)
        fila.addWidget(btn)
        lay.addLayout(fila)

    def _abrir_formulario(self):
        # pasar la ventana del módulo como padre del formulario para que los toast aparezcan ahí
        dlg = DialogoFormularioRegistro(self.parent())
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self.datos_usuario = dlg.datos
            self.accept()
