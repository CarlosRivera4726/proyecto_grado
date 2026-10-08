"""
view/fitts_web_tester_view.py — Vista del Módulo Tester Web (Navegador Embebido)
=============================================================================
Provee la interfaz visual para que el Tester navegue en páginas web reales,
inspeccione el código/DOM, marque elementos objetivo mediante el inspector
visual o código, defina el punto de partida y cree tareas de la Ley de Fitts.
"""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QFrame, QSplitter, QListWidget, QListWidgetItem,
    QSizePolicy, QDialog, QMessageBox, QTableWidget, QTableWidgetItem,
    QHeaderView, QAbstractItemView, QGraphicsDropShadowEffect, QGridLayout
)
from PyQt6.QtCore import Qt, QUrl, pyqtSignal, QSize
from PyQt6.QtGui import QCursor, QFont, QColor
from PyQt6.QtWebEngineWidgets import QWebEngineView
import qtawesome as qta

import view.fitts_toast as fitts_toast
from view.fitts_icono import icono_fitts
from model.fitts_validadores import primer_termino
from config.theme import (
    C, ESTILO_APP, PRIMARIO, PRIMARIO_HOVER, FONDO, CARD, BORDE,
    BORDE_FUERTE, BORDE_BOTON, TEXTO, TEXTO_SEC, TEXTO_TER, EXITO, ERROR, ADVERTENCIA, FUENTE,
    qss_card, qss_btn_primario, qss_btn_secundario, qss_btn_activo, qss_titulo, qss_subtitulo
)


class TarjetaMetrica(QFrame):
    """Tarjeta compacta que muestra una métrica calculada de la Ley de Fitts."""
    def __init__(self, titulo, unidad, color_val, parent=None):
        super().__init__(parent)
        self._color = color_val
        self.setStyleSheet(qss_card(10))
        lay = QHBoxLayout(self)
        lay.setContentsMargins(14, 4, 12, 4)
        lay.setSpacing(8)

        lbl_t = QLabel(titulo.upper())
        lbl_t.setWordWrap(True)
        lbl_t.setStyleSheet(
            f"color:{C['texto_sec']};font-size:8px;font-weight:700;"
            f"letter-spacing:0.6px;font-family:'Inter';"
            f"border:none;"
        )

        self.lbl_v = QLabel("—")
        self.lbl_v.setStyleSheet(
            f"color:{color_val};font-size:20px;font-weight:700;"
            f"font-family:'Inter';border:none;"
        )
        self.lbl_v.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Preferred)

        lbl_u = QLabel(unidad)
        lbl_u.setStyleSheet(
            f"color:{C['texto_ter']};font-size:10px;"
            f"font-family:'Inter';border:none;"
        )
        lbl_u.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Preferred)

        lay.addWidget(lbl_t, alignment=Qt.AlignmentFlag.AlignVCenter)
        lay.addStretch()
        lay.addWidget(self.lbl_v, alignment=Qt.AlignmentFlag.AlignBaseline)
        lay.addWidget(lbl_u, alignment=Qt.AlignmentFlag.AlignBaseline)

    def set(self, v):
        self.lbl_v.setText(str(v))

    def reset(self):
        self.lbl_v.setText("—")
        self.lbl_v.setStyleSheet(
            f"color:{self._color};font-size:20px;font-weight:700;"
            f"font-family:'Inter';border:none;"
        )


