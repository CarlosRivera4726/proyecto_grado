import os
import sys
import csv
import subprocess
from datetime import datetime
from PyQt6.QtWidgets import (
    QWidget, QDialog, QVBoxLayout, QHBoxLayout, QLabel,
    QLineEdit, QPushButton, QListWidget, QListWidgetItem,
    QSpinBox, QComboBox, QDateEdit, QFormLayout, QFrame,
    QGraphicsDropShadowEffect, QTableWidget, QTableWidgetItem,
    QHeaderView, QSplitter, QFileDialog, QScrollArea
)
from PyQt6.QtCore import Qt, QTimer, QDate, pyqtSignal
from PyQt6.QtGui import QFont, QCursor, QColor

import view.fitts_toast as fitts_toast
from view.fitts_icono import icono_fitts

ESTILO_BIENVENIDA = """
/* Ventana raíz */
QWidget#root {
    background-color: #0A0E17;
}

/* Panel central moderno */
QFrame#panel_central {
    background-color: #111827;
    border: 1px solid #1F2937;
    border-radius: 16px;
}

/* Caja del logo */
QFrame#logo_box {
    background-color: #1E293B;
    border: 1.5px solid #334155;
    border-radius: 12px;
}

/* Tarjetas TESTER / USUARIO */
QFrame#card {
    background-color: #1E293B;
    border: 1.5px solid #334155;
    border-radius: 12px;
}
QFrame#card:hover {
    background-color: #253349;
    border-color: #3B82F6;
}

/* Etiqueta dentro de la tarjeta */
QLabel#card_label {
    color: #F8FAFC;
    font-family: 'Inter';
    font-size: 15px;
    font-weight: 700;
    letter-spacing: 1.5px;
    background: transparent;
}
QLabel#card_sublabel {
    color: #94A3B8;
    font-family: 'Inter';
    font-size: 11px;
    font-weight: 500;
    background: transparent;
}

/* Texto "FITTS" */
QLabel#fitts_label {
    color: #FFFFFF;
    font-family: 'Inter';
    font-size: 22px;
    font-weight: 900;
    letter-spacing: 3px;
    background: transparent;
}
QLabel#hero_sub {
    color: #94A3B8;
    font-family: 'Inter';
    font-size: 13px;
    font-weight: 500;
    background: transparent;
}
"""

