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
from PyQt6.QtWebEngineCore import QWebEnginePage
import qtawesome as qta

import view.fitts_toast as fitts_toast
from view.fitts_icono import icono_fitts, icono_volver, icono_avanzar
from config.theme import (
    C, ESTILO_APP, PRIMARIO, PRIMARIO_HOVER, FONDO, CARD, BORDE,
    BORDE_FUERTE, TEXTO, TEXTO_SEC, TEXTO_TER, EXITO, ERROR, ADVERTENCIA,
    qss_btn_primario, qss_btn_secundario, qss_btn_peligro, qss_titulo, qss_subtitulo, FUENTE
)


def _destino_normalizado(url: str) -> str:
    """URL sin barra final ni fragmento '#' (navegar a un ancla de la misma
    página no es salir de la web de la tarea)."""
    s = (url or "").strip().rstrip("/")
    indice_fragmento = s.find("#")
    if indice_fragmento != -1:
        s = s[:indice_fragmento]
    return s.rstrip("/")


def _navegacion_permitida(destino: str, url_permitida: str,
                          es_frame_principal: bool, es_redirect: bool,
                          es_reload: bool, es_back_forward: bool,
                          modo_medicion: bool, permitir_redirects: bool) -> bool:
    """Regla única de navegación página bloqueada (testeable sin Qt).

    El usuario JAMÁS sale de la web de la tarea: solo se admite exactamente la
    misma URL (anclas #, recargas). Las redirecciones de servidor del primer
    load (http→https, www↔sin-www, login) solo se toleran mientras
    permitir_redirects=True — ventana transitoria que el VM abre justo antes
    de setUrl y cierra al completarse la carga. En medición se bloquea además
    recargar/volver (reiniciarían el JS y perderían clics/trayectoria).
    Iframes siempre entran (no rompen el layout)."""
    if not es_frame_principal:
        return True
    if not destino or destino == "about:blank":
        return True
    mismo_destino = _destino_normalizado(destino) == _destino_normalizado(url_permitida)
    if mismo_destino:
        if modo_medicion and (es_reload or es_back_forward):
            return False
        return True
    if permitir_redirects and es_redirect:
        return True
    return False


