"""
view/fitts_web_usuario_view.py — Vista del Módulo Usuario Web (Ejecución de Pruebas)
===================================================================================
Provee la interfaz visual para que el Usuario ejecute pruebas en la web real:
- Barra superior con instrucciones claras de la tarea y cuenta regresiva de 5s.
- Navegador QWebEngineView con marcadores de tarea invisibles inyectados.
- Notificaciones de retroalimentación de la Ley de Fitts (tiempo real, delta, éxito).
- Diálogo final con reporte estadístico de usabilidad.
"""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QFrame, QSizePolicy, QProgressBar, QDialog, QTableWidget,
    QTableWidgetItem, QHeaderView
)
from PyQt6.QtCore import Qt, QUrl, pyqtSignal, QSize
from PyQt6.QtGui import QCursor, QFont, QColor
from PyQt6.QtWebEngineWidgets import QWebEngineView

import view.fitts_toast as fitts_toast
from view.fitts_icono import icono_fitts, icono_volver, icono_avanzar
from config.theme import (
    C, ESTILO_APP, PRIMARIO, PRIMARIO_HOVER, FONDO, CARD, BORDE,
    BORDE_FUERTE, TEXTO, TEXTO_SEC, TEXTO_TER, EXITO, ERROR, ADVERTENCIA,
    qss_btn_primario, qss_btn_secundario, qss_titulo, qss_subtitulo
)