_ESTILO = """
QDialog {
    background-color: #111827;
    color: #F8FAFC;
    font-family: 'Inter';
    border: 1px solid #1F2937;
    border-radius: 12px;
}
QLabel {
    color: #F8FAFC;
    background: transparent;
    font-size: 13px;
}
QLineEdit, QSpinBox, QComboBox, QDateEdit {
    background-color: #1E293B;
    border: 1.5px solid #334155;
    border-radius: 8px;
    color: #F8FAFC;
    padding: 9px 12px;
    font-size: 13px;
    font-weight: 500;
}
QLineEdit:focus, QSpinBox:focus, QComboBox:focus, QDateEdit:focus {
    border-color: #3B82F6;
    background-color: #0F172A;
}
QComboBox::drop-down {
    border: none;
    padding-right: 8px;
}
QComboBox QAbstractItemView {
    background-color: #1E293B;
    color: #F8FAFC;
    selection-background-color: #2563EB;
    border: 1px solid #334155;
    border-radius: 6px;
    padding: 4px;
}
QPushButton {
    border-radius: 8px;
    padding: 9px 18px;
    font-size: 13px;
    font-weight: 600;
    border: none;
    background-color: #2563EB;
    color: #FFFFFF;
}
QPushButton:hover {
    background-color: #3B82F6;
}
QPushButton:pressed {
    background-color: #1D4ED8;
}
QPushButton#sec {
    background-color: #1E293B;
    color: #E2E8F0;
    border: 1px solid #475569;
}
QPushButton#sec:hover {
    background-color: #334155;
    color: #FFFFFF;
}
QPushButton#btn_back {
    background-color: #1E293B;
    color: #94A3B8;
    border: 1px solid #334155;
    border-radius: 8px;
    font-size: 14px;
    font-weight: 700;
    padding: 6px 12px;
}
QPushButton#btn_back:hover {
    background-color: #334155;
    color: #F8FAFC;
    border-color: #3B82F6;
}
QPushButton#btn_eliminar {
    background-color: #DC2626;
    color: #FFFFFF;
    border: none;
}
QPushButton#btn_eliminar:hover {
    background-color: #EF4444;
}
QListWidget {
    background-color: #1E293B;
    border: 1.5px solid #334155;
    border-radius: 8px;
    color: #F8FAFC;
}
QListWidget::item {
    padding: 10px 14px;
    border-bottom: 1px solid #334155;
}
QListWidget::item:selected {
    background-color: #2563EB;
    color: #FFFFFF;
    font-weight: 600;
}
QListWidget::item:hover {
    background-color: #334155;
}
QTableWidget {
    background-color: #1E293B;
    border: 1px solid #334155;
    border-radius: 8px;
    gridline-color: #334155;
    color: #F8FAFC;
}
QTableWidget::item {
    padding: 6px;
    color: #F8FAFC;
}
QTableWidget::item:selected {
    background-color: #2563EB;
    color: #FFFFFF;
}
QHeaderView::section {
    background-color: #0F172A;
    color: #94A3B8;
    padding: 8px 10px;
    border: none;
    border-bottom: 1px solid #334155;
    font-weight: 700;
    font-size: 11px;
}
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

    def __init__(self, texto: str, subtitulo: str = "", icono: str = "", parent=None):
        super().__init__(parent)
        self.setObjectName("card")
        self.setFixedSize(200, 150)
        self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))

        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 18, 16, 18)
        lay.setSpacing(6)
        lay.setAlignment(Qt.AlignmentFlag.AlignCenter)

        if icono:
            ico_lbl = QLabel(icono)
            ico_lbl.setStyleSheet("font-size: 28px; background: transparent;")
            ico_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lay.addWidget(ico_lbl)

        lbl = QLabel(texto)
        lbl.setObjectName("card_label")
        lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(lbl)

        if subtitulo:
            sub = QLabel(subtitulo)
            sub.setObjectName("card_sublabel")
            sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
            sub.setWordWrap(True)
            lay.addWidget(sub)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(event)

    def enterEvent(self, event):
        fx = QGraphicsDropShadowEffect(self)
        fx.setBlurRadius(24)
        fx.setOffset(0, 6)
        fx.setColor(QColor(59, 130, 246, 90))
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
        root_lay.setContentsMargins(40, 40, 40, 40)
        root_lay.setAlignment(Qt.AlignmentFlag.AlignCenter)

        # Panel central moderno
        panel = QFrame()
        panel.setObjectName("panel_central")
        panel.setMaximumWidth(680)

        panel_lay = QVBoxLayout(panel)
        panel_lay.setContentsMargins(40, 44, 40, 44)
        panel_lay.setSpacing(24)
        panel_lay.setAlignment(Qt.AlignmentFlag.AlignCenter)

        # Logo FITTS
        logo_box = QFrame()
        logo_box.setObjectName("logo_box")
        logo_box.setFixedSize(110, 90)

        logo_lay = QVBoxLayout(logo_box)
        logo_lay.setContentsMargins(0, 0, 0, 0)
        logo_lay.setAlignment(Qt.AlignmentFlag.AlignCenter)

        pill = QFrame(logo_box)
        pill.setFixedSize(86, 40)
        pill.setStyleSheet(
            "background-color: #2563EB; border-radius: 12px; border: none;"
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

        # Título y subtítulo
        tit_box = QVBoxLayout()
        tit_box.setSpacing(4)
        tit_box.setAlignment(Qt.AlignmentFlag.AlignCenter)

        lbl_tit = QLabel("FITTS LAB")
        lbl_tit.setStyleSheet(
            "font-size: 22px; font-weight: 800; color: #F8FAFC; letter-spacing: 2px;"
        )
        lbl_tit.setAlignment(Qt.AlignmentFlag.AlignCenter)
        tit_box.addWidget(lbl_tit)

        lbl_sub = QLabel("Plataforma de Investigación y Evaluación de la Ley de Fitts")
        lbl_sub.setObjectName("hero_sub")
        lbl_sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        tit_box.addWidget(lbl_sub)

        panel_lay.addLayout(tit_box)
        panel_lay.addSpacing(10)

        # Fila de tarjetas de rol
        fila = QHBoxLayout()
        fila.setSpacing(24)
        fila.setAlignment(Qt.AlignmentFlag.AlignHCenter)

        self.card_tester = RoleCard(
            "TESTER",
            "Diseño y calibración de tareas",
            "⚙️"
        )
        self.card_tester.clicked.connect(self.tester_solicitado.emit)
        fila.addWidget(self.card_tester)

        self.card_usuario = RoleCard(
            "USUARIO",
            "Evaluación y métricas en tiempo real",
            "🎯"
        )
        self.card_usuario.clicked.connect(self.usuario_solicitado.emit)
        fila.addWidget(self.card_usuario)

        panel_lay.addLayout(fila)
        root_lay.addWidget(panel, alignment=Qt.AlignmentFlag.AlignCenter)


BienvenidaWindow = FittsLoginView


# ─────────────────────────────────────────────────────────────────────────────
#  DIÁLOGO HISTORIAL DE PRUEBAS DE USUARIOS (TESTER)
# ─────────────────────────────────────────────────────────────────────────────
class DialogoHistorialPruebasTester(QDialog):
    """
    Diálogo para que el Tester explore, filtre y visualice el historial de pruebas
    realizadas por los usuarios en MongoDB, con opción de exportar reporte CSV y PDF.
    """
    def __init__(self, sesiones: list, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Resultados de Pruebas de Usuarios — MongoDB")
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

        # Barra superior con título y buscador
        top_bar = QHBoxLayout()
        btn_back = QPushButton("←")
        btn_back.setObjectName("btn_back")
        btn_back.setFixedSize(36, 36)
        btn_back.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        btn_back.clicked.connect(self.reject)
        top_bar.addWidget(btn_back)
        top_bar.addSpacing(10)

        lbl_titulo = QLabel("📊 HISTORIAL DE PRUEBAS DE USUARIOS")
        lbl_titulo.setStyleSheet("font-size:16px; font-weight:800; color:#F8FAFC; letter-spacing:0.5px;")
        top_bar.addWidget(lbl_titulo)
        top_bar.addStretch()

        self.inp_buscar = QLineEdit()
        self.inp_buscar.setPlaceholderText("🔍 Buscar por usuario, correo o conjunto...")
        self.inp_buscar.setFixedWidth(300)
        self.inp_buscar.textChanged.connect(self._filtrar_sesiones)
        top_bar.addWidget(self.inp_buscar)
        lay.addLayout(top_bar)

        # Splitter Vertical: Arriba lista de sesiones, abajo detalle de tareas
        splitter = QSplitter(Qt.Orientation.Vertical)

        # Panel Superior: Tabla de Sesiones
        w_sup = QWidget()
        lay_sup = QVBoxLayout(w_sup)
        lay_sup.setContentsMargins(0, 0, 0, 0)
        lay_sup.setSpacing(6)

        lbl_ses = QLabel("SESIONES EVALUADAS")
        lbl_ses.setStyleSheet("font-size:12px; font-weight:700; color:#94A3B8;")
        lay_sup.addWidget(lbl_ses)

        self.tabla_sesiones = QTableWidget()
        self.tabla_sesiones.setColumnCount(8)
        self.tabla_sesiones.setHorizontalHeaderLabels([
            "Fecha", "Usuario", "Correo", "Conjunto",
            "Tareas", "Éxitos", "MT Real Prom.", "Δ Promedio"
        ])
        self.tabla_sesiones.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.tabla_sesiones.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.tabla_sesiones.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.tabla_sesiones.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.tabla_sesiones.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.tabla_sesiones.itemSelectionChanged.connect(self._on_sesion_seleccionada)
        lay_sup.addWidget(self.tabla_sesiones)
        splitter.addWidget(w_sup)

        # Panel Inferior: Detalle de la Sesión
        w_inf = QWidget()
        lay_inf = QVBoxLayout(w_inf)
        lay_inf.setContentsMargins(0, 8, 0, 0)
        lay_inf.setSpacing(8)

        # Barra de metadata del usuario
        self.card_info = QFrame()
        self.card_info.setStyleSheet("background-color:#111827; border:1px solid #334155; border-radius:8px; padding:8px 12px;")
        lay_info = QHBoxLayout(self.card_info)
        lay_info.setContentsMargins(8, 4, 8, 4)

        self.lbl_info_usuario = QLabel("Seleccione una sesión para ver el desglose detallado.")
        self.lbl_info_usuario.setStyleSheet("color:#CBD5E1; font-size:12px; font-weight:600;")
        lay_info.addWidget(self.lbl_info_usuario)
        lay_inf.addWidget(self.card_info)

        # Tabla de tareas individuales con Ley de Fitts
        self.tabla_tareas = QTableWidget()
        self.tabla_tareas.setColumnCount(9)
        self.tabla_tareas.setHorizontalHeaderLabels([
            "Tarea", "Resultado", "A (px)", "W (px)",
            "ID (bits)", "MT Teórico (ms)", "MT Real (ms)", "Δ (ms)", "Clics"
        ])
        self.tabla_tareas.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.tabla_tareas.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        lay_inf.addWidget(self.tabla_tareas)

        splitter.addWidget(w_inf)
        splitter.setSizes([260, 260])
        lay.addWidget(splitter, 1)

        # Barra de acciones inferiores
        fila_btn = QHBoxLayout()
        fila_btn.setSpacing(12)

        self.btn_csv = QPushButton("📊  Exportar CSV de Sesión")
        self.btn_csv.setObjectName("sec")
        self.btn_csv.setEnabled(False)
        self.btn_csv.clicked.connect(self._exportar_csv)

        self.btn_pdf = QPushButton("📄  Generar PDF de Sesión")
        self.btn_pdf.setEnabled(False)
        self.btn_pdf.clicked.connect(self._generar_pdf)

        btn_cerrar = QPushButton("Cerrar")
        btn_cerrar.setObjectName("sec")
        btn_cerrar.clicked.connect(self.accept)

        fila_btn.addWidget(self.btn_csv)
        fila_btn.addWidget(self.btn_pdf)
        fila_btn.addStretch()
        fila_btn.addWidget(btn_cerrar)
        lay.addLayout(fila_btn)

    def _cargar_sesiones(self):
        self.tabla_sesiones.setRowCount(0)
        self.tabla_tareas.setRowCount(0)
        self.btn_csv.setEnabled(False)
        self.btn_pdf.setEnabled(False)
        self.lbl_info_usuario.setText("Seleccione una sesión para ver el desglose detallado.")

        for row, s in enumerate(self.sesiones_filtradas):
            self.tabla_sesiones.insertRow(row)
            fecha_str = ""
            fecha_val = s.get("fecha")
            if isinstance(fecha_val, datetime):
                fecha_str = fecha_val.strftime("%d/%m/%Y %H:%M")
            elif fecha_val:
                fecha_str = str(fecha_val)[:16]

            usuario = s.get("usuario", "Anónimo")
            correo = s.get("correo", "—")
            conjunto = s.get("conjunto_nombre", "—")

            resumen = s.get("resumen", {})
            tareas_lista = s.get("resultados", [])
            total_t = resumen.get("total_tareas", len(tareas_lista))
            exitos = resumen.get("exitos", sum(1 for r in tareas_lista if r.get("exito")))
            mt_prom = resumen.get("mt_real_promedio", 0.0)
            delta_prom = resumen.get("delta_promedio", 0.0)

            items = [
                fecha_str,
                usuario,
                correo,
                conjunto,
                str(total_t),
                f"{exitos} / {total_t}",
                f"{mt_prom:.1f} ms",
                f"{delta_prom:+.1f} ms"
            ]

            for col, txt in enumerate(items):
                item = QTableWidgetItem(txt)
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter if col in (0, 4, 5, 6, 7) else Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
                item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                self.tabla_sesiones.setItem(row, col, item)

        if self.sesiones_filtradas:
            self.tabla_sesiones.selectRow(0)

    def _filtrar_sesiones(self, query: str):
        q = query.strip().lower()
        if not q:
            self.sesiones_filtradas = list(self.sesiones)
        else:
            self.sesiones_filtradas = [
                s for s in self.sesiones
                if q in s.get("usuario", "").lower()
                or q in s.get("correo", "").lower()
                or q in s.get("conjunto_nombre", "").lower()
            ]
        self._cargar_sesiones()

    def _on_sesion_seleccionada(self):
        filas = self.tabla_sesiones.selectionModel().selectedRows()
        if not filas:
            self.sesion_seleccionada = None
            self.btn_csv.setEnabled(False)
            self.btn_pdf.setEnabled(False)
            return

        idx = filas[0].row()
        if idx < 0 or idx >= len(self.sesiones_filtradas):
            return

        sesion = self.sesiones_filtradas[idx]
        self.sesion_seleccionada = sesion
        self.btn_csv.setEnabled(True)
        self.btn_pdf.setEnabled(True)

        # Mostrar info de usuario
        u = sesion.get("usuario", "—")
        c = sesion.get("correo") or "—"
        edad = sesion.get("edad") or "—"
        esc = sesion.get("escolaridad") or "—"
        nav = sesion.get("navegador") or "—"
        sit = sesion.get("sitio_web") or "—"
        fech_eval = sesion.get("fecha_evaluacion") or "—"

        info_txt = (
            f"👤 <b>Usuario:</b> {u}   |   "
            f"✉ <b>Correo:</b> {c}   |   "
            f"🎂 <b>Edad:</b> {edad}   |   "
            f"🎓 <b>Escolaridad:</b> {esc}   |   "
            f"🌐 <b>Navegador:</b> {nav}   |   "
            f"🔗 <b>Sitio Web:</b> {sit}   |   "
            f"📅 <b>Fecha Eval:</b> {fech_eval}"
        )
        self.lbl_info_usuario.setText(info_txt)

        # Desglose de tareas
        tareas = sesion.get("resultados", [])
        self.tabla_tareas.setRowCount(0)
        for r_idx, t in enumerate(tareas):
            self.tabla_tareas.insertRow(r_idx)
            exito = t.get("exito", False)
            res_str = "✓ Éxito" if exito else "✗ Fallo"
            a_val = t.get("A", 0)
            w_val = t.get("W", 0)
            id_val = t.get("ID", 0)
            mtt_val = t.get("mt_teorico", 0)
            mtr_val = t.get("mt_real", 0)
            delta_val = t.get("delta", 0)
            clics_val = t.get("clics", 1)

            fila_datos = [
                t.get("nombre", f"Tarea {r_idx+1}"),
                res_str,
                f"{a_val:.0f}" if isinstance(a_val, (int, float)) else str(a_val),
                f"{w_val:.0f}" if isinstance(w_val, (int, float)) else str(w_val),
                f"{id_val:.3f}" if isinstance(id_val, (int, float)) else str(id_val),
                f"{mtt_val:.1f}" if isinstance(mtt_val, (int, float)) else str(mtt_val),
                f"{mtr_val:.0f}" if isinstance(mtr_val, (int, float)) else str(mtr_val),
                f"{delta_val:+.0f}" if isinstance(delta_val, (int, float)) else str(delta_val),
                str(clics_val),
            ]

            for c_idx, val in enumerate(fila_datos):
                item = QTableWidgetItem(val)
                item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                if c_idx == 1:
                    item.setForeground(QColor("#10B981" if exito else "#EF4444"))
                    item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                elif c_idx > 1:
                    item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self.tabla_tareas.setItem(r_idx, c_idx, item)

    def _exportar_csv(self):
        if not self.sesion_seleccionada:
            return
        s = self.sesion_seleccionada
        usuario_slug = (s.get("usuario", "usuario")).replace(" ", "_")
        sug_name = f"Reporte_{usuario_slug}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"

        ruta, _ = QFileDialog.getSaveFileName(self, "Exportar Reporte CSV", sug_name, "CSV (*.csv)")
        if not ruta:
            return

        try:
            with open(ruta, "w", encoding="utf-8-sig", newline="") as f:
                w = csv.writer(f)
                # Datos de cabecera
                w.writerow(["FITTS LAB - REPORTE DE EVALUACIÓN DE USUARIO"])
                w.writerow(["Usuario", s.get("usuario", "")])
                w.writerow(["Correo", s.get("correo", "")])
                w.writerow(["Edad", s.get("edad", "")])
                w.writerow(["Escolaridad", s.get("escolaridad", "")])
                w.writerow(["Navegador", s.get("navegador", "")])
                w.writerow(["Sitio Web", s.get("sitio_web", "")])
                w.writerow(["Conjunto de Pruebas", s.get("conjunto_nombre", "")])
                w.writerow(["Fecha de Registro", str(s.get("fecha", ""))[:19]])
                w.writerow([])

                # Resumen
                res = s.get("resumen", {})
                w.writerow(["RESUMEN DE MÉTRICAS"])
                w.writerow(["Total Tareas", res.get("total_tareas", "")])
                w.writerow(["Éxitos", res.get("exitos", "")])
                w.writerow(["Fallos", res.get("fallos", "")])
                w.writerow(["Tasa Éxito (%)", res.get("tasa_exito_pct", "")])
                w.writerow(["MT Real Promedio (ms)", res.get("mt_real_promedio", "")])
                w.writerow(["MT Teórico Promedio (ms)", res.get("mt_teorico_promedio", "")])
                w.writerow(["Δ Promedio (ms)", res.get("delta_promedio", "")])
                w.writerow([])

                # Tabla detallada
                w.writerow(["Tarea", "Resultado", "A (px)", "W (px)", "ID (bits)", "MT Teórico (ms)", "MT Real (ms)", "Delta (ms)", "Clics"])
                for t in s.get("resultados", []):
                    w.writerow([
                        t.get("nombre", ""),
                        "Éxito" if t.get("exito") else "Fallo",
                        t.get("A", ""),
                        t.get("W", ""),
                        t.get("ID", ""),
                        t.get("mt_teorico", ""),
                        t.get("mt_real", ""),
                        t.get("delta", ""),
                        t.get("clics", 1),
                    ])

            fitts_toast.mostrar_toast(self, f"CSV EXPORTADO EXITOSAMENTE:\n{os.path.basename(ruta)}")
        except Exception as ex:
            fitts_toast.mostrar_toast(self, f"ERROR AL EXPORTAR CSV:\n{ex}", exito=False)

    def _generar_pdf(self):
        if not self.sesion_seleccionada:
            return
        s = self.sesion_seleccionada
        usuario_slug = (s.get("usuario", "usuario")).replace(" ", "_")
        sug_name = f"Reporte_Fitts_{usuario_slug}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"

        ruta, _ = QFileDialog.getSaveFileName(self, "Guardar Reporte PDF", sug_name, "PDF (*.pdf)")
        if not ruta:
            return

        try:
            from reportlab.lib.pagesizes import LETTER
            from reportlab.lib import colors as rl_colors
            from reportlab.lib.units import inch
            from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
            from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle

            doc = SimpleDocTemplate(ruta, pagesize=LETTER,
                                    topMargin=0.6*inch, bottomMargin=0.6*inch,
                                    leftMargin=0.6*inch, rightMargin=0.6*inch)
            styles = getSampleStyleSheet()
            elements = []

            # Título principal
            tit_style = ParagraphStyle(
                'Tit', parent=styles['Title'],
                fontSize=18, spaceAfter=4,
                textColor=rl_colors.HexColor("#1F6FEB")
            )
            elements.append(Paragraph("Fitts Lab — Reporte de Evaluación de Usuario", tit_style))

            sub_style = ParagraphStyle(
                'Sub', parent=styles['Normal'],
                fontSize=9, spaceAfter=14,
                textColor=rl_colors.HexColor("#555555")
            )
            elements.append(Paragraph(f"Generado: {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}  |  Conjunto: <b>{s.get('conjunto_nombre', '')}</b>", sub_style))

            # Tabla de datos del usuario
            u_data = [
                [Paragraph("<b>Usuario:</b> " + str(s.get("usuario", "")), styles['Normal']),
                 Paragraph("<b>Correo:</b> " + str(s.get("correo", "—")), styles['Normal'])],
                [Paragraph("<b>Edad:</b> " + str(s.get("edad", "—")), styles['Normal']),
                 Paragraph("<b>Escolaridad:</b> " + str(s.get("escolaridad", "—")), styles['Normal'])],
                [Paragraph("<b>Navegador:</b> " + str(s.get("navegador", "—")), styles['Normal']),
                 Paragraph("<b>Sitio Web:</b> " + str(s.get("sitio_web", "—")), styles['Normal'])],
            ]
            t_user = Table(u_data, colWidths=[3.4*inch, 3.4*inch])
            t_user.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, -1), rl_colors.HexColor("#F1F5F9")),
                ('BOX', (0, 0), (-1, -1), 0.5, rl_colors.HexColor("#CBD5E1")),
                ('TOPPADDING', (0, 0), (-1, -1), 5),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
            ]))
            elements.append(t_user)
            elements.append(Spacer(1, 14))

            # Tabla de tareas
            encabezados = ["Tarea", "Resultado", "A (px)", "W (px)", "ID (bits)", "MT Teór (ms)", "MT Real (ms)", "Δ (ms)", "Clics"]
            data_t = [encabezados]
            for t in s.get("resultados", []):
                data_t.append([
                    t.get("nombre", ""),
                    "Éxito" if t.get("exito") else "Fallo",
                    f"{t.get('A', 0):.0f}",
                    f"{t.get('W', 0):.0f}",
                    f"{t.get('ID', 0):.3f}",
                    f"{t.get('mt_teorico', 0):.1f}",
                    f"{t.get('mt_real', 0):.0f}",
                    f"{t.get('delta', 0):+.0f}",
                    str(t.get("clics", 1)),
                ])

            col_w = [1.3*inch, 0.7*inch, 0.6*inch, 0.6*inch, 0.7*inch, 0.95*inch, 0.85*inch, 0.6*inch, 0.5*inch]
            t_res = Table(data_t, colWidths=col_w, repeatRows=1)
            estilo_res = TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), rl_colors.HexColor("#1F6FEB")),
                ('TEXTCOLOR', (0, 0), (-1, 0), rl_colors.white),
                ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE', (0, 0), (-1, -1), 8),
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
                ('GRID', (0, 0), (-1, -1), 0.5, rl_colors.HexColor("#CCCCCC")),
                ('ROWBACKGROUNDS', (0, 1), (-1, -1), [rl_colors.HexColor("#F8F9FA"), rl_colors.white]),
                ('TOPPADDING', (0, 0), (-1, -1), 5),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 5),
            ])
            for i, t in enumerate(s.get("resultados", []), start=1):
                if t.get("exito"):
                    estilo_res.add('TEXTCOLOR', (1, i), (1, i), rl_colors.HexColor("#10B981"))
                else:
                    estilo_res.add('TEXTCOLOR', (1, i), (1, i), rl_colors.HexColor("#EF4444"))
            t_res.setStyle(estilo_res)
            elements.append(t_res)
            elements.append(Spacer(1, 14))

            # Resumen global
            res = s.get("resumen", {})
            res_style = ParagraphStyle(
                'Res', parent=styles['Normal'],
                fontSize=9, spaceAfter=3,
                textColor=rl_colors.HexColor("#333333")
            )
            elements.append(Paragraph(f"<b>Total pruebas:</b> {res.get('total_tareas', len(s.get('resultados', [])))}  |  "
                                      f"<b>Éxitos:</b> {res.get('exitos', 0)} ({res.get('tasa_exito_pct', 0):.1f}%)  |  "
                                      f"<b>Fallos:</b> {res.get('fallos', 0)}", res_style))
            elements.append(Paragraph(f"<b>MT Real promedio:</b> {res.get('mt_real_promedio', 0):.1f} ms  |  "
                                      f"<b>MT Teórico promedio:</b> {res.get('mt_teorico_promedio', 0):.1f} ms  |  "
                                      f"<b>Δ promedio:</b> {res.get('delta_promedio', 0):+.1f} ms", res_style))

            doc.build(elements)
            fitts_toast.mostrar_toast(self, f"REPORTE PDF GENERADO EXITOSAMENTE:\n{os.path.basename(ruta)}")

            if sys.platform == 'win32':
                os.startfile(ruta)
            elif sys.platform == 'darwin':
                subprocess.Popen(['open', ruta])
            else:
                subprocess.Popen(['xdg-open', ruta])

        except ImportError:
            fitts_toast.mostrar_toast(self, "SE REQUIERE LA LIBRERIA 'REPORTLAB' PARA GENERAR PDFs\nInstálala con: pip install reportlab", exito=False)
        except Exception as ex:
            fitts_toast.mostrar_toast(self, f"NO SE PUDO GENERAR EL PDF:\n{ex}", exito=False)