class FittsWebTesterView(QWidget):
    """
    Vista principal del Tester para pruebas en páginas web.
    Integra QWebEngineView con panel lateral de configuración de tareas.
    """
    # Señales para comunicación con el ViewModel
    solicitar_navegacion = pyqtSignal(str)
    solicitar_marcar_objetivo = pyqtSignal()
    solicitar_marcar_inicio = pyqtSignal()
    solicitar_limpiar = pyqtSignal()
    solicitar_anadir_tarea = pyqtSignal()
    solicitar_guardar_mongo = pyqtSignal()
    solicitar_exportar_json = pyqtSignal()
    solicitar_cargar_conjunto = pyqtSignal()
    solicitar_eliminar_tarea = pyqtSignal(int)
    solicitar_editar_tarea = pyqtSignal(int)
    solicitar_exportar_y_guardar = pyqtSignal()
    solicitar_ver_resultados = pyqtSignal()
    solicitar_panel_super_tester = pyqtSignal()
    solicitar_volver = pyqtSignal()
    solicitar_menu_inicio = pyqtSignal()
    solicitar_supervisar_en_vivo = pyqtSignal()
    solicitar_recargar_pagina = pyqtSignal()
    solicitar_cambio_url_principal = pyqtSignal(str)
    solicitar_navegar_url_principal = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("root_web_tester")
        self.setStyleSheet(ESTILO_APP)
        self._build_ui()

    def _build_ui(self):
        root_lay = QVBoxLayout(self)
        root_lay.setContentsMargins(0, 0, 0, 0)
        root_lay.setSpacing(0)

        # Barra superior (ancho completo)
        self.barra_superior = self._crear_barra_superior()
        root_lay.addWidget(self.barra_superior)

        # Contenedor Izquierdo (Navegador + overlay flotante de recarga)
        col_izq = QWidget()
        col_izq_lay = QGridLayout(col_izq)
        col_izq_lay.setContentsMargins(0, 0, 0, 0)
        col_izq_lay.setSpacing(0)

        # Vista del Navegador
        self.web_view = QWebEngineView()
        self.web_view.setUrl(QUrl("about:blank"))
        col_izq_lay.addWidget(self.web_view, 0, 0)

        # Botón "Recargar página" flotante: esquina inferior izquierda
        self.panel_recargar = self._crear_panel_recargar()
        col_izq_lay.addWidget(self.panel_recargar, 0, 0,
                              Qt.AlignmentFlag.AlignBottom | Qt.AlignmentFlag.AlignLeft)

        # Contenedor Central Dividido (Columna Izq vs Panel Der)
        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setHandleWidth(2)
        splitter.setStyleSheet(f"""
            QSplitter::handle {{
                background-color: {BORDE};
            }}
        """)

        splitter.addWidget(col_izq)

        # Panel Lateral de Configuración de Tareas
        self.panel_lateral = self._crear_panel_lateral()
        splitter.addWidget(self.panel_lateral)

        # Proporción inicial
        splitter.setSizes([900, 420])
        root_lay.addWidget(splitter, 1)

    def _crear_barra_superior(self) -> QWidget:
        barra = QFrame()
        barra.setObjectName("barra_tester")
        barra.setFixedHeight(75)
        barra.setStyleSheet(f"""
            QFrame#barra_tester {{
                background-color: {C['fondo_panel']};
                border-bottom: 1px solid {BORDE};
            }}
        """)
        lay = QHBoxLayout(barra)
        lay.setContentsMargins(16, 12, 16, 12)
        lay.setSpacing(10)

        lbl_logo = QLabel()
        lbl_logo.setPixmap(icono_fitts().pixmap(44, 44))
        lbl_logo.setStyleSheet("padding-right: 12px;")
        lay.addWidget(lbl_logo)

        # Botón para abrir el menú de inicio (Registrar o Importar prueba)
        self.btn_menu_inicio = QPushButton(" Registrar o Importar Prueba")
        self.btn_menu_inicio.setIcon(qta.icon("fa5s.folder-open", color=TEXTO))
        self.btn_menu_inicio.setIconSize(QSize(14, 14))
        self.btn_menu_inicio.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_menu_inicio.setStyleSheet(qss_btn_secundario())
        self.btn_menu_inicio.setToolTip("Abrir menú para registrar una nueva prueba o importar un conjunto")
        self.btn_menu_inicio.clicked.connect(self.solicitar_menu_inicio.emit)
        lay.addWidget(self.btn_menu_inicio)

        self.sep_herramientas = QFrame()
        self.sep_herramientas.setFixedWidth(1)
        self.sep_herramientas.setFixedHeight(30)
        self.sep_herramientas.setStyleSheet(f"background:{BORDE}; border:none;")
        lay.addWidget(self.sep_herramientas)

        # Herramientas principales (Definir objetivo y Posición inicial)
        self.herramientas_w = QWidget()
        herramientas_lay = QHBoxLayout(self.herramientas_w)
        herramientas_lay.setContentsMargins(0, 0, 0, 0)
        herramientas_lay.setSpacing(8)

        self.btn_marcar_obj = QPushButton("Definir objetivo")
        self.btn_marcar_obj.setToolTip("Haz clic y luego selecciona cualquier elemento en la página web")
        self.btn_marcar_obj.setStyleSheet(qss_btn_primario())
        self.btn_marcar_obj.clicked.connect(self.solicitar_marcar_objetivo.emit)
        herramientas_lay.addWidget(self.btn_marcar_obj)

        flecha = QLabel()
        flecha.setPixmap(
            qta.icon("fa5s.arrow-right", color=C["texto_ter"]).pixmap(18, 18)
        )
        herramientas_lay.addWidget(flecha, alignment=Qt.AlignmentFlag.AlignVCenter)

        self.btn_marcar_inicio = QPushButton("Posición inicial")
        self.btn_marcar_inicio.setToolTip("Haz clic en la página donde debe iniciar el cursor")
        self.btn_marcar_inicio.setStyleSheet(qss_btn_primario())
        self.btn_marcar_inicio.clicked.connect(self.solicitar_marcar_inicio.emit)
        herramientas_lay.addWidget(self.btn_marcar_inicio)

        lay.addWidget(self.herramientas_w)
        lay.addStretch()

        # Botón para Supervisar Sesión de Usuario en Vivo
        self.btn_supervisar = QPushButton(" Supervisar en Vivo")
        self.btn_supervisar.setIcon(qta.icon("fa5s.broadcast-tower", color=TEXTO))
        self.btn_supervisar.setIconSize(QSize(14, 14))
        self.btn_supervisar.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_supervisar.setStyleSheet(qss_btn_secundario())
        self.btn_supervisar.setToolTip("Supervisar y aprobar tareas en tiempo real de usuarios ejecutando pruebas")
        self.btn_supervisar.clicked.connect(self.solicitar_supervisar_en_vivo.emit)
        lay.addWidget(self.btn_supervisar)

        # Botones secundarios: resultados y panel administrativo
        self.btn_ver_resultados = QPushButton("Resultados de usuarios")
        self.btn_ver_resultados.setStyleSheet(qss_btn_secundario())
        self.btn_ver_resultados.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_ver_resultados.setToolTip("Ver y exportar las pruebas y métricas realizadas por los usuarios en MongoDB")
        self.btn_ver_resultados.clicked.connect(self.solicitar_ver_resultados.emit)
        lay.addWidget(self.btn_ver_resultados)

        # Botón al panel administrativo (solo visible para super_tester)
        self.btn_panel_super_tester = QPushButton("Panel Super Tester")
        self.btn_panel_super_tester.setStyleSheet(qss_btn_secundario())
        self.btn_panel_super_tester.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_panel_super_tester.setToolTip("Abrir panel de administración de testers y supervisión general")
        self.btn_panel_super_tester.clicked.connect(self.solicitar_panel_super_tester.emit)
        self.btn_panel_super_tester.hide()
        lay.addWidget(self.btn_panel_super_tester)

        # Separador vertical fino antes del bloque de perfil
        sep_perfil = QFrame()
        sep_perfil.setFixedWidth(1)
        sep_perfil.setFixedHeight(34)
        sep_perfil.setStyleSheet(f"background:{BORDE}; border:none;")
        lay.addWidget(sep_perfil)

        # Bloque de perfil estático (nombre + rol, sin fondo ni cursor)
        perfil_w = QWidget()
        perfil_lay = QVBoxLayout(perfil_w)
        perfil_lay.setContentsMargins(0, 0, 0, 0)
        perfil_lay.setSpacing(0)

        self.lbl_perfil_nombre = QLabel("Tester")
        self.lbl_perfil_nombre.setStyleSheet(
            f"color:{TEXTO};font-size:12px;font-weight:700;font-family:'Inter';"
        )
        self.lbl_perfil_nombre.setAlignment(Qt.AlignmentFlag.AlignRight)
        perfil_lay.addWidget(self.lbl_perfil_nombre)

        self.lbl_perfil_rol = QLabel("TESTER")
        self.lbl_perfil_rol.setStyleSheet(
            f"color:{PRIMARIO};font-size:10px;font-weight:700;"
            f"letter-spacing:1px;font-family:'Inter';"
        )
        self.lbl_perfil_rol.setAlignment(Qt.AlignmentFlag.AlignRight)
        perfil_lay.addWidget(self.lbl_perfil_rol)

        lay.addWidget(perfil_w)

        # Herramientas de definición visibles por defecto
        self.mostrar_herramientas_definicion(True)

        return barra

    def _crear_panel_recargar(self) -> QWidget:
        """Panel flotante "Recargar página": esquina inferior izquierda sobre
        el navegador, mismo lenguaje visual que la barra flotante del usuario
        (tarjeta CARD/BORDE redondeada + sombra suave)."""
        container = QWidget()
        container.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        container.setStyleSheet("background: transparent;")

        lay_container = QVBoxLayout(container)
        lay_container.setContentsMargins(20, 0, 0, 24)

        # Panel ceñido al botón: mismo tamaño y borde que "Recargar página"
        # (mismas constantes visuales que qss_btn_secundario, sin padding extra).
        panel = QFrame()
        panel.setStyleSheet(f"""
            QFrame {{
                background-color: {CARD};
                border: 3px solid {BORDE_BOTON};
                border-radius: 8px;
            }}
        """)

        shadow = QGraphicsDropShadowEffect()
        shadow.setBlurRadius(15)
        shadow.setOffset(0, 4)
        shadow.setColor(QColor(0, 0, 0, 40))
        panel.setGraphicsEffect(shadow)

        lay = QHBoxLayout(panel)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)

        # Botón Recargar página (equivalente al del usuario)
        self.btn_recargar = QPushButton(" Recargar Página")
        self.btn_recargar.setIcon(qta.icon("fa5s.sync-alt", color=TEXTO))
        self.btn_recargar.setIconSize(QSize(14, 14))
        self.btn_recargar.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_recargar.setStyleSheet(qss_btn_secundario())
        self.btn_recargar.setToolTip("Recargar la página actual del navegador")
        self.btn_recargar.clicked.connect(self.solicitar_recargar_pagina.emit)
        lay.addWidget(self.btn_recargar)

        lay_container.addWidget(panel)
        return container

    def mostrar_herramientas_definicion(self, visible: bool):
        """Oculta o muestra los botones de definir objetivo y posición inicial."""
        self.herramientas_w.setVisible(visible)
        self.sep_herramientas.setVisible(visible)

    def configurar_sesion_tester(self, datos_tester: dict = None):
        """Actualiza el bloque de perfil (nombre + rol) y la visibilidad
        del panel de Super Tester según el rol autenticado."""
        datos = datos_tester or {}
        usuario = datos.get("usuario", "Tester")
        nombre = datos.get("nombre") or usuario
        rol = datos.get("rol", "tester")
        es_super = (rol == "super_tester")

        self.lbl_perfil_nombre.setText(primer_termino(nombre))
        self.lbl_perfil_rol.setText("SUPER TESTER" if es_super else "TESTER")

        if es_super:
            self.btn_panel_super_tester.show()
        else:
            self.btn_panel_super_tester.hide()

    def _crear_panel_lateral(self) -> QWidget:
        panel = QFrame()
        panel.setObjectName("panel_lateral")
        panel.setFixedWidth(460)
        panel.setStyleSheet(f"""
            QFrame#panel_lateral {{
                background-color: {FONDO};
                border-left: 1px solid {BORDE};
            }}
        """)
        lay = QVBoxLayout(panel)
        lay.setContentsMargins(14, 12, 14, 12)
        lay.setSpacing(10)

        # Título del panel
        lbl_titulo = QLabel("Métricas Calculadas")
        lbl_titulo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_titulo.setStyleSheet(f"font-size: 15px; font-weight: 800; color: {TEXTO};")
        lay.addWidget(lbl_titulo)

        grid_m = QWidget()
        gml = QHBoxLayout(grid_m)
        gml.setContentsMargins(0, 0, 0, 0)
        gml.setSpacing(8)
        col1 = QVBoxLayout(); col1.setSpacing(8)
        col2 = QVBoxLayout(); col2.setSpacing(8)

        self.m_A    = TarjetaMetrica("DISTANCIA A", "px",   C['linea_A'])
        self.m_Wmen = TarjetaMetrica("ANCHO W",     "px",   C['naranja'])
        self.m_ID   = TarjetaMetrica("INDICE ID",   "bits",    C['azul'])
        self.m_MT   = TarjetaMetrica("TIEMPO DE MOVIMIENTO", "ms", C['verde'])

        col1.addWidget(self.m_A)
        col1.addWidget(self.m_ID)
        col2.addWidget(self.m_Wmen)
        col2.addWidget(self.m_MT)
        gml.addLayout(col1)
        gml.addLayout(col2)
        lay.addWidget(grid_m)

        sep = QFrame()
        sep.setFixedHeight(1)
        sep.setStyleSheet(f"background:{C['borde']}; border:none;")
        lay.addWidget(sep)

        # Configuración del Conjunto: URL Principal
        lbl_conjunto_url = QLabel("URL PRINCIPAL DE LA PRUEBA")
        lbl_conjunto_url.setStyleSheet(f"font-size:10px;color:{C['texto_sec']};font-family:'Inter';font-weight:700;letter-spacing:0.8px;")
        lay.addWidget(lbl_conjunto_url)

        fila_url_princ = QHBoxLayout()
        fila_url_princ.setContentsMargins(0, 0, 0, 0)
        fila_url_princ.setSpacing(6)

        self.inp_url_principal = QLineEdit()
        self.inp_url_principal.setPlaceholderText("Ej: https://ejemplo.com")
        self.inp_url_principal.setToolTip("URL de la página principal donde inicia la prueba (editable)")
        self.inp_url_principal.textChanged.connect(self.solicitar_cambio_url_principal.emit)
        self.inp_url_principal.returnPressed.connect(self.solicitar_navegar_url_principal.emit)
        fila_url_princ.addWidget(self.inp_url_principal, 1)

        self.btn_ir_url_principal = QPushButton()
        self.btn_ir_url_principal.setIcon(qta.icon("fa5s.globe", color=TEXTO))
        self.btn_ir_url_principal.setIconSize(QSize(13, 13))
        self.btn_ir_url_principal.setToolTip("Navegar a la URL principal")
        self.btn_ir_url_principal.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_ir_url_principal.setStyleSheet(qss_btn_secundario())
        self.btn_ir_url_principal.setFixedWidth(36)
        self.btn_ir_url_principal.clicked.connect(self.solicitar_navegar_url_principal.emit)
        fila_url_princ.addWidget(self.btn_ir_url_principal)

        lay.addLayout(fila_url_princ)

        sep2 = QFrame()
        sep2.setFixedHeight(1)
        sep2.setStyleSheet(f"background:{C['borde']}; border:none;")
        lay.addWidget(sep2)

        lbl_nombre = QLabel("NOMBRE DE LA TAREA ACTUAL")
        lbl_nombre.setStyleSheet(f"font-size:10px;color:{C['texto_sec']};font-family:'Inter';font-weight:700;letter-spacing:0.8px;")
        lay.addWidget(lbl_nombre)

        self.inp_tarea_nom = QLineEdit()
        self.inp_tarea_nom.setPlaceholderText("Ej: Botón Guardar - pantalla principal")
        lay.addWidget(self.inp_tarea_nom)

        lbl_url_obj = QLabel("URL OBJETIVO DE LA TAREA")
        lbl_url_obj.setStyleSheet(f"font-size:10px;color:{C['texto_sec']};font-family:'Inter';font-weight:700;letter-spacing:0.8px;")
        lay.addWidget(lbl_url_obj)

        self.inp_tarea_url_obj = QLineEdit()
        self.inp_tarea_url_obj.setPlaceholderText("Ej: https://ejemplo.com/contacto")
        lay.addWidget(self.inp_tarea_url_obj)

        self.btn_anadir_tarea = QPushButton(" Añadir Tarea al Conjunto")
        self.btn_anadir_tarea.setIcon(qta.icon("fa5s.plus", color=TEXTO))
        self.btn_anadir_tarea.setIconSize(QSize(14, 14))
        self.btn_anadir_tarea.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_anadir_tarea.setStyleSheet(qss_btn_secundario())
        self.btn_anadir_tarea.clicked.connect(self.solicitar_anadir_tarea.emit)
        lay.addWidget(self.btn_anadir_tarea)

        # Tarjeta 4: Lista de Tareas Creadas en este Conjunto
        from PyQt6.QtWidgets import QScrollArea
        from config.theme import qss_btn_mini
        self.caja_tareas = QFrame()
        self.caja_tareas.setStyleSheet(
            f"QFrame{{background:{CARD};border:none;border-radius:8px;}}"
        )
        caja_lay = QVBoxLayout(self.caja_tareas)
        caja_lay.setContentsMargins(10, 10, 10, 10)
        caja_lay.setSpacing(8)

        lbl_tabla = QLabel("TAREAS CONFIGURADAS")
        lbl_tabla.setObjectName("header")
        lbl_tabla.setAlignment(Qt.AlignmentFlag.AlignCenter)
        caja_lay.addWidget(lbl_tabla)

        scroll_tareas = QScrollArea()
        scroll_tareas.setWidgetResizable(True)
        scroll_tareas.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll_tareas.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        scroll_tareas.setStyleSheet(f"""
            QScrollArea {{ border: none; background: transparent; }}
            QScrollBar:vertical {{
                background: {C['fondo_panel']}; width: 6px; border-radius: 3px;
            }}
            QScrollBar::handle:vertical {{
                background: {C['borde_fuerte']}; border-radius: 3px; min-height: 40px;
            }}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
        """)

        self.lista_tareas_w = QWidget()
        self.lista_tareas_lay = QVBoxLayout(self.lista_tareas_w)
        self.lista_tareas_lay.setContentsMargins(0, 0, 0, 0)
        self.lista_tareas_lay.setSpacing(8)
        scroll_tareas.setWidget(self.lista_tareas_w)
        caja_lay.addWidget(scroll_tareas, 1)

        lay.addWidget(self.caja_tareas, 1)

        # Zona inferior fija de acciones: siempre visible al fondo del panel
        zona_fija = QFrame()
        zona_fija.setObjectName("zona_acciones_fija")
        zona_fija.setStyleSheet(
            f"QFrame#zona_acciones_fija {{"
            f"background:{CARD};"
            f"border-top:1px solid {BORDE};"
            f"border-left:none;border-right:none;border-bottom:none;"
            f"border-radius:0px;"
            f"}}"
        )
        sombra_zona = QGraphicsDropShadowEffect(zona_fija)
        sombra_zona.setBlurRadius(14)
        sombra_zona.setOffset(0, -2)
        sombra_zona.setColor(QColor(0, 0, 0, 30))
        zona_fija.setGraphicsEffect(sombra_zona)

        zona_lay = QVBoxLayout(zona_fija)
        zona_lay.setContentsMargins(12, 10, 12, 12)
        zona_lay.setSpacing(8)

        self.btn_exportar = QPushButton("Exportar a JSON y guardar")
        self.btn_exportar.setStyleSheet(qss_btn_primario())
        self.btn_exportar.clicked.connect(self.solicitar_exportar_y_guardar.emit)
        zona_lay.addWidget(self.btn_exportar)

        self.btn_volver = QPushButton()
        self.btn_volver.setStyleSheet(qss_btn_secundario())
        self.btn_volver.clicked.connect(self.solicitar_volver.emit)

        lay_volver = QHBoxLayout(self.btn_volver)
        lay_volver.setContentsMargins(0, 0, 0, 0)
        lay_volver.setSpacing(8)
        lay_volver.setAlignment(Qt.AlignmentFlag.AlignCenter)

        ico_volver = QLabel()
        ico_volver.setPixmap(qta.icon("fa5s.arrow-left", color=TEXTO).pixmap(16, 16))
        ico_volver.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        ico_volver.setStyleSheet("background: transparent; border: none;")

        lbl_volver = QLabel("Volver al inicio")
        lbl_volver.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        lbl_volver.setStyleSheet(
            f"background: transparent; border: none; color: {TEXTO}; "
            f"font-size: 13px; font-weight: 700; font-family: {FUENTE};"
        )

        lay_volver.addWidget(ico_volver)
        lay_volver.addWidget(lbl_volver)
        zona_lay.addWidget(self.btn_volver)

        lay.addWidget(zona_fija)

        return panel

    def _on_ir_url(self):
        pass

    # Actualizadores de interfaz llamados por el ViewModel
    def actualizar_metricas_fitts(self, a: float, w: float, id_val: float, mt: float):
        self.m_A.set(f"{a:.1f}")
        self.m_Wmen.set(f"{w:.1f}")
        self.m_ID.set(f"{id_val:.2f}")
        self.m_MT.set(f"{mt:.1f}")

    def actualizar_url_principal(self, url: str):
        if hasattr(self, "inp_url_principal"):
            self.inp_url_principal.blockSignals(True)
            self.inp_url_principal.setText(url or "")
            self.inp_url_principal.blockSignals(False)

    def limpiar_formulario_tarea(self):
        self.inp_tarea_nom.clear()
        if hasattr(self, "inp_tarea_url_obj"):
            self.inp_tarea_url_obj.clear()
        self.m_A.reset()
        self.m_Wmen.reset()
        self.m_ID.reset()
        self.m_MT.reset()

    def refrescar_lista_tareas(self, tareas: list):
        from config.theme import qss_btn_mini
        lay = self.lista_tareas_lay
        while lay.count():
            item = lay.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()

        if not tareas:
            vacio = QLabel("Sin tareas configuradas")
            vacio.setStyleSheet(f"color:{C['texto_ter']};font-size:11px;font-family:'Inter';")
            vacio.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lay.addWidget(vacio)
            return

        for i, t in enumerate(tareas):
            tarj = QFrame()
            tarj.setObjectName("tarjeta_tarea")
            tarj.setStyleSheet(
                f"QFrame#tarjeta_tarea {{ background:{CARD}; border:none; border-radius:6px; }}"
            )
            h = QHBoxLayout(tarj)
            h.setContentsMargins(10, 6, 6, 6)
            h.setSpacing(6)

            col_info = QVBoxLayout()
            col_info.setContentsMargins(0, 0, 0, 0)
            col_info.setSpacing(2)

            lbl = QLabel(t.get("nombre", f"Tarea {i+1}"))
            lbl.setStyleSheet(
                f"color:{C['texto']}; font-size:12px; font-weight:600; font-family:'Inter'; background:transparent; border:none;"
            )
            col_info.addWidget(lbl)

            url_obj = t.get("url_objetivo") or t.get("url", "")
            if url_obj:
                lbl_u = QLabel(url_obj)
                lbl_u.setStyleSheet(
                    f"color:{C['texto_sec']}; font-size:10px; font-family:'Inter'; background:transparent; border:none;"
                )
                col_info.addWidget(lbl_u)

            h.addLayout(col_info)
            h.addStretch()

            btn_ed = QPushButton()
            btn_ed.setIcon(qta.icon("fa5s.pen", color="#FFFFFF"))
            btn_ed.setIconSize(QSize(12, 12))
            btn_ed.setToolTip("Editar tarea")
            btn_ed.setStyleSheet(qss_btn_mini(C['azul'], C['azul_h']))
            btn_ed.clicked.connect(lambda _=False, idx=i: self.solicitar_editar_tarea.emit(idx))
            h.addWidget(btn_ed)

            btn_del = QPushButton()
            btn_del.setIcon(qta.icon("fa5s.times", color="#FFFFFF"))
            btn_del.setIconSize(QSize(12, 12))
            btn_del.setToolTip("Eliminar tarea")
            btn_del.setStyleSheet(qss_btn_mini(C['rojo'], C['rojo']))
            btn_del.clicked.connect(lambda _=False, idx=i: self.solicitar_eliminar_tarea.emit(idx))
            h.addWidget(btn_del)

            lay.addWidget(tarj)
        lay.addStretch(1)