class FittsWebUsuarioView(QWidget):
    """
    Vista del Usuario para pruebas basadas en navegador web.
    """
    solicitar_iniciar_tarea = pyqtSignal()
    solicitar_repetir_tarea = pyqtSignal()
    solicitar_siguiente_tarea = pyqtSignal()
    solicitar_finalizar_sesion = pyqtSignal()
    solicitar_volver = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("root_web_usuario")
        self.setStyleSheet(ESTILO_APP)
        self._build_ui()

    def _build_ui(self):
        root_lay = QVBoxLayout(self)
        root_lay.setContentsMargins(0, 0, 0, 0)
        root_lay.setSpacing(0)

        # 1. Barra Superior con Instrucciones y Controles de la Prueba
        self.barra_control = self._crear_barra_control()
        root_lay.addWidget(self.barra_control)

        # 2. Navegador Web Central
        self.web_view = QWebEngineView()
        self.web_view.setUrl(QUrl("about:blank"))
        root_lay.addWidget(self.web_view, 1)

    def _crear_barra_control(self) -> QWidget:
        barra = QFrame()
        barra.setFixedHeight(72)
        barra.setStyleSheet(f"""
            QFrame {{
                background-color: {CARD};
                border-bottom: 2px solid {BORDE};
            }}
        """)
        lay = QHBoxLayout(barra)
        lay.setContentsMargins(16, 8, 16, 8)
        lay.setSpacing(14)

        # Botón Salir / Volver
        self.btn_volver = QPushButton()
        self.btn_volver.setToolTip("Volver al Menú Principal")
        self.btn_volver.setFixedSize(40, 40)
        self.btn_volver.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_volver.setIcon(icono_volver(TEXTO))
        self.btn_volver.setIconSize(QSize(22, 22))
        self.btn_volver.setStyleSheet(f"""
            QPushButton {{
                background: transparent;
                border: 1px solid {BORDE};
                border-radius: 6px;
            }}
            QPushButton:hover {{
                border-color: {ERROR};
                background-color: #FEE2E2;
            }}
        """)
        self.btn_volver.clicked.connect(self.solicitar_volver.emit)
        lay.addWidget(self.btn_volver)

        # Sección Informativa: Número de tarea, Nombre e Instrucción
        info_box = QVBoxLayout()
        info_box.setSpacing(2)

        self.lbl_tarea_titulo = QLabel("Tarea 1 de 1: Cargando...")
        self.lbl_tarea_titulo.setStyleSheet(f"font-size: 14px; font-weight: 800; color: {PRIMARIO};")
        info_box.addWidget(self.lbl_tarea_titulo)

        self.lbl_tarea_desc = QLabel("Instrucción: Espera a que cargue la página web.")
        self.lbl_tarea_desc.setStyleSheet(f"font-size: 12px; color: {TEXTO_SEC};")
        info_box.addWidget(self.lbl_tarea_desc)

        lay.addLayout(info_box, 1)

        # Badge de Estado / Cuenta Regresiva
        self.badge_estado = QLabel("ESPERANDO INICIO")
        self.badge_estado.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.badge_estado.setFixedHeight(36)
        self.badge_estado.setMinimumWidth(180)
        self.badge_estado.setStyleSheet(f"""
            QLabel {{
                background-color: {FONDO};
                color: {TEXTO_SEC};
                border: 1px solid {BORDE};
                border-radius: 18px;
                font-size: 12px;
                font-weight: 700;
                letter-spacing: 1px;
                padding: 0 12px;
            }}
        """)
        lay.addWidget(self.badge_estado)

        # Botones de Acción (Iniciar, Repetir, Siguiente)
        self.btn_iniciar = QPushButton("▶ Iniciar Tarea (5s)")
        self.btn_iniciar.setFixedHeight(38)
        self.btn_iniciar.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_iniciar.setStyleSheet(qss_btn_primario())
        self.btn_iniciar.clicked.connect(self.solicitar_iniciar_tarea.emit)
        lay.addWidget(self.btn_iniciar)

        self.btn_repetir = QPushButton("↻ Repetir")
        self.btn_repetir.setFixedHeight(38)
        self.btn_repetir.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_repetir.setStyleSheet(qss_btn_secundario())
        self.btn_repetir.setEnabled(False)
        self.btn_repetir.clicked.connect(self.solicitar_repetir_tarea.emit)
        lay.addWidget(self.btn_repetir)

        self.btn_siguiente = QPushButton("Siguiente Tarea ➔")
        self.btn_siguiente.setFixedHeight(38)
        self.btn_siguiente.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_siguiente.setStyleSheet(f"""
            QPushButton {{
                background-color: {EXITO};
                color: #FFFFFF;
                border-radius: 6px;
                font-weight: 700;
                padding: 0 14px;
                border: none;
            }}
            QPushButton:hover {{
                background-color: #0B5C30;
            }}
            QPushButton:disabled {{
                background-color: #E5E7EB;
                color: #9CA3AF;
            }}
        """)
        self.btn_siguiente.setEnabled(False)
        self.btn_siguiente.clicked.connect(self.solicitar_siguiente_tarea.emit)
        lay.addWidget(self.btn_siguiente)

        return barra

    # Actualizadores de interfaz
    def set_info_tarea(self, idx: int, total: int, nombre: str, desc: str):
        self.lbl_tarea_titulo.setText(f"Tarea {idx + 1} de {total}: {nombre}")
        self.lbl_tarea_desc.setText(f"Instrucción: <b>{desc}</b>")

    def set_estado_conteo(self, segundos_restantes: int):
        self.badge_estado.setText(f"PREPARANDO... {segundos_restantes}s")
        self.badge_estado.setStyleSheet(f"""
            QLabel {{
                background-color: #FEF3C7;
                color: {ADVERTENCIA};
                border: 1px solid #FDE68A;
                border-radius: 18px;
                font-size: 13px;
                font-weight: 800;
            }}
        """)
        self.btn_iniciar.setEnabled(False)

    def set_estado_activo(self):
        self.badge_estado.setText("¡HAZ CLIC EN EL OBJETIVO!")
        self.badge_estado.setStyleSheet(f"""
            QLabel {{
                background-color: #DEF7EC;
                color: {EXITO};
                border: 1px solid #BCF0DA;
                border-radius: 18px;
                font-size: 13px;
                font-weight: 800;
            }}
        """)
        self.btn_iniciar.setEnabled(False)
        self.btn_repetir.setEnabled(True)

    def set_estado_completado(self, exito: bool, mt_real: float, mt_teorico: float):
        delta = mt_real - mt_teorico
        signo = "+" if delta > 0 else ""
        if exito:
            self.badge_estado.setText(f"ÉXITO | MT: {mt_real:.0f}ms (Δ: {signo}{delta:.0f}ms)")
            self.badge_estado.setStyleSheet(f"""
                QLabel {{
                    background-color: #EAF3FC;
                    color: {PRIMARIO};
                    border: 1px solid #BFDBFE;
                    border-radius: 18px;
                    font-size: 12px;
                    font-weight: 800;
                }}
            """)
        else:
            self.badge_estado.setText("FALLO (Clic fuera del objetivo)")
            self.badge_estado.setStyleSheet(f"""
                QLabel {{
                    background-color: #FEE2E2;
                    color: {ERROR};
                    border: 1px solid #FCA5A5;
                    border-radius: 18px;
                    font-size: 12px;
                    font-weight: 800;
                }}
            """)
        self.btn_siguiente.setEnabled(True)
        self.btn_repetir.setEnabled(True)

    def reset_botones_nueva_tarea(self):
        self.btn_iniciar.setEnabled(True)
        self.btn_repetir.setEnabled(False)
        self.btn_siguiente.setEnabled(False)
        self.badge_estado.setText("ESPERANDO INICIO")
        self.badge_estado.setStyleSheet(f"""
            QLabel {{
                background-color: {FONDO};
                color: {TEXTO_SEC};
                border: 1px solid {BORDE};
                border-radius: 18px;
                font-size: 12px;
                font-weight: 700;
            }}
        """)
