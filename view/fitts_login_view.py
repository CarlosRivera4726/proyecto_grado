from datetime import datetime
from PyQt6.QtWidgets import (
    QWidget, QDialog, QVBoxLayout, QHBoxLayout, QLabel,
    QLineEdit, QPushButton, QListWidget, QListWidgetItem,
    QSpinBox, QComboBox, QDateEdit, QFormLayout, QFrame,
    QGraphicsDropShadowEffect
)
from PyQt6.QtCore import Qt, QTimer, QDate, pyqtSignal
from PyQt6.QtGui import QFont, QCursor, QColor

import view.fitts_toast as fitts_toast
from view.fitts_icono import icono_fitts

ESTILO_BIENVENIDA = """
/* Ventana raíz */
QWidget#root {
    background-color: #1C1C1C;
}

/* Panel central gris */
QFrame#panel_central {
    background-color: #D9D9D9;
    border: 2px solid #555555;
    border-radius: 4px;
}

/* Caja del logo (cuadrado blanco con borde negro) */
QFrame#logo_box {
    background-color: #FFFFFF;
    border: 3px solid #000000;
    border-radius: 4px;
}

/* Tarjetas TESTER / USUARIO */
QFrame#card {
    background-color: #FFFFFF;
    border: 2.5px solid #000000;
    border-radius: 6px;
}
QFrame#card:hover {
    background-color: #F0F0F0;
}

/* Etiqueta dentro de la tarjeta */
QLabel#card_label {
    color: #000000;
    font-family: 'Inter';
    font-size: 14px;
    font-weight: 700;
    letter-spacing: 2px;
    background: transparent;
}

/* Texto "FITTS" dentro de la píldora */
QLabel#fitts_label {
    color: #FFFFFF;
    font-family: 'Inter';
    font-size: 22px;
    font-weight: 900;
    letter-spacing: 3px;
    background: transparent;
}
"""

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
    """Fila superior con botón ← (superior izquierda, separado de bordes)."""
    top = QHBoxLayout()
    top.setContentsMargins(0, 0, 0, 0)
    btn = QPushButton("←")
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
                self, "DEBE INGRESAR EL NOMBRE DEL USUARIO PARA CONTINUAR", exito=False)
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
                self, "SELECCIONA UN CONJUNTO PARA CONTINUAR", exito=False)
            return
        self.conjunto_id_seleccionado = item.data(Qt.ItemDataRole.UserRole)
        self.accept()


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

    def _build(self, nombre, descripcion):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(32, 16, 32, 28)
        lay.setSpacing(12)
        _fila_back(lay, self.reject)

        lbl_nombre = QLabel(nombre)
        lbl_nombre.setStyleSheet("font-size:16px;font-weight:700;")
        lay.addWidget(lbl_nombre)

        lbl_sub = QLabel("DESCRIPCIÓN DE LA TAREA")
        lbl_sub.setStyleSheet("font-size:10px;font-weight:700;letter-spacing:1px;font-family:'Inter';")
        lay.addWidget(lbl_sub)

        lbl_desc = QLabel(descripcion or "Sin descripción.")
        lbl_desc.setWordWrap(True)
        lbl_desc.setStyleSheet(
            "font-size:13px;color:#000000;"
            "padding:10px 14px;background:#FFFFFF;"
            "border-radius:8px;border:3px solid #000000;"
        )
        lay.addWidget(lbl_desc)

        lay.addStretch()

        self.lbl_countdown = QLabel("")
        self.lbl_countdown.setStyleSheet(
            "font-size:52px;font-weight:700;color:#1F6FEB;"
        )
        self.lbl_countdown.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_countdown.hide()
        lay.addWidget(self.lbl_countdown)

        fila = QHBoxLayout()
        self.btn_continuar = QPushButton("Entendido — Continuar →")
        self.btn_continuar.clicked.connect(self._iniciar_cuenta)
        fila.addStretch()
        fila.addWidget(self.btn_continuar)
        lay.addLayout(fila)

    def _iniciar_cuenta(self):
        self._restantes = self._segundos_total
        self.btn_continuar.hide()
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
                self, "DEBE INGRESAR UN NOMBRE PRUEBA PARA PODER CONTINUAR", exito=False)
            return
        self.nombre = nombre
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
    QPushButton#btn_back {
        background-color: #000000;
        color: #FFFFFF;
        border: 3px solid #000000;
        border-radius: 8px;
        padding: 6px 14px;
        font-size: 13px;
        font-weight: 700;
        max-width: 42px;
        min-width: 42px;
    }
    QPushButton#btn_back:hover { background-color: #333333; }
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
        top = QHBoxLayout()
        btn_back = QPushButton("←")
        btn_back.setObjectName("btn_back")
        btn_back.setToolTip("Volver al inicio")
        btn_back.clicked.connect(self.reject)
        top.addWidget(btn_back)
        top.addStretch()
        lay.addLayout(top)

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


