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
    qss_btn_primario, qss_btn_secundario, qss_btn_activo, qss_titulo, qss_subtitulo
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
    solicitar_volver = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("root_web_tester")
        self.setStyleSheet(ESTILO_APP)
        self._build_ui()

    def _build_ui(self):
        root_lay = QVBoxLayout(self)
        root_lay.setContentsMargins(0, 0, 0, 0)
        root_lay.setSpacing(0)

        # 1. Vista del Navegador WebEngine
        self.web_view = QWebEngineView()
        self.web_view.setUrl(QUrl("https://www.google.com"))

        # 2. Barra de Navegación y Control Superior
        self.barra_superior = self._crear_barra_superior()
        root_lay.addWidget(self.barra_superior)

        # 3. Contenedor Central Dividido (Navegador a la izq, Panel Tareas a la der)
        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setHandleWidth(2)
        splitter.setStyleSheet(f"""
            QSplitter::handle {{
                background-color: {BORDE};
            }}
        """)

        splitter.addWidget(self.web_view)

        # Panel Lateral de Configuración de Tareas
        self.panel_lateral = self._crear_panel_lateral()
        splitter.addWidget(self.panel_lateral)

        # Proporción inicial: 70% navegador, 30% panel
        splitter.setSizes([900, 420])
        root_lay.addWidget(splitter, 1)

    def _crear_barra_superior(self) -> QWidget:
        barra = QFrame()
        barra.setFixedHeight(54)
        barra.setStyleSheet(f"""
            QFrame {{
                background-color: {CARD};
                border-bottom: 1px solid {BORDE};
            }}
        """)
        lay = QHBoxLayout(barra)
        lay.setContentsMargins(12, 6, 12, 6)
        lay.setSpacing(8)

        # Botón Volver
        self.btn_volver = QPushButton()
        self.btn_volver.setToolTip("Volver al Inicio")
        self.btn_volver.setFixedSize(38, 38)
        self.btn_volver.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_volver.setIcon(icono_volver(TEXTO))
        self.btn_volver.setIconSize(QSize(20, 20))
        self.btn_volver.setStyleSheet(f"""
            QPushButton {{
                background: transparent;
                border: 1px solid {BORDE};
                border-radius: 6px;
            }}
            QPushButton:hover {{
                border-color: {PRIMARIO};
                background-color: {FONDO};
            }}
        """)
        self.btn_volver.clicked.connect(self.solicitar_volver.emit)
        lay.addWidget(self.btn_volver)

        # Botones de navegación (Atrás, Adelante, Recargar)
        self.btn_atras = QPushButton("‹")
        self.btn_atras.setToolTip("Página anterior")
        self.btn_atras.setFixedSize(32, 32)
        self.btn_atras.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_atras.setStyleSheet(f"QPushButton {{ font-size: 16px; font-weight: bold; border: 1px solid {BORDE}; border-radius: 4px; }}")
        self.btn_atras.clicked.connect(self.web_view.back)
        lay.addWidget(self.btn_atras)

        self.btn_adelante = QPushButton("›")
        self.btn_adelante.setToolTip("Página siguiente")
        self.btn_adelante.setFixedSize(32, 32)
        self.btn_adelante.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_adelante.setStyleSheet(f"QPushButton {{ font-size: 16px; font-weight: bold; border: 1px solid {BORDE}; border-radius: 4px; }}")
        self.btn_adelante.clicked.connect(self.web_view.forward)
        lay.addWidget(self.btn_adelante)

        self.btn_recargar = QPushButton("↻")
        self.btn_recargar.setToolTip("Recargar página")
        self.btn_recargar.setFixedSize(32, 32)
        self.btn_recargar.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_recargar.setStyleSheet(f"QPushButton {{ font-size: 16px; border: 1px solid {BORDE}; border-radius: 4px; }}")
        self.btn_recargar.clicked.connect(self.web_view.reload)
        lay.addWidget(self.btn_recargar)

        # Campo de entrada de URL
        self.inp_url = QLineEdit("https://www.google.com")
        self.inp_url.setPlaceholderText("https://ejemplo.com o URL a evaluar...")
        self.inp_url.setFixedHeight(34)
        self.inp_url.setStyleSheet(f"""
            QLineEdit {{
                background-color: {FONDO};
                border: 1px solid {BORDE};
                border-radius: 6px;
                padding: 4px 10px;
                color: {TEXTO};
                font-size: 13px;
            }}
            QLineEdit:focus {{
                border-color: {PRIMARIO};
                background-color: #FFFFFF;
            }}
        """)
        self.inp_url.returnPressed.connect(self._on_ir_url)
        lay.addWidget(self.inp_url, 1)

        self.btn_ir = QPushButton("Ir")
        self.btn_ir.setFixedHeight(34)
        self.btn_ir.setFixedWidth(50)
        self.btn_ir.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_ir.setStyleSheet(qss_btn_primario())
        self.btn_ir.clicked.connect(self._on_ir_url)
        lay.addWidget(self.btn_ir)

        # Separador visual
        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.VLine)
        sep.setStyleSheet(f"color: {BORDE};")
        lay.addWidget(sep)

        # Botones de herramientas del Tester
        self.btn_marcar_obj = QPushButton("🔍 Marcar Objetivo")
        self.btn_marcar_obj.setToolTip("Haz clic y luego selecciona cualquier elemento en la página web")
        self.btn_marcar_obj.setFixedHeight(34)
        self.btn_marcar_obj.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_marcar_obj.setStyleSheet(qss_btn_secundario())
        self.btn_marcar_obj.clicked.connect(self.solicitar_marcar_objetivo.emit)
        lay.addWidget(self.btn_marcar_obj)

        self.btn_marcar_inicio = QPushButton("🎯 Marcar Inicio")
        self.btn_marcar_inicio.setToolTip("Haz clic en la página donde debe iniciar el cursor del usuario")
        self.btn_marcar_inicio.setFixedHeight(34)
        self.btn_marcar_inicio.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_marcar_inicio.setStyleSheet(qss_btn_secundario())
        self.btn_marcar_inicio.clicked.connect(self.solicitar_marcar_inicio.emit)
        lay.addWidget(self.btn_marcar_inicio)

        self.btn_limpiar = QPushButton("🧹 Limpiar")
        self.btn_limpiar.setFixedHeight(34)
        self.btn_limpiar.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_limpiar.setStyleSheet(f"""
            QPushButton {{
                background-color: transparent;
                border: 1px solid {BORDE};
                border-radius: 6px;
                padding: 4px 10px;
                color: {TEXTO_SEC};
            }}
            QPushButton:hover {{
                background-color: #FEE2E2;
                border-color: {ERROR};
                color: {ERROR};
            }}
        """)
        self.btn_limpiar.clicked.connect(self.solicitar_limpiar.emit)
        lay.addWidget(self.btn_limpiar)

        return barra

    def _crear_panel_lateral(self) -> QWidget:
        panel = QFrame()
        panel.setObjectName("panel_lateral")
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
        lbl_titulo = QLabel("Panel de Tareas Web")
        lbl_titulo.setStyleSheet(f"font-size: 15px; font-weight: 800; color: {TEXTO};")
        lay.addWidget(lbl_titulo)

        # Tarjeta 1: Info del Elemento Objetivo Marcado
        card_obj = QFrame()
        card_obj.setStyleSheet(f"""
            QFrame {{
                background-color: {CARD};
                border: 1px solid {BORDE};
                border-radius: 8px;
                padding: 8px;
            }}
        """)
        lay_obj = QVBoxLayout(card_obj)
        lay_obj.setSpacing(4)
        lay_obj.setContentsMargins(8, 8, 8, 8)

        lbl_hdr_obj = QLabel("Elemento Objetivo (DOM)")
        lbl_hdr_obj.setStyleSheet(f"font-size: 11px; font-weight: 700; color: {PRIMARIO}; text-transform: uppercase;")
        lay_obj.addWidget(lbl_hdr_obj)

        self.lbl_obj_selector = QLabel("Selector: <i>Ninguno seleccionado</i>")
        self.lbl_obj_selector.setWordWrap(True)
        self.lbl_obj_selector.setStyleSheet(f"font-size: 12px; color: {TEXTO}; font-family: monospace;")
        lay_obj.addWidget(self.lbl_obj_selector)

        self.lbl_obj_dims = QLabel("Tamaño: - | Posición: -")
        self.lbl_obj_dims.setStyleSheet(f"font-size: 11px; color: {TEXTO_SEC};")
        lay_obj.addWidget(self.lbl_obj_dims)

        lay.addWidget(card_obj)

        # Tarjeta 2: Punto de Inicio y Métricas Fitts
        card_metrics = QFrame()
        card_metrics.setStyleSheet(f"""
            QFrame {{
                background-color: {CARD};
                border: 1px solid {BORDE};
                border-radius: 8px;
                padding: 8px;
            }}
        """)
        lay_m = QVBoxLayout(card_metrics)
        lay_m.setSpacing(4)
        lay_m.setContentsMargins(8, 8, 8, 8)

        lbl_hdr_m = QLabel("Parámetros Ley de Fitts")
        lbl_hdr_m.setStyleSheet(f"font-size: 11px; font-weight: 700; color: {TEXTO_SEC}; text-transform: uppercase;")
        lay_m.addWidget(lbl_hdr_m)

        self.lbl_inicio_pt = QLabel("Punto de inicio: (x= -, y= -)")
        self.lbl_inicio_pt.setStyleSheet(f"font-size: 12px; color: {TEXTO};")
        lay_m.addWidget(self.lbl_inicio_pt)

        # Fila de métricas calculadas
        fila_fitts = QHBoxLayout()
        self.lbl_fitts_a = QLabel("A: <b>-</b> px")
        self.lbl_fitts_w = QLabel("W: <b>-</b> px")
        self.lbl_fitts_id = QLabel("ID: <b>-</b> bits")
        self.lbl_fitts_mt = QLabel("MT: <b>-</b> ms")

        for w in (self.lbl_fitts_a, self.lbl_fitts_w, self.lbl_fitts_id, self.lbl_fitts_mt):
            w.setStyleSheet(f"font-size: 11px; color: {TEXTO};")
            fila_fitts.addWidget(w)
        lay_m.addLayout(fila_fitts)

        lay.addWidget(card_metrics)

        # Tarjeta 3: Definición de la Tarea (Nombre y Descripción)
        card_form = QFrame()
        card_form.setStyleSheet(f"""
            QFrame {{
                background-color: {CARD};
                border: 1px solid {BORDE};
                border-radius: 8px;
                padding: 8px;
            }}
        """)
        lay_form = QVBoxLayout(card_form)
        lay_form.setSpacing(6)
        lay_form.setContentsMargins(8, 8, 8, 8)

        lbl_nom = QLabel("Nombre de la tarea:")
        lbl_nom.setStyleSheet(f"font-size: 11px; font-weight: 600; color: {TEXTO_SEC};")
        lay_form.addWidget(lbl_nom)

        self.inp_tarea_nom = QLineEdit()
        self.inp_tarea_nom.setPlaceholderText("Ej: Hacer clic en Iniciar Sesión")
        self.inp_tarea_nom.setFixedHeight(30)
        self.inp_tarea_nom.setStyleSheet(f"QLineEdit {{ border: 1px solid {BORDE}; border-radius: 4px; padding: 2px 6px; }}")
        lay_form.addWidget(self.inp_tarea_nom)

        lbl_desc = QLabel("Instrucción para el usuario:")
        lbl_desc.setStyleSheet(f"font-size: 11px; font-weight: 600; color: {TEXTO_SEC};")
        lay_form.addWidget(lbl_desc)

        self.inp_tarea_desc = QLineEdit()
        self.inp_tarea_desc.setPlaceholderText("Ej: Localiza y presiona el botón azul")
        self.inp_tarea_desc.setFixedHeight(30)
        self.inp_tarea_desc.setStyleSheet(f"QLineEdit {{ border: 1px solid {BORDE}; border-radius: 4px; padding: 2px 6px; }}")
        lay_form.addWidget(self.inp_tarea_desc)

        self.btn_anadir_tarea = QPushButton("➕ Añadir Tarea al Conjunto")
        self.btn_anadir_tarea.setFixedHeight(32)
        self.btn_anadir_tarea.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_anadir_tarea.setStyleSheet(qss_btn_primario())
        self.btn_anadir_tarea.clicked.connect(self.solicitar_anadir_tarea.emit)
        lay_form.addWidget(self.btn_anadir_tarea)

        lay.addWidget(card_form)

        # Tarjeta 4: Lista de Tareas Creadas en este Conjunto
        lbl_tareas_hdr = QLabel("Tareas en este conjunto:")
        lbl_tareas_hdr.setStyleSheet(f"font-size: 12px; font-weight: 700; color: {TEXTO};")
        lay.addWidget(lbl_tareas_hdr)

        self.lista_tareas = QListWidget()
        self.lista_tareas.setStyleSheet(f"""
            QListWidget {{
                background-color: {CARD};
                border: 1px solid {BORDE};
                border-radius: 6px;
                padding: 4px;
            }}
            QListWidget::item {{
                padding: 6px 8px;
                border-bottom: 1px solid {BORDE};
                border-radius: 4px;
            }}
            QListWidget::item:selected {{
                background-color: #EAF3FC;
                color: {PRIMARIO};
            }}
        """)
        lay.addWidget(self.lista_tareas, 1)

        fila_eliminar = QHBoxLayout()
        self.btn_eliminar_tarea = QPushButton("Eliminar Tarea Seleccionada")
        self.btn_eliminar_tarea.setFixedHeight(28)
        self.btn_eliminar_tarea.setStyleSheet(f"""
            QPushButton {{
                background-color: transparent;
                border: 1px solid {BORDE};
                border-radius: 4px;
                color: {ERROR};
                font-size: 11px;
            }}
            QPushButton:hover {{
                background-color: #FEE2E2;
                border-color: {ERROR};
            }}
        """)
        self.btn_eliminar_tarea.clicked.connect(self._on_eliminar_tarea_clicked)
        fila_eliminar.addWidget(self.btn_eliminar_tarea)
        lay.addLayout(fila_eliminar)

        # Tarjeta 5: Acciones de Guardado y Carga
        fila_guardar = QHBoxLayout()
        self.btn_guardar_mongo = QPushButton("Guardar en MongoDB")
        self.btn_guardar_mongo.setFixedHeight(34)
        self.btn_guardar_mongo.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_guardar_mongo.setStyleSheet(qss_btn_primario())
        self.btn_guardar_mongo.clicked.connect(self.solicitar_guardar_mongo.emit)
        fila_guardar.addWidget(self.btn_guardar_mongo)

        self.btn_exportar_json = QPushButton("Exportar JSON")
        self.btn_exportar_json.setFixedHeight(34)
        self.btn_exportar_json.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_exportar_json.setStyleSheet(qss_btn_secundario())
        self.btn_exportar_json.clicked.connect(self.solicitar_exportar_json.emit)
        fila_guardar.addWidget(self.btn_exportar_json)
        lay.addLayout(fila_guardar)

        self.btn_cargar_conjunto = QPushButton("Cargar Conjunto Existente")
        self.btn_cargar_conjunto.setFixedHeight(30)
        self.btn_cargar_conjunto.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.btn_cargar_conjunto.setStyleSheet(f"""
            QPushButton {{
                background-color: {CARD};
                border: 1px solid {BORDE};
                border-radius: 6px;
                color: {TEXTO};
                font-size: 12px;
            }}
            QPushButton:hover {{
                border-color: {PRIMARIO};
                color: {PRIMARIO};
            }}
        """)
        self.btn_cargar_conjunto.clicked.connect(self.solicitar_cargar_conjunto.emit)
        lay.addWidget(self.btn_cargar_conjunto)

        return panel

    def _on_ir_url(self):
        url = self.inp_url.text().strip()
        if not url:
            return
        if not (url.startswith("http://") or url.startswith("https://") or url.startswith("file://")):
            url = "https://" + url
            self.inp_url.setText(url)
        self.solicitar_navegacion.emit(url)

    def _on_eliminar_tarea_clicked(self):
        idx = self.lista_tareas.currentRow()
        if idx >= 0:
            self.solicitar_eliminar_tarea.emit(idx)
        else:
            fitts_toast.mostrar_toast(self, "SELECCIONA UNA TAREA PARA ELIMINAR", exito=False)

    # Actualizadores de interfaz llamados por el ViewModel
    def actualizar_elemento_seleccionado(self, info: dict):
        if not info:
            self.lbl_obj_selector.setText("Selector: <i>Ninguno seleccionado</i>")
            self.lbl_obj_dims.setText("Tamaño: - | Posición: -")
            return
        tag = info.get("tag", "")
        sel = info.get("selector", "")
        w = info.get("width", 0)
        h = info.get("height", 0)
        x = info.get("x", 0)
        y = info.get("y", 0)
        txt = info.get("text", "")
        self.lbl_obj_selector.setText(f"<b>{tag}</b>: <code>{sel}</code><br><small>{txt}</small>")
        self.lbl_obj_dims.setText(f"Tamaño: {w} × {h} px | Posición: ({x}, {y})")

    def actualizar_punto_inicio(self, x: int, y: int):
        self.lbl_inicio_pt.setText(f"Punto de inicio: (x= <b>{x}</b>, y= <b>{y}</b>)")

    def actualizar_metricas_fitts(self, a: float, w: float, id_val: float, mt: float):
        self.lbl_fitts_a.setText(f"A: <b>{a:.1f}</b> px")
        self.lbl_fitts_w.setText(f"W: <b>{w:.1f}</b> px")
        self.lbl_fitts_id.setText(f"ID: <b>{id_val:.2f}</b> bits")
        self.lbl_fitts_mt.setText(f"MT: <b>{mt:.1f}</b> ms")

    def limpiar_formulario_tarea(self):
        self.inp_tarea_nom.clear()
        self.inp_tarea_desc.clear()
        self.actualizar_elemento_seleccionado(None)
        self.lbl_inicio_pt.setText("Punto de inicio: (x= -, y= -)")
        self.actualizar_metricas_fitts(0, 0, 0, 0)

    def refrescar_lista_tareas(self, tareas: list):
        self.lista_tareas.clear()
        for i, t in enumerate(tareas):
            nom = t.get("nombre", f"Tarea {i+1}")
            mt = t.get("mt_teorico", 0)
            id_val = t.get("ID", 0)
            sel = t.get("selector_css", "")
            item = QListWidgetItem(f"#{i+1}: {nom} (ID={id_val:.2f}b, MT={mt:.0f}ms)\n    {sel[:45]}")
            self.lista_tareas.addItem(item)