class PaginaWebBloqueada(QWebEnginePage):
    """QWebEnginePage que bloquea la navegación libre del Usuario.

    Permite la URL de la tarea activa (y about:blank). Clics en enlaces,
    redirecciones JS, formularios o window.open hacia otra URL se impiden
    silenciosamente. Durante la medición (modo_medicion=True) el bloqueo es
    estricto: ningún cambio de dirección, ni siquiera redirecciones.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        # URL permitida actual (se actualiza con la tarea activa)
        self.url_permitida = ""
        # True desde el countdown hasta el fin de la tarea: bloqueo estricto
        self.modo_medicion = False
        # True únicamente mientras se carga una tarea por primera vez:
        # permite las redirecciones de servidor de ese load y se cierra luego
        self.permitir_redirects = False

    def acceptNavigationRequest(self, url, tipo_navegacion, es_frame_principal):
        _nt = QWebEnginePage.NavigationType
        _tipo_redirect = getattr(_nt, "NavigationTypeRedirect", getattr(_nt, "Redirect", None))
        _tipo_reload = getattr(_nt, "NavigationTypeReload", getattr(_nt, "Reload", None))
        _tipo_back = getattr(_nt, "NavigationTypeBackForward", getattr(_nt, "BackForward", None))
        es_reload = (_tipo_reload is not None and tipo_navegacion == _tipo_reload)
        es_back = (_tipo_back is not None and tipo_navegacion == _tipo_back)
        return _navegacion_permitida(
            url.toString(), self.url_permitida,
            es_frame_principal,
            (_tipo_redirect is not None and tipo_navegacion == _tipo_redirect),
            es_reload, es_back, self.modo_medicion, self.permitir_redirects)

    def createWindow(self, tipo_ventana):
        # window.open / target="_blank": no abrir ninguna ventana nueva
        return None


class FittsWebUsuarioView(QWidget):
    """
    Vista del Usuario para pruebas basadas en navegador web.
    """
    solicitar_recargar_pagina = pyqtSignal()
    solicitar_iniciar_tarea = pyqtSignal()
    solicitar_detener_prueba = pyqtSignal()
    solicitar_repetir_tarea = pyqtSignal()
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

        # Contenedor central que empaqueta el navegador y la barra de opciones
        self.contenedor_central = QWidget()
        self.contenedor_central.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.contenedor_central.setStyleSheet("background: transparent;")

        lay_central = QVBoxLayout(self.contenedor_central)
        lay_central.setContentsMargins(0, 0, 0, 0)
        lay_central.setSpacing(12)

        # 1. Navegador Web
        self.web_view = QWebEngineView()
        self.pagina_bloqueada = PaginaWebBloqueada(self.web_view)
        self.web_view.setPage(self.pagina_bloqueada)
        self.web_view.setUrl(QUrl("about:blank"))
        lay_central.addWidget(self.web_view, alignment=Qt.AlignmentFlag.AlignCenter)

        # 2. Barra de opciones DEBAJO del navegador (justo debajito, con espaciado limpio)
        self.barra_control = self._crear_barra_control()
        lay_central.addWidget(self.barra_control, alignment=Qt.AlignmentFlag.AlignCenter)

        # Empaquetar todo el contenedor centrado vertical y horizontalmente en la pantalla
        root_lay.addWidget(self.contenedor_central, 0, 0, alignment=Qt.AlignmentFlag.AlignCenter)

    def _crear_barra_control(self) -> QWidget:
        """Barra de opciones: se ubica directamente debajo del navegador."""
        container = QWidget()
        container.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        container.setStyleSheet("background: transparent;")

        lay_container = QVBoxLayout(container)
        lay_container.setContentsMargins(0, 0, 0, 0)
        lay_container.setSpacing(0)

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

        # Botón Recargar Página (antes de Iniciar Tarea)
        self.btn_recargar = QPushButton(" Recargar Página")
        self.btn_recargar.setIcon(qta.icon("fa5s.sync-alt", color=TEXTO))
        self.btn_recargar.setIconSize(QSize(14, 14))
        self.btn_recargar.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_recargar.setStyleSheet(qss_btn_secundario())
        self.btn_recargar.clicked.connect(self.solicitar_recargar_pagina.emit)
        lay.addWidget(self.btn_recargar)

        # Botones de Acción (Iniciar, Repetir)
        self.btn_iniciar = QPushButton(" Iniciar Tarea (5s)")
        self.btn_iniciar.setIcon(qta.icon("fa5s.play", color="#FFFFFF"))
        self.btn_iniciar.setIconSize(QSize(14, 14))
        self.btn_iniciar.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_iniciar.setStyleSheet(qss_btn_primario())
        self.btn_iniciar.clicked.connect(self.solicitar_iniciar_tarea.emit)
        lay.addWidget(self.btn_iniciar)

        # Botón Mandar a Revisión: el usuario nunca alcanzó el objetivo y decide
        # forzar el cierre de la tarea (igual que si hubiera hecho clic en él).
        self.btn_detener = QPushButton(" Mandar a Revisión")
        self.btn_detener.setIcon(qta.icon("fa5s.stop", color="#FFFFFF"))
        self.btn_detener.setIconSize(QSize(14, 14))
        self.btn_detener.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_detener.setStyleSheet(qss_btn_peligro())
        self.btn_detener.setEnabled(False)
        self.btn_detener.clicked.connect(self.solicitar_detener_prueba.emit)
        lay.addWidget(self.btn_detener)

        self.btn_repetir = QPushButton(" Repetir")
        self.btn_repetir.setIcon(qta.icon("fa5s.redo", color=TEXTO))
        self.btn_repetir.setIconSize(QSize(14, 14))
        self.btn_repetir.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_repetir.setStyleSheet(qss_btn_secundario())
        self.btn_repetir.setEnabled(False)
        self.btn_repetir.clicked.connect(self.solicitar_repetir_tarea.emit)
        lay.addWidget(self.btn_repetir)

        # Centrar la "píldora" horizontalmente dentro de la fila inferior
        lay_container.addWidget(panel, alignment=Qt.AlignmentFlag.AlignHCenter)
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
        self.btn_detener.setEnabled(False)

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
        self.btn_detener.setEnabled(True)
        self.btn_repetir.setEnabled(True)

    def reset_botones_nueva_tarea(self):
        self.btn_iniciar.setEnabled(True)
        self.btn_recargar.setEnabled(True)
        self.btn_detener.setEnabled(False)
        self.btn_repetir.setEnabled(False)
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

    def set_esperando_evaluador(self):
        """Deshabilita controles y actualiza el badge mientras el tester remoto valida la tarea."""
        self.btn_iniciar.setEnabled(False)
        self.btn_recargar.setEnabled(False)
        self.btn_detener.setEnabled(False)
        self.btn_repetir.setEnabled(False)
        self.badge_estado.setText("ESPERANDO AL EVALUADOR")
        self.badge_estado.setStyleSheet(f"""
            QLabel {{
                background-color: {FONDO};
                color: {EXITO};
                border: 1px solid {EXITO};
                border-radius: 18px;
                font-size: 11px;
                font-weight: 700;
                padding: 0 16px;
            }}
        """)

    @property
    def btn_iniciar_tarea(self):
        return self.btn_iniciar

    @property
    def btn_repetir_tarea(self):
        return self.btn_repetir


class DialogoAvisoTesterObjetivo(QDialog):
    """
    Diálogo modal de aviso automático para el Tester cuando el Usuario
    completa el objetivo de una tarea.
    Muestra las métricas congeladas al instante del impacto (MT real, MT teórico,
    delta y clics acumulados) y le da al Tester la potestad de aprobar y continuar
    o repetir la tarea actual conservando los clics acumulados.
    """
    def __init__(self, *args, parent=None, tarea=None, num_tarea=1, total_tareas=1,
                 mt_real=0.0, mt_teorico=0.0, delta=0.0, clics=1,
                 detenido_por_usuario=False, **kwargs):
        # Soporte para paso de diccionario de evento como argumento
        if args and isinstance(args[0], dict):
            ev = dict(args[0])
            tarea = ev.get("tarea", tarea)
            num_tarea = ev.get("num_tarea", num_tarea)
            total_tareas = ev.get("total_tareas", total_tareas)
            mt_real = ev.get("mt_real", mt_real)
            mt_teorico = ev.get("mt_teorico", mt_teorico)
            delta = ev.get("delta", delta)
            clics = ev.get("clics", clics)
            detenido_por_usuario = ev.get("detenido_por_usuario", detenido_por_usuario)
        elif args:
            parent = args[0]
            if len(args) > 1: tarea = args[1]
            if len(args) > 2: num_tarea = args[2]
            if len(args) > 3: total_tareas = args[3]
            if len(args) > 4: mt_real = args[4]
            if len(args) > 5: mt_teorico = args[5]
            if len(args) > 6: delta = args[6]
            if len(args) > 7: clics = args[7]

        # Parámetros adicionales por kwargs
        if "tarea" in kwargs: tarea = kwargs["tarea"]
        if "num_tarea" in kwargs: num_tarea = kwargs["num_tarea"]
        if "total_tareas" in kwargs: total_tareas = kwargs["total_tareas"]
        if "mt_real" in kwargs: mt_real = kwargs["mt_real"]
        if "mt_teorico" in kwargs: mt_teorico = kwargs["mt_teorico"]
        if "delta" in kwargs: delta = kwargs["delta"]
        if "clics" in kwargs: clics = kwargs["clics"]
        if "detenido_por_usuario" in kwargs:
            detenido_por_usuario = bool(kwargs["detenido_por_usuario"])

        self.detenido_por_usuario = bool(detenido_por_usuario)

        super().__init__(parent)
        self.setWindowTitle("Fitts Lab — Aviso para el Tester")
        self.setModal(True)
        self.setFixedSize(500, 380)
        self.setStyleSheet(f"""
            QDialog {{
                background-color: {FONDO};
            }}
            QLabel {{
                font-family: {FUENTE};
            }}
        """)

        self.accion = "continuar"

        lay = QVBoxLayout(self)
        lay.setContentsMargins(28, 28, 28, 28)
        lay.setSpacing(16)

        # Encabezado
        lay_header = QVBoxLayout()
        lay_header.setSpacing(4)

        lbl_badge = QLabel("AVISO PARA EL TESTER")
        lbl_badge.setStyleSheet(f"""
            QLabel {{
                color: {PRIMARIO};
                font-size: 11px;
                font-weight: 800;
                letter-spacing: 1px;
            }}
        """)
        lay_header.addWidget(lbl_badge)

        lbl_tit = QLabel("¡Objetivo Completado!" if not self.detenido_por_usuario
                     else "¡Prueba Detenida por el Usuario!")
        lbl_tit.setStyleSheet(f"""
            QLabel {{
                font-size: 20px;
                font-weight: 800;
                color: {TEXTO};
            }}
        """)
        lay_header.addWidget(lbl_tit)

        if self.detenido_por_usuario:
            lbl_sub = QLabel("El usuario no alcanzó el objetivo y pulsó «Mandar a Revisión». Decide si apruebas la tarea o la repite.")
        else:
            lbl_sub = QLabel("El usuario ha alcanzado el objetivo de la tarea. La medición de tiempo se detuvo automáticamente.")
        lbl_sub.setWordWrap(True)
        lbl_sub.setStyleSheet(f"""
            QLabel {{
                font-size: 12px;
                color: {TEXTO_SEC};
                line-height: 1.4;
            }}
        """)
        lay_header.addWidget(lbl_sub)
        lay.addLayout(lay_header)

        # Tarjeta con información y métricas congeladas
        card = QFrame()
        card.setObjectName("CardMetricas")
        card.setStyleSheet(f"""
            #CardMetricas {{
                background-color: {CARD};
                border: 1px solid {BORDE};
                border-radius: 8px;
            }}
        """)
        card_lay = QVBoxLayout(card)
        card_lay.setContentsMargins(18, 16, 18, 16)
        card_lay.setSpacing(12)

        nom_tarea = (tarea or {}).get("nombre", f"Tarea {num_tarea}")
        lbl_info_tarea = QLabel(
            f"<span style='color: {TEXTO_TER}; font-size: 11px; font-weight: 700;'>TAREA {num_tarea} DE {total_tareas}</span><br>"
            f"<b style='font-size: 14px; color: {TEXTO};'>{nom_tarea}</b>"
        )
        lbl_info_tarea.setWordWrap(True)
        card_lay.addWidget(lbl_info_tarea)

        # Línea divisoria suave
        linea = QFrame()
        linea.setFrameShape(QFrame.Shape.HLine)
        linea.setStyleSheet(f"border: none; border-top: 1px solid {BORDE}; max-height: 1px;")
        card_lay.addWidget(linea)

        # Fila de métricas
        fila_met = QHBoxLayout()
        fila_met.setSpacing(12)

        lbl_mt_real = QLabel(
            f"<span style='color: {TEXTO_TER}; font-size: 11px; font-weight: 700;'>TIEMPO REAL (MT)</span><br>"
            f"<b style='font-size: 16px; color: {PRIMARIO};'>{mt_real:.0f} ms</b>"
        )
        fila_met.addWidget(lbl_mt_real)

        lbl_mt_teo = QLabel(
            f"<span style='color: {TEXTO_TER}; font-size: 11px; font-weight: 700;'>TEÓRICO (FITTS)</span><br>"
            f"<b style='font-size: 16px; color: {TEXTO_SEC};'>{mt_teorico:.0f} ms</b>"
        )
        fila_met.addWidget(lbl_mt_teo)

        texto_clics = f"{clics} clic" if clics == 1 else f"{clics} clics"
        color_clic = EXITO if clics == 1 else ADVERTENCIA
        lbl_clics = QLabel(
            f"<span style='color: {TEXTO_TER}; font-size: 11px; font-weight: 700;'>CLICS ACUMULADOS</span><br>"
            f"<b style='font-size: 16px; color: {color_clic};'>{texto_clics}</b>"
        )
        fila_met.addWidget(lbl_clics)

        card_lay.addLayout(fila_met)
        lay.addWidget(card)

        lay.addStretch()

        # Botones de Acción (estrictamente primario y secundario del tema)
        fila_btn = QHBoxLayout()
        fila_btn.setSpacing(12)

        btn_repetir = QPushButton("Repetir Tarea")
        btn_repetir.setIcon(qta.icon("fa5s.redo", color=TEXTO))
        btn_repetir.setIconSize(QSize(14, 14))
        btn_repetir.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        btn_repetir.setStyleSheet(qss_btn_secundario())
        btn_repetir.clicked.connect(self._on_repetir)
        fila_btn.addWidget(btn_repetir)

        btn_continuar = QPushButton("Aprobar y Continuar")
        btn_continuar.setIcon(qta.icon("fa5s.check", color="#FFFFFF"))
        btn_continuar.setIconSize(QSize(14, 14))
        btn_continuar.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        btn_continuar.setStyleSheet(qss_btn_primario())
        btn_continuar.clicked.connect(self._on_continuar)
        fila_btn.addWidget(btn_continuar)

        lay.addLayout(fila_btn)

    def _on_continuar(self):
        self.accion = "continuar"
        self.accept()

    def _on_repetir(self):
        self.accion = "repetir"
        self.accept()


class DialogoEsperaValidacionTester(QDialog):
    """
    Diálogo modal informativo para el Usuario evaluado.
    Se muestra mientras el tester remoto valida la información y decide el flujo.
    """
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Validación en curso")
        self.setFixedSize(440, 240)
        self.setModal(True)
        # Prevenir cierre accidental con botones de control del sistema
        self.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.CustomizeWindowHint | Qt.WindowType.WindowTitleHint)
        self.setStyleSheet(f"""
            QDialog {{
                background-color: {FONDO};
                border: 1px solid {BORDE};
                border-radius: 12px;
            }}
        """)
        self._build_ui()

    def _build_ui(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(32, 28, 32, 28)
        lay.setSpacing(16)
        lay.setAlignment(Qt.AlignmentFlag.AlignCenter)

        # Icono central de espera
        lbl_icon = QLabel()
        lbl_icon.setPixmap(qta.icon("fa5s.hourglass-half", color=PRIMARIO).pixmap(36, 36))
        lbl_icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(lbl_icon)

        # Título del modal
        lbl_tit = QLabel("Validando Información")
        lbl_tit.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_tit.setStyleSheet(f"""
            QLabel {{
                font-size: 18px;
                font-weight: 800;
                color: {TEXTO};
            }}
        """)
        lay.addWidget(lbl_tit)

        # Mensaje claro y cordial para el usuario
        lbl_msg = QLabel("El evaluador está validando la información de la tarea.<br>Por favor, espere un momento...")
        lbl_msg.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_msg.setWordWrap(True)
        lbl_msg.setStyleSheet(f"""
            QLabel {{
                font-size: 13px;
                color: {TEXTO_SEC};
                line-height: 1.4;
            }}
        """)
        lay.addWidget(lbl_msg)

        # Barra de progreso indeterminada elegante
        pbar = QProgressBar()
        pbar.setRange(0, 0)
        pbar.setFixedHeight(4)
        pbar.setTextVisible(False)
        pbar.setStyleSheet(f"""
            QProgressBar {{
                background-color: {CARD};
                border: none;
                border-radius: 2px;
            }}
            QProgressBar::chunk {{
                background-color: {PRIMARIO};
                border-radius: 2px;
            }}
        """)
        lay.addWidget(pbar)

    def keyPressEvent(self, event):
        # Evitar que el usuario cierre el diálogo con ESC mientras espera al evaluador
        if event.key() == Qt.Key.Key_Escape:
            event.ignore()
        else:
            super().keyPressEvent(event)


