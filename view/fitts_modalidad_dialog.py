"""
view/fitts_modalidad_dialog.py — Diálogo de Selección de Modalidad (Web vs Escritorio)
=====================================================================================
Permite al evaluador (Tester) o participante (Usuario) elegir si desea interactuar
con una página web en vivo en el navegador embebido (con marcadores DOM) o con
la modalidad clásica basada en imágenes/capturas de escritorio.
"""

from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QFrame,
    QPushButton, QGraphicsDropShadowEffect, QSizePolicy
)
from PyQt6.QtCore import Qt, pyqtSignal, QSize
from PyQt6.QtGui import QCursor, QColor

from config.theme import (
    C, ESTILO_DIALOGO, PRIMARIO, PRIMARIO_HOVER, FONDO, CARD, BORDE,
    TEXTO, TEXTO_SEC, TEXTO_TER, qss_titulo, qss_subtitulo
)
from view.fitts_icono import icono_volver


class TarjetaModalidad(QFrame):
    """Tarjeta interactiva para seleccionar la modalidad."""
    clicked = pyqtSignal()

    def __init__(self, titulo: str, subtitulo: str, icono_texto: str, parent=None):
        super().__init__(parent)
        self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.setFixedSize(220, 160)
        self.setObjectName("tarjeta")
        self.setStyleSheet(f"""
            QFrame#tarjeta {{
                background-color: {CARD};
                border: 2px solid {BORDE};
                border-radius: 12px;
            }}
            QFrame#tarjeta:hover {{
                border-color: {PRIMARIO};
                background-color: #F4F8FC;
            }}
        """)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 20, 16, 20)
        lay.setSpacing(8)
        lay.setAlignment(Qt.AlignmentFlag.AlignCenter)

        lbl_ico = QLabel(icono_texto)
        lbl_ico.setStyleSheet(f"font-size: 32px; background: transparent; color: {PRIMARIO};")
        lbl_ico.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_ico.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        lay.addWidget(lbl_ico)

        lbl_tit = QLabel(titulo)
        lbl_tit.setStyleSheet(f"font-size: 14px; font-weight: 800; color: {TEXTO}; background: transparent;")
        lbl_tit.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_tit.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        lay.addWidget(lbl_tit)

        lbl_sub = QLabel(subtitulo)
        lbl_sub.setWordWrap(True)
        lbl_sub.setStyleSheet(f"font-size: 11px; color: {TEXTO_SEC}; background: transparent;")
        lbl_sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_sub.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        lay.addWidget(lbl_sub)

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(e)


class DialogoModalidad(QDialog):
    """
    Diálogo moderno para seleccionar si se desea la modalidad
    Web (Navegador) o Escritorio (Imagen).
    """
    def __init__(self, rol="TESTER", parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Fitts Lab — Modalidad {rol}")
        self.setFixedSize(540, 320)
        self.setStyleSheet(ESTILO_DIALOGO)
        self.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.MSWindowsFixedSizeDialogHint)
        self.modalidad_seleccionada = None  # 'web' | 'escritorio' | None
        self.rol = rol
        self._build()

    def _build(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(32, 20, 32, 28)
        lay.setSpacing(16)

        # Fila superior de retroceso
        top = QHBoxLayout()
        btn_back = QPushButton()
        btn_back.setToolTip("Volver")
        btn_back.setFixedSize(36, 36)
        btn_back.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        btn_back.setIcon(icono_volver(TEXTO))
        btn_back.setIconSize(QSize(20, 20))
        btn_back.setStyleSheet(f"background: transparent; border: 1px solid {BORDE}; border-radius: 6px;")
        btn_back.clicked.connect(self.reject)
        top.addWidget(btn_back, alignment=Qt.AlignmentFlag.AlignLeft)
        top.addStretch()
        lay.addLayout(top)

        # Título y Subtítulo
        lbl_t = QLabel(f"Selecciona la Modalidad ({self.rol})")
        lbl_t.setStyleSheet(qss_titulo())
        lbl_t.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(lbl_t)

        lbl_s = QLabel("Elige el entorno en el que se diseñarán o ejecutarán las tareas:")
        lbl_s.setStyleSheet(qss_subtitulo())
        lbl_s.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(lbl_s)

        # Tarjetas de selección
        fila_cards = QHBoxLayout()
        fila_cards.setSpacing(20)
        fila_cards.setAlignment(Qt.AlignmentFlag.AlignCenter)

        card_web = TarjetaModalidad(
            titulo="Navegador Web",
            subtitulo="Inspección DOM, código fuente y marcadores en páginas web.",
            icono_texto="🌐"
        )
        card_web.clicked.connect(lambda: self._elegir("web"))
        fila_cards.addWidget(card_web)

        card_escritorio = TarjetaModalidad(
            titulo="Escritorio / Imagen",
            subtitulo="Captura de pantalla o imagen estática con zonas de clic.",
            icono_texto="🖥️"
        )
        card_escritorio.clicked.connect(lambda: self._elegir("escritorio"))
        fila_cards.addWidget(card_escritorio)

        lay.addLayout(fila_cards)

    def _elegir(self, modalidad: str):
        self.modalidad_seleccionada = modalidad
        self.accept()
