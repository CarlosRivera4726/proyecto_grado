"""
Fitts Lab — Pantalla de Inicio
===============================
Diseño según Figma:
  - Fondo oscuro exterior
  - Panel gris central con logo FITTS y dos tarjetas de selección
  - TESTER → abre TesterWindow
  - USUARIO → abre UsuarioWindow
"""

import sys
from PyQt6.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QFrame, QGraphicsDropShadowEffect,
    QMessageBox
)
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QFont, QColor, QCursor

from fitts_icono import icono_fitts

# ─────────────────────────────────────────────────────────────────────────────
#  ESTILO QSS
# ─────────────────────────────────────────────────────────────────────────────
ESTILO = """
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


# ─────────────────────────────────────────────────────────────────────────────
#  WIDGET: Tarjeta clickeable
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
#  VENTANA PRINCIPAL
# ─────────────────────────────────────────────────────────────────────────────
class BienvenidaWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("inicio")
        self.setWindowIcon(icono_fitts())
        self.setObjectName("root")
        self.setStyleSheet(ESTILO)
        self._construir()
        self.show()

    def _construir(self):
        # Layout raíz: el panel gris ocupa todo el ancho y alto
        root_lay = QVBoxLayout(self)
        root_lay.setContentsMargins(0, 0, 0, 0)

        # ── Panel central gris (fondo de la ventana) ─────────────────────────
        panel = QFrame()
        panel.setObjectName("panel_central")

        panel_lay = QVBoxLayout(panel)
        panel_lay.setContentsMargins(0, 48, 0, 48)
        panel_lay.setSpacing(36)
        panel_lay.setAlignment(Qt.AlignmentFlag.AlignCenter)

        # ── Logo FITTS ────────────────────────────────────────────────────────
        logo_box = QFrame()
        logo_box.setObjectName("logo_box")
        logo_box.setFixedSize(120, 100)

        logo_lay = QVBoxLayout(logo_box)
        logo_lay.setContentsMargins(0, 0, 0, 0)
        logo_lay.setAlignment(Qt.AlignmentFlag.AlignCenter)

        # Píldora negra interior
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

        # ── Fila de tarjetas ──────────────────────────────────────────────────
        fila = QHBoxLayout()
        fila.setSpacing(30)
        fila.setAlignment(Qt.AlignmentFlag.AlignHCenter)

        self.card_tester = RoleCard("TESTER")
        self.card_tester.clicked.connect(self._abrir_tester)
        fila.addWidget(self.card_tester)

        self.card_usuario = RoleCard("USUARIO")
        self.card_usuario.clicked.connect(self._abrir_usuario)
        fila.addWidget(self.card_usuario)

        panel_lay.addLayout(fila)

        root_lay.addWidget(panel)

    # ── Acciones ──────────────────────────────────────────────────────────────
    def _abrir_tester(self):
        try:
            from fitts_tester import TesterWindow, ESTILO as EST
            QApplication.instance().setStyleSheet(EST)
            self.close()
            self._win = TesterWindow()
            self._win.showMaximized()
            self._win.arrancar()
        except Exception as exc:
            self._error("No se pudo abrir el módulo Tester", str(exc))

    def _abrir_usuario(self):
        try:
            from fitts_usuario import UsuarioWindow, ESTILO as EST
            QApplication.instance().setStyleSheet(EST)
            self.close()
            self._win = UsuarioWindow()
            self._win.show()
            self._win.arrancar()
        except Exception as exc:
            self._error("No se pudo abrir el módulo Usuario", str(exc))

    def _error(self, titulo, detalle):
        msg = QMessageBox(self)
        msg.setWindowTitle("Error")
        msg.setText(titulo)
        msg.setInformativeText(detalle)
        msg.setIcon(QMessageBox.Icon.Critical)
        msg.exec()


# ─────────────────────────────────────────────────────────────────────────────
#  MAIN
# ─────────────────────────────────────────────────────────────────────────────
def main():
    app = QApplication(sys.argv)
    app.setApplicationName("Fitts Lab")
    app.setWindowIcon(icono_fitts())
    app.setFont(QFont("Inter", 10))
    app.setStyleSheet(ESTILO)

    ventana = BienvenidaWindow()
    ventana.showMaximized()
    sys.exit(app.exec())


if __name__ == "__main__":
    import traceback
    try:
        main()
    except Exception:
        traceback.print_exc()
        input("Presiona Enter para cerrar...")
