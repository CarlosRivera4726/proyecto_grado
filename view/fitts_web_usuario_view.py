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
    QTableWidgetItem, QHeaderView, QGridLayout, QGraphicsDropShadowEffect
)
from PyQt6.QtCore import Qt, QUrl, pyqtSignal, QSize
from PyQt6.QtGui import QCursor, QFont, QColor
from PyQt6.QtWebEngineWidgets import QWebEngineView
import qtawesome as qta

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
    solicitar_recargar_pagina = pyqtSignal()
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
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet("FittsWebUsuarioView { background-color: #111827; }")

        root_lay = QGridLayout(self)
        root_lay.setContentsMargins(0, 0, 0, 0)
        root_lay.setSpacing(0)

        # 1. Navegador Web Central
        self.web_view = QWebEngineView()
        self.web_view.setUrl(QUrl("about:blank"))
        root_lay.addWidget(self.web_view, 0, 0)

        # 2. Panel Flotante Inferior
        self.barra_control = self._crear_barra_control()
        root_lay.addWidget(self.barra_control, 0, 0, Qt.AlignmentFlag.AlignBottom | Qt.AlignmentFlag.AlignHCenter)

    def _crear_barra_control(self) -> QWidget:
        container = QWidget()
        container.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        container.setStyleSheet("background: transparent;")
        
        lay_container = QVBoxLayout(container)
        lay_container.setContentsMargins(0, 0, 0, 24)

        panel = QFrame()
        panel.setFixedHeight(64)
        panel.setStyleSheet(f"""
            QFrame {{
                background-color: {CARD};
                border: 1px solid {BORDE};
                border-radius: 32px;
            }}
        """)
        
        shadow = QGraphicsDropShadowEffect()
        shadow.setBlurRadius(15)
        shadow.setOffset(0, 4)
        shadow.setColor(QColor(0, 0, 0, 40))
        panel.setGraphicsEffect(shadow)

        lay = QHBoxLayout(panel)
        lay.setContentsMargins(24, 8, 24, 8)
        lay.setSpacing(16)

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

        # Botón Recargar Página (al lado izquierdo de Iniciar Tarea)
        self.btn_recargar = QPushButton(" Recargar página")
        self.btn_recargar.setIcon(qta.icon("fa5s.sync-alt", color=TEXTO))
        self.btn_recargar.setIconSize(QSize(14, 14))
        self.btn_recargar.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_recargar.setStyleSheet(qss_btn_secundario())
        self.btn_recargar.clicked.connect(self.solicitar_recargar_pagina.emit)
        lay.addWidget(self.btn_recargar)

        # Botones de Acción (Iniciar, Repetir, Siguiente)
        self.btn_iniciar = QPushButton(" Iniciar Tarea (5s)")
        self.btn_iniciar.setIcon(qta.icon("fa5s.play", color="#FFFFFF"))
        self.btn_iniciar.setIconSize(QSize(14, 14))
        self.btn_iniciar.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_iniciar.setStyleSheet(qss_btn_primario())
        self.btn_iniciar.clicked.connect(self.solicitar_iniciar_tarea.emit)
        lay.addWidget(self.btn_iniciar)

        self.btn_repetir = QPushButton(" Repetir")
        self.btn_repetir.setIcon(qta.icon("fa5s.redo", color=TEXTO))
        self.btn_repetir.setIconSize(QSize(14, 14))
        self.btn_repetir.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_repetir.setStyleSheet(qss_btn_secundario())
        self.btn_repetir.setEnabled(False)
        self.btn_repetir.clicked.connect(self.solicitar_repetir_tarea.emit)
        lay.addWidget(self.btn_repetir)

        self.btn_siguiente = QPushButton(" Siguiente Tarea")
        self.btn_siguiente.setIcon(qta.icon("fa5s.arrow-right", color="#FFFFFF"))
        self.btn_siguiente.setIconSize(QSize(14, 14))
        self.btn_siguiente.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_siguiente.setStyleSheet(f"""
            QPushButton {{
                background-color: {EXITO};
                color: #FFFFFF;
                border: 3px solid {EXITO};
                border-radius: 8px;
                padding: 10px 20px;
                font-size: 13px;
                font-weight: 700;
            }}
            QPushButton:hover {{
                background-color: #0B5C30;
                border-color: #0B5C30;
            }}
            QPushButton:disabled {{
                background-color: #E5E7EB;
                color: #9CA3AF;
                border-color: #E5E7EB;
            }}
        """)
        self.btn_siguiente.setEnabled(False)
        self.btn_siguiente.clicked.connect(self.solicitar_siguiente_tarea.emit)
        lay.addWidget(self.btn_siguiente)

        lay_container.addWidget(panel)
        return container

    # Actualizadores de interfaz
    def set_info_tarea(self, idx: int, total: int, nombre: str, desc: str):
        pass  # Los textos fueron removidos del panel flotante según requerimiento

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
        self.btn_recargar.setEnabled(False)

    def set_estado_activo(self):
        self.badge_estado.setText("EN CURSO...")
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
        self.btn_recargar.setEnabled(True)
        self.btn_repetir.setEnabled(True)
        self.btn_siguiente.setEnabled(True)

    def reset_botones_nueva_tarea(self):
        self.btn_iniciar.setEnabled(True)
        self.btn_recargar.setEnabled(True)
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