# ─────────────────────────────────────────────────────────────────────────────
#  VISTA PRINCIPAL: FittsLoginView / Pantalla de Bienvenida
# ─────────────────────────────────────────────────────────────────────────────
class FittsLoginView(QWidget):
    """
    Vista pura para la pantalla de inicio y selección de rol (Tester / Usuario).
    Solo construye maquetación visual y emite señales de interacción.
    """
    tester_solicitado = pyqtSignal()
    usuario_solicitado = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("root")
        self.setStyleSheet(ESTILO_BIENVENIDA)
        self._build_ui()

    def _build_ui(self):
        root_lay = QVBoxLayout(self)
        root_lay.setContentsMargins(0, 0, 0, 0)

        # Panel central gris
        panel = QFrame()
        panel.setObjectName("panel_central")

        panel_lay = QVBoxLayout(panel)
        panel_lay.setContentsMargins(0, 48, 0, 48)
        panel_lay.setSpacing(36)
        panel_lay.setAlignment(Qt.AlignmentFlag.AlignCenter)

        # Logo FITTS
        logo_box = QFrame()
        logo_box.setObjectName("logo_box")
        logo_box.setFixedSize(120, 100)

        logo_lay = QVBoxLayout(logo_box)
        logo_lay.setContentsMargins(0, 0, 0, 0)
        logo_lay.setAlignment(Qt.AlignmentFlag.AlignCenter)

        pill = QFrame(logo_box)
        pill.setFixedSize(88, 42)
        pill.setStyleSheet(
            "background-color: #000000; border-radius: 14px; border: none;"
        )

        pill_lay = QVBoxLayout(pill)
        pill_lay.setContentsMargins(0, 0, 0, 0)
        pill_lay.setAlignment(Qt.AlignmentFlag.AlignCenter)

        lbl_fitts = QLabel("FITTS")
        lbl_fitts.setObjectName("fitts_label")
        lbl_fitts.setAlignment(Qt.AlignmentFlag.AlignCenter)
        pill_lay.addWidget(lbl_fitts)

        logo_lay.addWidget(pill)
        panel_lay.addWidget(logo_box, alignment=Qt.AlignmentFlag.AlignHCenter)

        # Fila de tarjetas de rol
        fila = QHBoxLayout()
        fila.setSpacing(30)
        fila.setAlignment(Qt.AlignmentFlag.AlignHCenter)

        self.card_tester = RoleCard("TESTER")
        self.card_tester.clicked.connect(self.tester_solicitado.emit)
        fila.addWidget(self.card_tester)

        self.card_usuario = RoleCard("USUARIO")
        self.card_usuario.clicked.connect(self.usuario_solicitado.emit)
        fila.addWidget(self.card_usuario)

        panel_lay.addLayout(fila)
        root_lay.addWidget(panel)


BienvenidaWindow = FittsLoginView

