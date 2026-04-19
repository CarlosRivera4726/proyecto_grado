from datetime import datetime
from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel,
    QLineEdit, QPushButton, QListWidget, QListWidgetItem,
)
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QFont

_ESTILO = """
QDialog {
    background: #1C2128;
    color: #E6EDF3;
    font-family: 'Segoe UI', Arial, sans-serif;
}
QLabel { color: #E6EDF3; background: transparent; }
QLineEdit {
    background: #0D1117;
    border: 1px solid #30363D;
    border-radius: 6px;
    color: #E6EDF3;
    padding: 10px 14px;
    font-size: 14px;
}
QLineEdit:focus { border-color: #1F6FEB; }
QPushButton {
    border-radius: 6px; padding: 10px 20px;
    font-size: 13px; font-weight: 600; border: none;
    background: #1F6FEB; color: white;
}
QPushButton:hover { background: #388BFD; }
QPushButton#sec { background: #21262D; border: 1px solid #30363D; }
QPushButton#sec:hover { background: #30363D; }
QListWidget {
    background: #0D1117; border: 1px solid #30363D;
    border-radius: 8px; color: #E6EDF3;
}
QListWidget::item { padding: 12px 16px; border-bottom: 1px solid #21262D; }
QListWidget::item:selected { background: #1F6FEB; color: white; }
QListWidget::item:hover { background: #161B22; }
"""


class LoginDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Fitts Lab — Iniciar Sesión")
        self.setFixedSize(400, 230)
        self.setStyleSheet(_ESTILO)
        self.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.MSWindowsFixedSizeDialogHint)
        self.nombre = ""
        self._build()

    def _build(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(32, 28, 32, 28)
        lay.setSpacing(14)

        lbl_t = QLabel("Iniciar Sesión")
        lbl_t.setStyleSheet("font-size:18px;font-weight:700;")
        lay.addWidget(lbl_t)

        lbl_s = QLabel("Ingresa tu nombre de usuario para continuar.")
        lbl_s.setStyleSheet("color:#8B949E;font-size:12px;")
        lbl_s.setWordWrap(True)
        lay.addWidget(lbl_s)

        self.inp = QLineEdit()
        self.inp.setPlaceholderText("Nombre de usuario")
        self.inp.returnPressed.connect(self._aceptar)
        lay.addWidget(self.inp)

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
        nombre = self.inp.text().strip()
        if not nombre:
            self.inp.setStyleSheet(self.inp.styleSheet() + "border-color:#DA3633;")
            return
        self.nombre = nombre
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
        lay.setContentsMargins(24, 24, 24, 20)
        lay.setSpacing(14)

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
            item.setFont(QFont("Segoe UI", 11))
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
        lay.setContentsMargins(32, 28, 32, 28)
        lay.setSpacing(12)

        lbl_nombre = QLabel(nombre)
        lbl_nombre.setStyleSheet("font-size:16px;font-weight:700;")
        lay.addWidget(lbl_nombre)

        lbl_sub = QLabel("DESCRIPCIÓN DE LA TAREA")
        lbl_sub.setStyleSheet("color:#8B949E;font-size:10px;font-weight:700;letter-spacing:1px;")
        lay.addWidget(lbl_sub)

        lbl_desc = QLabel(descripcion or "Sin descripción.")
        lbl_desc.setWordWrap(True)
        lbl_desc.setStyleSheet(
            "font-size:13px;color:#E6EDF3;"
            "padding:10px 14px;background:#0D1117;"
            "border-radius:6px;border:1px solid #30363D;"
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


class GuardarConjuntoDialog(QDialog):
    def __init__(self, nombre_sugerido: str = "", parent=None):
        super().__init__(parent)
        self.setWindowTitle("Guardar en MongoDB")
        self.setFixedSize(420, 210)
        self.setStyleSheet(_ESTILO)
        self.nombre = ""
        self._build(nombre_sugerido)

    def _build(self, sugerido):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(28, 24, 28, 24)
        lay.setSpacing(14)

        lbl = QLabel("Nombre del conjunto de prueba:")
        lbl.setStyleSheet("font-size:13px;font-weight:600;")
        lay.addWidget(lbl)

        self.inp = QLineEdit(sugerido)
        self.inp.setPlaceholderText("Ej: Prueba página principal v1")
        self.inp.returnPressed.connect(self._aceptar)
        lay.addWidget(self.inp)

        lbl_s = QLabel("Las imágenes se guardarán embebidas en MongoDB.")
        lbl_s.setStyleSheet("color:#8B949E;font-size:11px;")
        lay.addWidget(lbl_s)

        fila = QHBoxLayout()
        btn_cancelar = QPushButton("Cancelar")
        btn_cancelar.setObjectName("sec")
        btn_cancelar.clicked.connect(self.reject)
        btn_ok = QPushButton("Guardar →")
        btn_ok.clicked.connect(self._aceptar)
        fila.addWidget(btn_cancelar)
        fila.addStretch()
        fila.addWidget(btn_ok)
        lay.addLayout(fila)

    def _aceptar(self):
        nombre = self.inp.text().strip()
        if not nombre:
            return
        self.nombre = nombre
        self.accept()
