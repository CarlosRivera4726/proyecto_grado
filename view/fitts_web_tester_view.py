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
    QHeaderView, QAbstractItemView
)
from PyQt6.QtCore import Qt, QUrl, pyqtSignal, QSize
from PyQt6.QtGui import QCursor, QFont, QColor
from PyQt6.QtWebEngineWidgets import QWebEngineView

import view.fitts_toast as fitts_toast
from view.fitts_icono import icono_fitts, icono_volver, icono_avanzar
from config.theme import (
    C, ESTILO_APP, PRIMARIO, PRIMARIO_HOVER, FONDO, CARD, BORDE,
    BORDE_FUERTE, TEXTO, TEXTO_SEC, TEXTO_TER, EXITO, ERROR, ADVERTENCIA,
    qss_card, qss_btn_primario, qss_btn_secundario, qss_btn_activo, qss_titulo, qss_subtitulo
)


class TarjetaMetrica(QFrame):
    """Tarjeta individual que muestra una métrica calculada de la Ley de Fitts."""
    def __init__(self, titulo, unidad, color_val, parent=None):
        super().__init__(parent)
        self._color = color_val
        self.setStyleSheet(qss_card(10))
        self.setFixedHeight(78)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 8, 12, 8)
        lay.setSpacing(2)

        lbl_t = QLabel(titulo.upper())
        lbl_t.setStyleSheet(
            f"color:{C['texto_sec']};font-size:9px;font-weight:700;"
            f"letter-spacing:1.2px;font-family:'Inter';"
            f"border:none;"
        )

        self.lbl_v = QLabel("—")
        self.lbl_v.setStyleSheet(
            f"color:{color_val};font-size:20px;font-weight:700;"
            f"font-family:'Inter';border:none;"
        )

        lbl_u = QLabel(unidad)
        lbl_u.setStyleSheet(
            f"color:{C['texto_ter']};font-size:10px;"
            f"font-family:'Inter';border:none;"
        )

        lay.addWidget(lbl_t)
        lay.addWidget(self.lbl_v)
        lay.addWidget(lbl_u)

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
    solicitar_iniciar_prueba = pyqtSignal()
    solicitar_volver = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("root_web_tester")
        self.setStyleSheet(ESTILO_APP)
        self._build_ui()

    def _build_ui(self):
        root_lay = QHBoxLayout(self)
        root_lay.setContentsMargins(0, 0, 0, 0)
        root_lay.setSpacing(0)

        # Contenedor Izquierdo (Barra + Navegador)
        col_izq = QWidget()
        col_izq_lay = QVBoxLayout(col_izq)
        col_izq_lay.setContentsMargins(0, 0, 0, 0)
        col_izq_lay.setSpacing(0)

        # Barra superior
        self.barra_superior = self._crear_barra_superior()
        col_izq_lay.addWidget(self.barra_superior)

        # Vista del Navegador
        self.web_view = QWebEngineView()
        self.web_view.setUrl(QUrl("about:blank"))
        col_izq_lay.addWidget(self.web_view, 1)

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
                border-bottom: none;
            }}
        """)
        lay = QHBoxLayout(barra)
        lay.setContentsMargins(16, 12, 16, 12)
        lay.setSpacing(10)

        lbl_logo = QLabel()
        lbl_logo.setPixmap(icono_fitts().pixmap(44, 44))
        lbl_logo.setStyleSheet("padding-right: 20px;")
        lay.addWidget(lbl_logo)

        # Herramientas principales
        herramientas_w = QWidget()
        herramientas_lay = QHBoxLayout(herramientas_w)
        herramientas_lay.setContentsMargins(0, 0, 0, 0)
        herramientas_lay.setSpacing(8)

        self.btn_marcar_obj = QPushButton("Definir objetivo")
        self.btn_marcar_obj.setToolTip("Haz clic y luego selecciona cualquier elemento en la página web")
        self.btn_marcar_obj.setStyleSheet(qss_btn_primario())
        self.btn_marcar_obj.clicked.connect(self.solicitar_marcar_objetivo.emit)
        herramientas_lay.addWidget(self.btn_marcar_obj)

        flecha = QLabel("➔")
        flecha.setStyleSheet(f"color:{C['texto_ter']}; font-size:24px; font-weight:bold; margin: 0 10px;")
        herramientas_lay.addWidget(flecha)

        self.btn_marcar_inicio = QPushButton("Posición inicial")
        self.btn_marcar_inicio.setToolTip("Haz clic en la página donde debe iniciar el cursor")
        self.btn_marcar_inicio.setStyleSheet(qss_btn_primario())
        self.btn_marcar_inicio.clicked.connect(self.solicitar_marcar_inicio.emit)
        herramientas_lay.addWidget(self.btn_marcar_inicio)

        lay.addWidget(herramientas_w)
        lay.addStretch()

        # Botón para iniciar o importar prueba en cualquier momento
        self.btn_iniciar_prueba = QPushButton("📋 Iniciar / Cargar prueba")
        self.btn_iniciar_prueba.setStyleSheet(qss_btn_secundario())
        self.btn_iniciar_prueba.setToolTip("Registrar una nueva prueba web o importar un conjunto existente")
        self.btn_iniciar_prueba.clicked.connect(self.solicitar_iniciar_prueba.emit)
        lay.addWidget(self.btn_iniciar_prueba)

        self.btn_ver_resultados = QPushButton("Resultados de usuarios")
        self.btn_ver_resultados.setStyleSheet(qss_btn_secundario())
        self.btn_ver_resultados.setToolTip("Ver y exportar las pruebas y métricas realizadas por los usuarios en MongoDB")
        self.btn_ver_resultados.clicked.connect(self.solicitar_ver_resultados.emit)
        lay.addWidget(self.btn_ver_resultados)

        # Botón para el panel administrativo (solo visible para super_tester)
        self.btn_panel_super_tester = QPushButton("🛡️ Panel Super Tester")
        self.btn_panel_super_tester.setStyleSheet(f"""
            QPushButton {{
                background-color: {PRIMARIO};
                color: #FFFFFF;
                border: none;
                border-radius: 6px;
                padding: 8px 14px;
                font-family: 'Inter';
                font-size: 12px;
                font-weight: 800;
            }}
            QPushButton:hover {{
                background-color: {PRIMARIO_HOVER};
            }}
        """)
        self.btn_panel_super_tester.setToolTip("Abrir panel de administración de testers y supervisión general")
        self.btn_panel_super_tester.clicked.connect(self.solicitar_panel_super_tester.emit)
        self.btn_panel_super_tester.hide()
        lay.addWidget(self.btn_panel_super_tester)

        # Badge indicador de usuario/rol
        self.lbl_usuario_tester = QLabel("👤 Tester")
        self.lbl_usuario_tester.setStyleSheet(f"""
            QLabel {{
                background-color: {CARD};
                color: {TEXTO};
                border: 1px solid {BORDE};
                border-radius: 6px;
                padding: 6px 12px;
                font-family: 'Inter';
                font-size: 11px;
                font-weight: 700;
            }}
        """)
        lay.addWidget(self.lbl_usuario_tester)

        return barra

    def configurar_sesion_tester(self, datos_tester: dict = None):
        """Ajusta la visibilidad de controles y badges según el rol autenticado."""
        datos = datos_tester or {}
        usuario = datos.get("usuario", "Tester")
        nombre = datos.get("nombre") or usuario
        rol = datos.get("rol", "tester")
        es_super = (rol == "super_tester")

        if es_super:
            self.lbl_usuario_tester.setText(f"🛡️ Super Tester: {nombre}")
            self.lbl_usuario_tester.setStyleSheet(f"""
                QLabel {{
                    background-color: #EFF6FF;
                    color: {PRIMARIO};
                    border: 1px solid {PRIMARIO};
                    border-radius: 6px;
                    padding: 6px 12px;
                    font-family: 'Inter';
                    font-size: 11px;
                    font-weight: 800;
                }}
            """)
            self.btn_panel_super_tester.show()
        else:
            self.lbl_usuario_tester.setText(f"👤 Tester: {nombre}")
            self.lbl_usuario_tester.setStyleSheet(f"""
                QLabel {{
                    background-color: {CARD};
                    color: {TEXTO_SEC};
                    border: 1px solid {BORDE};
                    border-radius: 6px;
                    padding: 6px 12px;
                    font-family: 'Inter';
                    font-size: 11px;
                    font-weight: 700;
                }}
            """)
            self.btn_panel_super_tester.hide()

    def _crear_panel_lateral(self) -> QWidget:
        panel = QFrame()
        panel.setObjectName("panel_lateral")
        panel.setFixedWidth(360)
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

        self.m_A    = TarjetaMetrica("DISTANCIA A", "píxeles", C['linea_A'])
        self.m_Wmen = TarjetaMetrica("ANCHO W",     "píxeles", C['naranja'])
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

        lbl_nombre = QLabel("NOMBRE DE LA TAREA ACTUAL")
        lbl_nombre.setStyleSheet(f"font-size:10px;color:{C['texto_sec']};font-family:'Inter';font-weight:700;letter-spacing:0.8px;")
        lay.addWidget(lbl_nombre)

        self.inp_tarea_nom = QLineEdit()
        self.inp_tarea_nom.setPlaceholderText("Ej: Botón Guardar - pantalla principal")
        lay.addWidget(self.inp_tarea_nom)

        self.btn_anadir_tarea = QPushButton("➕ Añadir Tarea al Conjunto")
        self.btn_anadir_tarea.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_anadir_tarea.setStyleSheet(qss_btn_primario())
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

        sep_volver = QFrame()
        sep_volver.setFixedHeight(1)
        sep_volver.setStyleSheet(f"background:{C['borde']}; border:none;")
        lay.addWidget(sep_volver)

        self.btn_exportar = QPushButton("Exportar a JSON y guardar")
        self.btn_exportar.setStyleSheet(qss_btn_primario())
        self.btn_exportar.clicked.connect(self.solicitar_exportar_y_guardar.emit)
        lay.addWidget(self.btn_exportar)

        self.btn_volver = QPushButton(" Volver al inicio")
        self.btn_volver.setIcon(icono_volver(C['texto']))
        self.btn_volver.setIconSize(QSize(22, 22))
        self.btn_volver.setStyleSheet(qss_btn_secundario())
        self.btn_volver.clicked.connect(self.solicitar_volver.emit)
        lay.addWidget(self.btn_volver)

        return panel

    def _on_ir_url(self):
        pass

    # Actualizadores de interfaz llamados por el ViewModel
    def actualizar_metricas_fitts(self, a: float, w: float, id_val: float, mt: float):
        self.m_A.set(f"{a:.1f}")
        self.m_Wmen.set(f"{w:.1f}")
        self.m_ID.set(f"{id_val:.2f}")
        self.m_MT.set(f"{mt:.1f}")

    def limpiar_formulario_tarea(self):
        self.inp_tarea_nom.clear()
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
            h.setContentsMargins(10, 4, 4, 4)
            h.setSpacing(6)

            lbl = QLabel(t.get("nombre", f"Tarea {i+1}"))
            lbl.setStyleSheet(
                f"color:{C['texto']}; font-size:12px; font-weight:600; font-family:'Inter'; background:transparent; border:none;"
            )
            h.addWidget(lbl)
            h.addStretch()

            btn_ed = QPushButton("✎")
            btn_ed.setToolTip("Editar tarea")
            btn_ed.setStyleSheet(qss_btn_mini(C['azul'], C['azul_h']))
            btn_ed.clicked.connect(lambda _=False, idx=i: self.solicitar_editar_tarea.emit(idx))
            h.addWidget(btn_ed)

            btn_del = QPushButton("✕")
            btn_del.setToolTip("Eliminar tarea")
            btn_del.setStyleSheet(qss_btn_mini(C['rojo'], C['rojo']))
            btn_del.clicked.connect(lambda _=False, idx=i: self.solicitar_eliminar_tarea.emit(idx))
            h.addWidget(btn_del)

            lay.addWidget(tarj)
        lay.addStretch(1)