class DialogoSeleccionSupervisionEnVivo(QDialog):
    """Listado de usuarios cuya prueba está en vivo (desde que terminaron el
    registro hasta que finaliza del todo la evaluación). El tester elige a
    quién supervisar de forma clara e intuitiva."""

    def __init__(self, sesiones: list, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Supervisar en Vivo")
        self.setModal(True)
        self.setMinimumWidth(520)
        self.sesion_seleccionada = None

        lay = QVBoxLayout(self)
        lay.setContentsMargins(22, 18, 22, 18)
        lay.setSpacing(14)

        lbl_titulo = QLabel("USUARIOS REALIZANDO UNA PRUEBA AHORA")
        lbl_titulo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_titulo.setStyleSheet(qss_titulo())
        lay.addWidget(lbl_titulo)

        lbl_sub = QLabel("Selecciona el usuario y presiona Supervisar")
        lbl_sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_sub.setStyleSheet(qss_subtitulo())
        lay.addWidget(lbl_sub)

        self.lista = QListWidget()
        self.lista.setStyleSheet(f"""
            QListWidget {{
                background-color: {FONDO};
                border: 1px solid {BORDE};
                border-radius: 10px;
                padding: 6px;
                font-family: 'Inter';
                font-size: 13px;
                color: {TEXTO};
            }}
            QListWidget::item {{
                padding: 10px 12px;
                border-radius: 6px;
                margin: 2px 0;
            }}
            QListWidget::item:hover {{ background-color: {CARD}; }}
            QListWidget::item:selected {{
                background-color: {PRIMARIO};
                color: #FFFFFF;
            }}
        """)
        self.lista.itemDoubleClicked.connect(self._aceptar)
        lay.addWidget(self.lista, 1)

        for s in sesiones:
            nombre = s.get("usuario") or "Usuario Web"
            conjunto = s.get("conjunto_nombre") or s.get("conjunto") or "Prueba Fitts"
            estado_bruto = s.get("estado") or "en_curso"
            estado_lbl = {
                "en_curso": "EN CURSO",
                "esperando_aprobacion": "ESPERANDO APROBACIÓN",
                "completada": "COMPLETADA",
            }.get(estado_bruto, str(estado_bruto).upper())
            sid = str(s.get("sesion_id") or s.get("_id", ""))
            item = QListWidgetItem(f"{nombre}   •   {conjunto}   •   {estado_lbl}")
            item.setData(Qt.ItemDataRole.UserRole, sid)
            self.lista.addItem(item)

        row = QHBoxLayout()
        row.setSpacing(10)
        btn_cancelar = QPushButton(" Cancelar")
        btn_cancelar.setIcon(qta.icon("fa5s.times", color=TEXTO))
        btn_cancelar.setIconSize(QSize(14, 14))
        btn_cancelar.setStyleSheet(qss_btn_secundario())
        btn_cancelar.clicked.connect(self.reject)
        row.addWidget(btn_cancelar)

        btn_supervisar = QPushButton(" Supervisar")
        btn_supervisar.setIcon(qta.icon("fa5s.satellite-dish", color="#FFFFFF"))
        btn_supervisar.setIconSize(QSize(14, 14))
        btn_supervisar.setStyleSheet(qss_btn_primario())
        btn_supervisar.clicked.connect(self._aceptar)
        row.addStretch(1)
        row.addWidget(btn_supervisar)
        lay.addLayout(row)

        if self.lista.count():
            self.lista.setCurrentRow(0)

    def _aceptar(self):
        item = self.lista.currentItem()
        if item is None:
            return
        self.sesion_seleccionada = item.data(Qt.ItemDataRole.UserRole)
        self.accept()
