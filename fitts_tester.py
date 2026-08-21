"""
Fitts Lab — Módulo TESTER  v3
==============================
Rediseño completo:
  - Tema claro institucional (blanco, azul pizarrón, acentos ámbar)
  - Flujo de 3 pasos guiado visualmente en panel lateral izquierdo
  - Panel de métricas compacto integrado al flujo
  - Tabla mejorada con indicadores visuales por columna
  - W = menor entre ancho y alto del objetivo (SMALLER OF, MacKenzie 1992)
  - Edición: recargar captura y redibujar

Requiere: PyQt6
Instalar:  pip install PyQt6
"""

import sys, math, json, os, base64
from datetime import datetime
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QFileDialog,
    QFrame, QMessageBox, QLineEdit,
    QSizePolicy, QScrollArea
)
from PyQt6.QtCore import Qt, QRect, QPoint, pyqtSignal, QTimer, QBuffer, QByteArray, QIODevice, QSize
from PyQt6.QtGui import (
    QPainter, QColor, QPen, QFont, QPixmap, QLinearGradient
)

import fitts_toast
from fitts_icono import icono_fitts, icono_flecha_atras

# ── MongoDB (opcional) ─────────────────────────────────────────
try:
    import db as fitts_db
    import fitts_login
    MONGO_OK = True
except ImportError:
    MONGO_OK = False

from model import A_CONST, B_CONST, dist, w_menor, calc_ID, calc_MT

# ─────────────────────────────────────────────────────────────
#  PALETA — Figma Wireframe
# ─────────────────────────────────────────────────────────────
C = dict(
    fondo        = "#FFFFFF",
    fondo_panel  = "#FFFFFF",
    fondo_card   = "#F8F8F8",
    fondo_input  = "#FFFFFF",
    borde        = "#000000",
    borde_fuerte = "#000000",
    azul         = "#000000",
    azul_claro   = "#D9D9D9",
    naranja      = "#000000",   
    verde        = "#004E21",   
    ambar        = "#000000",
    texto        = "#000000",
    texto_sec    = "#000000",
    texto_ter    = "#4E4E4E",
    objetivo     = "#000000",
    inicio_pt    = "#000000",
    linea_A      = "#000000",
    azul_header  = "#000000",
)

# ─────────────────────────────────────────────────────────────
#  ESTILOS QSS
# ─────────────────────────────────────────────────────────────
ESTILO = f"""
QMainWindow, QWidget {{
    background-color: {C['fondo']};
    color: {C['texto']};
    font-family: 'Inter';
    font-size: 14px;
}}
QLabel {{
    color: {C['texto']};
    background: transparent;
}}
QLabel#header {{
    color: {C['azul_header']};
    font-size: 15px;
    font-weight: bold;
}}
QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox {{
    background: {C['fondo_input']};
    border: 3px solid {C['borde_fuerte']};
    border-radius: 8px;
    color: {C['texto']};
    padding: 10px 14px;
    font-size: 14px;
    font-weight: bold;
}}
QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus {{
    border-color: {C['verde']};
}}
QPushButton {{
    border-radius: 8px;
    padding: 10px 20px;
    font-size: 14px;
    font-weight: bold;
    border: 3px solid {C['borde']};
    background: #000000;
    color: white;
}}
QPushButton:hover {{ background: #333333; }}
QPushButton:disabled {{ background: #D9D9D9; color: #B3B3B3; border: 3px solid #B3B3B3; }}
QPushButton#activo {{
    background: {C['verde']};
    color: white;
}}
QPushButton#activo:hover {{ background: #003616; }}
QTableWidget {{
    background: {C['fondo_card']};
    border: 3px solid {C['borde']};
    border-radius: 8px;
    gridline-color: {C['borde']};
    color: {C['texto']};
}}
QTableWidget::item {{
    padding: 10px 12px;
    border: none;
}}
QTableWidget::item:selected {{
    background: {C['azul_claro']};
    color: {C['texto']};
}}
QHeaderView::section {{
    background: {C['fondo_card']};
    color: {C['texto']};
    padding: 12px 14px;
    border: none;
    border-bottom: 3px solid {C['borde']};
    font-weight: bold;
    font-size: 12px;
}}
QScrollBar:vertical {{ background: {C['fondo']}; width: 10px; border-radius: 5px; margin: 0; }}
QScrollBar::handle:vertical {{ background: {C['borde_fuerte']}; border-radius: 5px; min-height: 30px; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QScrollBar:horizontal {{ background: {C['fondo']}; height: 10px; border-radius: 5px; }}
QScrollBar::handle:horizontal {{ background: {C['borde_fuerte']}; border-radius: 5px; }}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{ width: 0; }}
QMessageBox {{ background: {C['fondo_card']}; }}
QSplitter::handle {{ background: {C['borde']}; }}
"""



# ─────────────────────────────────────────────────────────────
#  TARJETA DE MÉTRICA
# ─────────────────────────────────────────────────────────────
class TarjetaMetrica(QFrame):
    def __init__(self, titulo, unidad, color_val, parent=None):
        super().__init__(parent)
        self._color = color_val
        self.setStyleSheet(f"""
            QFrame {{
                background: {C['fondo_card']};
                border: 1.5px solid {C['borde']};
                border-radius: 8px;
            }}
        """)
        self.setFixedHeight(78)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 8, 12, 8)
        lay.setSpacing(1)

        lbl_t = QLabel(titulo.upper())
        lbl_t.setStyleSheet(
            f"color:{C['texto_ter']};font-size:9px;font-weight:700;"
            f"letter-spacing:1px;font-family:'Inter';"
            f"border:none;"
        )

        self.lbl_v = QLabel("—")
        self.lbl_v.setStyleSheet(
            f"color:{color_val};font-size:19px;font-weight:700;"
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
            f"color:{self._color};font-size:19px;font-weight:700;"
            f"font-family:'Inter';border:none;"
        )


# ─────────────────────────────────────────────────────────────
#  CANVAS DE CONFIGURACIÓN
# ─────────────────────────────────────────────────────────────
class CanvasConfig(QWidget):
    configuracion_lista = pyqtSignal(dict)

    MODO_NINGUNO  = 0
    MODO_OBJETIVO = 1
    MODO_INICIO   = 2

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(500, 380)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.ArrowCursor)
        self.setStyleSheet(f"background:{C['fondo_card']};border-radius:8px;")

        self.pixmap_original = None
        self.pixmap_scaled   = None
        self.escala          = 1.0
        self.modo            = self.MODO_NINGUNO
        self.arrastrando     = False
        self.drag_ini        = QPoint()
        self.drag_act        = QPoint()
        self.rect_objetivo   = None
        self.punto_inicio    = None

        self.parpadeo = True
        self._tp = QTimer(self)
        self._tp.timeout.connect(lambda: [setattr(self,'parpadeo',not self.parpadeo), self.update()])
        self._tp.start(600)

    # ── Imagen ───────────────────────────────────────────────
    def cargar_imagen(self, pixmap, rect_obj=None, punto_ini=None):
        self.pixmap_original = pixmap
        self.rect_objetivo   = rect_obj
        self.punto_inicio    = punto_ini
        self.modo            = self.MODO_NINGUNO
        self.setCursor(Qt.CursorShape.ArrowCursor)
        self._escalar()
        self.update()

    def limpiar_anotaciones(self):
        self.rect_objetivo = None
        self.punto_inicio  = None
        self.modo          = self.MODO_NINGUNO
        self.setCursor(Qt.CursorShape.ArrowCursor)
        self.update()

    def resizeEvent(self, e):
        self._escalar(); self.update()

    def _escalar(self):
        if not self.pixmap_original: return
        self.pixmap_scaled = self.pixmap_original.scaled(
            self.size(),
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        self.escala = self.pixmap_scaled.width() / self.pixmap_original.width()

    def _offset(self):
        if not self.pixmap_scaled: return QPoint(0,0)
        return QPoint(
            (self.width()  - self.pixmap_scaled.width())  // 2,
            (self.height() - self.pixmap_scaled.height()) // 2,
        )

    def _a_orig(self, p):
        off = self._offset()
        return QPoint(int((p.x()-off.x())/self.escala), int((p.y()-off.y())/self.escala))

    def _a_w(self, x, y):
        off = self._offset()
        return QPoint(int(x*self.escala+off.x()), int(y*self.escala+off.y()))

    # ── Modos ────────────────────────────────────────────────
    def activar_modo_objetivo(self):
        self.modo = self.MODO_OBJETIVO
        self.setCursor(Qt.CursorShape.CrossCursor)

    def activar_modo_inicio(self):
        self.modo = self.MODO_INICIO
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def _desactivar(self):
        self.modo = self.MODO_NINGUNO
        self.setCursor(Qt.CursorShape.ArrowCursor)

    # ── Mouse ────────────────────────────────────────────────
    def mousePressEvent(self, e):
        if not self.pixmap_original: return
        p = e.position().toPoint()
        if self.modo == self.MODO_OBJETIVO:
            self.arrastrando = True
            self.drag_ini = self.drag_act = p
        elif self.modo == self.MODO_INICIO:
            self.punto_inicio = self._a_orig(p)
            self._desactivar()
            self._emitir_si_lista()
        self.update()

    def mouseMoveEvent(self, e):
        if self.arrastrando:
            self.drag_act = e.position().toPoint(); self.update()

    def mouseReleaseEvent(self, e):
        if self.arrastrando and self.modo == self.MODO_OBJETIVO:
            self.arrastrando = False
            p1 = self._a_orig(self.drag_ini)
            p2 = self._a_orig(e.position().toPoint())
            x,y = min(p1.x(),p2.x()), min(p1.y(),p2.y())
            w,h = abs(p2.x()-p1.x()), abs(p2.y()-p1.y())
            if w > 5 and h > 5:
                self.rect_objetivo = QRect(x, y, w, h)
            self._desactivar()
            self._emitir_si_lista()
        self.update()

    def _emitir_si_lista(self):
        if not (self.rect_objetivo and self.punto_inicio): return
        ro = self.rect_objetivo
        cx = ro.x() + ro.width()/2;  cy = ro.y() + ro.height()/2
        ix = self.punto_inicio.x();   iy = self.punto_inicio.y()
        A  = dist(ix, iy, cx, cy)
        W  = w_menor(ro.width(), ro.height())
        ang= math.degrees(math.atan2(cy-iy, cx-ix))
        self.configuracion_lista.emit({
            "obj_x":ro.x(),"obj_y":ro.y(),
            "obj_w":ro.width(),"obj_h":ro.height(),
            "obj_cx":cx,"obj_cy":cy,
            "ini_x":ix,"ini_y":iy,
            "A":A,"W":W,"W_rect":ro.width(),
            "angulo_deg":ang,
            "ID":calc_ID(A,W),"mt_teorico":calc_MT(A,W),
        })

    # ── Pintura ──────────────────────────────────────────────
    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)

        # Fondo con sutil patrón cuadriculado cuando no hay imagen
        if not self.pixmap_scaled:
            p.fillRect(self.rect(), QColor(C['fondo']))
            p.setPen(QPen(QColor(C['borde']), 1))
            paso = 32
            for x in range(0, self.width(), paso):
                p.drawLine(x, 0, x, self.height())
            for y in range(0, self.height(), paso):
                p.drawLine(0, y, self.width(), y)
            # Mensaje central
            p.setPen(QColor(C['texto_ter']))
            p.setFont(QFont("Inter", 14))
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter,
                       "Captura o carga una pantalla\npara comenzar")
            return

        off = self._offset()

        # Área fuera de la imagen — fondo gris
        p.fillRect(self.rect(), QColor(C['fondo']))
        p.drawPixmap(off, self.pixmap_scaled)

        # Sombra suave alrededor de la imagen
        shadow_pen = QPen(QColor(0,0,0,30), 3)
        p.setPen(shadow_pen)
        p.drawRect(off.x(), off.y(), self.pixmap_scaled.width(), self.pixmap_scaled.height())

        # Objetivo definido
        if self.rect_objetivo:
            ro = self.rect_objetivo
            rw = QRect(
                int(ro.x()*self.escala+off.x()), int(ro.y()*self.escala+off.y()),
                int(ro.width()*self.escala), int(ro.height()*self.escala),
            )
            
            # Línea exterior oscura para contraste (sombra sutil de 1px)
            p.setPen(QPen(QColor(0, 0, 0, 100), 1))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRect(rw.adjusted(-1,-1,1,1))
            
            # Línea fina principal (color objetivo)
            p.setPen(QPen(QColor(C['objetivo']), 1, Qt.PenStyle.SolidLine))
            p.setBrush(QColor(220, 38, 38, 15)) # Relleno muy tenue
            p.drawRect(rw)

            # Etiqueta tipo "MacOS screenshot"
            txt = f"{ro.width()} × {ro.height()} px"
            f_tooltip = QFont("Inter", 10)
            f_tooltip.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 0.5)
            p.setFont(f_tooltip)
            fm = p.fontMetrics()
            tw = fm.horizontalAdvance(txt) + 16
            th = fm.height() + 10
            lbl_bg = QRect(rw.right() + 8, rw.bottom() + 8, tw, th)

            # Ajustar para que no salga de la pantalla
            if lbl_bg.right() > self.width() - 10:
                lbl_bg.moveRight(rw.x() - 8)
            if lbl_bg.bottom() > self.height() - 10:
                lbl_bg.moveBottom(rw.y() - 8)

            p.setPen(QPen(QColor(255, 255, 255, 30), 1)) # Borde sutil
            p.setBrush(QColor(30, 30, 32, 230)) # Fondo oscuro
            p.drawRoundedRect(lbl_bg, 6, 6)
            
            p.setPen(QColor(240, 240, 240))
            p.drawText(lbl_bg, Qt.AlignmentFlag.AlignCenter, txt)

        # Rectángulo mientras arrastra
        if self.arrastrando:
            x = min(self.drag_ini.x(), self.drag_act.x())
            y = min(self.drag_ini.y(), self.drag_act.y())
            w = abs(self.drag_act.x()-self.drag_ini.x())
            h = abs(self.drag_act.y()-self.drag_ini.y())
            
            # Línea exterior oscura
            p.setPen(QPen(QColor(0, 0, 0, 100), 1))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRect(x-1, y-1, w+2, h+2)
            
            # Línea fina principal
            p.setPen(QPen(QColor(C['objetivo']), 1, Qt.PenStyle.SolidLine))
            p.setBrush(QColor(220,38,38,15))
            p.drawRect(x,y,w,h)
            
            po  = self._a_orig(self.drag_act)
            po2 = self._a_orig(self.drag_ini)
            aw = abs(po.x()-po2.x())
            ah = abs(po.y()-po2.y())
            
            txt = f"{aw} × {ah} px"
            f_tooltip = QFont("Inter", 10)
            f_tooltip.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 0.5)
            p.setFont(f_tooltip)
            fm = p.fontMetrics()
            tw = fm.horizontalAdvance(txt) + 16
            th = fm.height() + 10
            lbl_bg = QRect(x + w + 8, y + h + 8, tw, th)

            if lbl_bg.right() > self.width() - 10:
                lbl_bg.moveRight(x - 8)
            if lbl_bg.bottom() > self.height() - 10:
                lbl_bg.moveBottom(y - 8)

            p.setPen(QPen(QColor(255, 255, 255, 30), 1))
            p.setBrush(QColor(30, 30, 32, 230))
            p.drawRoundedRect(lbl_bg, 6, 6)
            
            p.setPen(QColor(240, 240, 240))
            p.drawText(lbl_bg, Qt.AlignmentFlag.AlignCenter, txt)

        # Punto de inicio
        if self.punto_inicio:
            iw = self._a_w(self.punto_inicio.x(), self.punto_inicio.y())
            # Halo pulsante
            if self.parpadeo:
                p.setPen(QPen(QColor(C['inicio_pt']), 2))
                p.setBrush(QColor(37, 99, 235, 20))
                p.drawEllipse(iw, 22, 22)
            # Círculo sólido
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(C['inicio_pt']))
            p.drawEllipse(iw, 9, 9)
            # Punto central blanco
            p.setBrush(QColor("white"))
            p.drawEllipse(iw, 3, 3)
            # Etiqueta
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(C['inicio_pt']))
            lbl = QRect(iw.x()+16, iw.y()-11, 56, 20)
            p.drawRoundedRect(lbl, 4, 4)
            p.setPen(QColor("white"))
            p.setFont(QFont("Inter", 9, QFont.Weight.Bold))
            p.drawText(lbl, Qt.AlignmentFlag.AlignCenter, "INICIO")

        # Línea A y W proyectado
        if self.rect_objetivo and self.punto_inicio:
            ro = self.rect_objetivo
            cx = ro.x()+ro.width()/2;  cy = ro.y()+ro.height()/2
            cw = self._a_w(cx, cy)
            iw = self._a_w(self.punto_inicio.x(), self.punto_inicio.y())
            # Línea A
            p.setPen(QPen(QColor(C['linea_A']), 1.5, Qt.PenStyle.DashLine))
            p.drawLine(iw, cw)
            A = dist(self.punto_inicio.x(), self.punto_inicio.y(), cx, cy)
            mx = (iw.x()+cw.x())//2; my = (iw.y()+cw.y())//2
            # Etiqueta A
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(C['linea_A']))
            la = QRect(mx-32, my-24, 68, 18)
            p.drawRoundedRect(la, 4, 4)
            p.setPen(QColor("white"))
            p.setFont(QFont("Inter", 9, QFont.Weight.Bold))
            p.drawText(la, Qt.AlignmentFlag.AlignCenter, f"A={A:.0f}px")
            # Etiqueta W_proj
            W = w_menor(ro.width(), ro.height())
            rw_rect = QRect(
                int(ro.x()*self.escala+off.x()),
                int(ro.y()*self.escala+off.y()),
                int(ro.width()*self.escala),
                int(ro.height()*self.escala),
            )
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(C['naranja']))
            lw = QRect(rw_rect.x(), rw_rect.bottom()+6, 110, 18)
            p.drawRoundedRect(lw, 4, 4)
            p.setPen(QColor("white"))
            p.drawText(lw, Qt.AlignmentFlag.AlignCenter, f"W={W:.1f}px")

        # ── Overlay de instrucción de modo ──
        if self.modo in (self.MODO_OBJETIVO, self.MODO_INICIO):
            txt = ("① Arrastra para dibujar el OBJETIVO"
                   if self.modo == self.MODO_OBJETIVO
                   else "② Haz clic para marcar el INICIO del mouse")
            color_borde = QColor(C['objetivo'] if self.modo==self.MODO_OBJETIVO
                                 else C['inicio_pt'])
            # Borde coloreado en la imagen
            p.setPen(QPen(color_borde, 3))
            p.setBrush(Qt.BrushStyle.NoBrush)
            if self.pixmap_scaled:
                p.drawRect(off.x(), off.y(),
                           self.pixmap_scaled.width(), self.pixmap_scaled.height())
            # Banner inferior
            bh = 42
            p.setPen(Qt.PenStyle.NoPen)
            grad = QLinearGradient(0, self.height()-bh, 0, self.height())
            grad.setColorAt(0, QColor(0,0,0,0))
            grad.setColorAt(1, QColor(0,0,0,180))
            p.setBrush(grad)
            p.drawRect(0, self.height()-bh, self.width(), bh)
            p.setPen(QColor("white"))
            p.setFont(QFont("Inter", 11, QFont.Weight.Bold))
            p.drawText(QRect(0, self.height()-bh, self.width(), bh),
                       Qt.AlignmentFlag.AlignCenter, txt)


        # ─────────────────────────────────────────────────────────────
#  VENTANA PRINCIPAL
# ─────────────────────────────────────────────────────────────
class TesterWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Módulo Tester")
        self.setWindowIcon(icono_fitts())
        self.setMinimumSize(1000, 640)

        self.tareas         = []
        self.config_actual  = {}
        self._pixmap_activo = None
        self._editando_idx  = None
        self.usuario_actual = None
        self.nombre_prueba  = ""
        self.mongo_activo   = False
        self.conjunto_cargado_id    = None
        self.conjunto_cargado_owner = None
        self.conjunto_cargado_nom   = ""
        self._mongo_modo = False
        self._pixmaps    = {}   # idx → QPixmap para todas las tareas
        self._salida_intencional = False
        self._tarea_editando = None   # (idx, tarea, pixmap) mientras se edita

        self._build_ui()
        self.showMaximized()

    def arrancar(self):
        """Corre el flujo inicial (diálogo REGISTRAR/IMPORTAR) FUERA del
        constructor: así el ←/X del diálogo inicial vuelve al inicio sin
        que la pantalla del tester se re-renderice."""
        self._mostrar_dialogo_inicio()

    def closeEvent(self, e):
        """X de la ventana del Tester → volver a la pantalla de inicio
        (no cerrar la app ni re-abrir el módulo)."""
        if not getattr(self, "_salida_intencional", False):
            try:
                from main import BienvenidaWindow, ESTILO as ESTILO_MAIN
                QApplication.instance().setStyleSheet(ESTILO_MAIN)
                self._bienvenida = BienvenidaWindow()
                self._bienvenida.showMaximized()
            except Exception:
                pass
        e.accept()

    # ─────────────────────────────────────────────────────────
    def _build_ui(self):
        root_widget = QWidget()
        self.setCentralWidget(root_widget)

        # ═══════════════════════════════════════════════════════
        #  LAYOUT RAÍZ: [CANVAS flexible] | [PANEL DER 380px]
        # ═══════════════════════════════════════════════════════
        root_lay = QHBoxLayout(root_widget)
        root_lay.setContentsMargins(0, 0, 0, 0)
        root_lay.setSpacing(0)

        # ── COL CANVAS (se estira) ─────────────────────────────
        col_canvas = QWidget()
        col_canvas.setStyleSheet(f"background:{C['fondo']};")
        ccl = QVBoxLayout(col_canvas)
        ccl.setContentsMargins(0, 0, 0, 0)
        ccl.setSpacing(0)
        root_lay.addWidget(col_canvas, 1)   # stretch=1 → ocupa todo el espacio restante

        # ── BREADCRUMB TOP BAR ─────────────────────────
        breadcrumb_w = QWidget()
        breadcrumb_w.setFixedHeight(75)
        breadcrumb_w.setStyleSheet(
            f"background:{C['fondo_panel']};"
            f"border-bottom:1px solid {C['borde']};"
        )
        bcl = QHBoxLayout(breadcrumb_w)
        bcl.setContentsMargins(20, 0, 20, 0)
        bcl.setSpacing(10)

        # Logo FITTS (icono real, sin texto)
        lbl_logo = QLabel()
        lbl_logo.setPixmap(icono_fitts().pixmap(44, 44))
        lbl_logo.setStyleSheet("padding-right: 30px;")
        bcl.addWidget(lbl_logo)

        # Paso 1 (Capturar + Subir imagen)
        paso1_w = QWidget()
        paso1_lay = QHBoxLayout(paso1_w); paso1_lay.setContentsMargins(0,0,0,0); paso1_lay.setSpacing(10)
        self.btn_captura = QPushButton("CAPTURA DE PANTALLA")
        self.btn_captura.setStyleSheet("background:#212121;color:white;border-radius:6px;padding:10px 20px;font-weight:bold;font-size:13px;")
        self.btn_captura.clicked.connect(self._capturar_pantalla)
        paso1_lay.addWidget(self.btn_captura)
        
        self.btn_cargar = QPushButton("SUBIR IMAGEN")
        self.btn_cargar.setStyleSheet("background:#212121;color:white;border-radius:6px;padding:10px 20px;font-weight:bold;font-size:13px;")
        self.btn_cargar.clicked.connect(self._cargar_imagen)
        paso1_lay.addWidget(self.btn_cargar)
        
        bcl.addWidget(paso1_w)

        flecha1 = QLabel("➔")
        flecha1.setStyleSheet(f"color:{C['borde_fuerte']}; font-size:24px; font-weight:bold; margin: 0 10px;")
        bcl.addWidget(flecha1)

        # Paso 2 (Definir objetivo + Posición inicial)
        paso2_w = QWidget()
        paso2_lay = QHBoxLayout(paso2_w); paso2_lay.setContentsMargins(0,0,0,0); paso2_lay.setSpacing(10)
        self.btn_obj = QPushButton("DEFINIR OBJETIVO")
        self.btn_obj.setStyleSheet("background:#212121;color:white;border-radius:6px;padding:10px 20px;font-weight:bold;font-size:13px;")
        self.btn_obj.clicked.connect(self._modo_objetivo)
        paso2_lay.addWidget(self.btn_obj)

        flecha2 = QLabel("➔")
        flecha2.setStyleSheet(f"color:{C['borde_fuerte']}; font-size:24px; font-weight:bold; margin: 0 10px;")
        paso2_lay.addWidget(flecha2)

        self.btn_ini = QPushButton("POSICION INICIAL")
        self.btn_ini.setStyleSheet("background:#212121;color:white;border-radius:6px;padding:10px 20px;font-weight:bold;font-size:13px;")
        self.btn_ini.clicked.connect(self._modo_inicio)
        paso2_lay.addWidget(self.btn_ini)

        bcl.addWidget(paso2_w)

        bcl.addStretch()

        ccl.addWidget(breadcrumb_w)




        # Canvas — ocupa todo el espacio vertical restante
        self.canvas = CanvasConfig()
        self.canvas.configuracion_lista.connect(self._on_config_lista)
        ccl.addWidget(self.canvas, 1)

        # Divisor visual der
        div_der = QWidget()
        div_der.setFixedWidth(1)
        div_der.setStyleSheet(f"background:{C['borde']};")
        root_lay.addWidget(div_der)

        # ── COL 3: PANEL DERECHO (fijo con scroll) ────────────
        panel_der_outer = QWidget()
        panel_der_outer.setFixedWidth(380)
        panel_der_outer.setStyleSheet(f"background:{C['fondo_panel']};")
        outer_lay = QVBoxLayout(panel_der_outer)
        outer_lay.setContentsMargins(0, 0, 0, 0)
        outer_lay.setSpacing(0)

        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        scroll_area.setStyleSheet(f"""
            QScrollArea {{ border: none; background: {C['fondo_panel']}; }}
            QScrollBar:vertical {{
                background: {C['fondo']}; width: 6px; border-radius: 3px;
            }}
            QScrollBar::handle:vertical {{
                background: {C['borde_fuerte']}; border-radius: 3px; min-height: 40px;
            }}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
        """)

        panel_der = QWidget()
        panel_der.setStyleSheet(f"background:{C['fondo_panel']};")
        pdl = QVBoxLayout(panel_der)
        pdl.setContentsMargins(20, 20, 14, 20)
        pdl.setSpacing(12)

        scroll_area.setWidget(panel_der)
        outer_lay.addWidget(scroll_area)
        root_lay.addWidget(panel_der_outer)

        # ── Métricas ──
        lbl_met = QLabel("Métricas Calculadas")
        lbl_met.setObjectName("header")
        lbl_met.setAlignment(Qt.AlignmentFlag.AlignCenter)
        pdl.addWidget(lbl_met)

        # Grid 2×2 de tarjetas
        grid_m = QWidget()
        gml = QHBoxLayout(grid_m)
        gml.setContentsMargins(0, 0, 0, 0); 
        gml.setSpacing(8)
        col1 = QVBoxLayout(); col1.setSpacing(8)
        col2 = QVBoxLayout(); col2.setSpacing(8)

        self.m_A     = TarjetaMetrica("DISTANCIA A", "píxeles", C['linea_A'])
        self.m_Wmen  = TarjetaMetrica("ANCHO W",     "píxeles", C['naranja'])
        self.m_ID    = TarjetaMetrica("INDICE ID",   "bits",    C['azul'])
        self.m_MT    = TarjetaMetrica("TIEMPO DE MOVIMIENTO", "ms", C['verde'])

        col1.addWidget(self.m_A)
        col1.addWidget(self.m_ID)
        col2.addWidget(self.m_Wmen)
        col2.addWidget(self.m_MT)
        gml.addLayout(col1); gml.addLayout(col2)
        pdl.addWidget(grid_m)

        # Separador
        sep = QFrame()
        sep.setFixedHeight(1)
        sep.setStyleSheet(f"background:{C['borde']}; border:none;")
        pdl.addWidget(sep)

        # ── Guardar métricas de la tarea ──
        lbl_nombre = QLabel("NOMBRE DE LA TAREA ACTUAL")
        lbl_nombre.setStyleSheet(
            f"font-size:11px;color:{C['texto_sec']};"
            f"font-family:'Inter';"
        )
        pdl.addWidget(lbl_nombre)
        self.inp_nombre = QLineEdit()
        self.inp_nombre.setPlaceholderText("Ej: Botón Guardar - pantalla principal")
        pdl.addWidget(self.inp_nombre)

        self.btn_guardar = QPushButton("GUARDAR MÉTRICAS DE LA TAREA")
        self.btn_guardar.setStyleSheet("background:#212121;color:white;border-radius:6px;padding:10px 20px;font-weight:bold;font-size:14px;")
        self.btn_guardar.clicked.connect(self._guardar_tarea)
        pdl.addWidget(self.btn_guardar)

        # Banner de edición (oculto por defecto)
        self.banner_edicion = QLabel("")
        self.banner_edicion.setStyleSheet(
            f"background:{C['azul_claro']};color:{C['azul']};padding:8px 12px;"
            f"border-radius:4px;font-weight:bold;font-size:12px;"
            f"font-family:'Inter';"
        )
        self.banner_edicion.hide()
        pdl.addWidget(self.banner_edicion)

        # Separador
        sep2 = QFrame()
        sep2.setFixedHeight(1)
        sep2.setStyleSheet(f"background:{C['borde']}; border:none;")
        pdl.addWidget(sep2)

        # ── Tareas configuradas (caja agrupada con scroll propio) ──
        self.caja_tareas = QFrame()
        self.caja_tareas.setStyleSheet(
            f"QFrame{{background:{C['fondo']};"
            f"border:2px solid {C['borde_fuerte']};border-radius:8px;}}"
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

        # Banner conjunto cargado
        self.banner_conjunto = QLabel("")
        self.banner_conjunto.setStyleSheet(
            "background:#E8F5E9;color:#2E7D32;padding:8px 12px;"
            "border-radius:4px;font-weight:bold;font-size:12px;"
        )
        self.banner_conjunto.setWordWrap(True)
        self.banner_conjunto.hide()
        caja_lay.addWidget(self.banner_conjunto)

        # La caja ocupa el espacio libre; VOLVER anclado abajo
        pdl.addWidget(self.caja_tareas, 1)

        # ── VOLVER AL INICIO (anclado al fondo del panel) ──
        sep_volver = QFrame()
        sep_volver.setFixedHeight(1)
        sep_volver.setStyleSheet(f"background:{C['borde']}; border:none;")
        pdl.addWidget(sep_volver)

        self.btn_exportar = QPushButton("EXPORTAR A JSON Y GUARDAR")
        self.btn_exportar.setStyleSheet("background:#212121;color:white;border-radius:6px;padding:10px 20px;font-weight:bold;font-size:13px;")
        self.btn_exportar.clicked.connect(self._exportar_y_guardar)
        pdl.addWidget(self.btn_exportar)

        self.btn_volver = QPushButton(" VOLVER AL INICIO")
        self.btn_volver.setIcon(icono_flecha_atras(color="#000000"))
        self.btn_volver.setIconSize(QSize(18, 18))
        self.btn_volver.setStyleSheet(
            "background:#FFFFFF; color:#000000; border:2px solid #000000;"
            "border-radius:6px; padding:10px 20px; font-size:13px; font-weight:700;"
        )
        self.btn_volver.clicked.connect(self._volver_al_inicio)
        pdl.addWidget(self.btn_volver)

    # ─────────────────────────────────────────────────────────
    #  CAPTURA / CARGA
    # ─────────────────────────────────────────────────────────
    def _capturar_pantalla(self):
        self.showMinimized()
        QTimer.singleShot(500, self._tomar_captura)

    def _tomar_captura(self):
        px = QApplication.primaryScreen().grabWindow(0)
        px.setDevicePixelRatio(1.0)
        self.showMaximized(); self.activateWindow()
        if px.isNull():
            fitts_toast.mostrar_toast(
                self, "NO SE PUDO TOMAR LA CAPTURA DE PANTALLA", exito=False)
            return
        self._cargar_pixmap(px)

    def _cargar_imagen(self):
        ruta, _ = QFileDialog.getOpenFileName(
            self, "Cargar imagen", "",
            "Imágenes (*.png *.jpg *.jpeg *.bmp *.webp)"
        )
        if ruta:
            px = QPixmap(ruta)
            if not px.isNull():
                self._cargar_pixmap(px)

    def _cargar_pixmap(self, pixmap):
        self._restaurar_tarea_editando()
        self._pixmap_activo = pixmap
        self._editando_idx  = None
        self.canvas.cargar_imagen(pixmap)
        self.btn_obj.setEnabled(True)
        self.btn_ini.setEnabled(True)
        self.config_actual = {}
        self._resetear_metricas()
        self.btn_guardar.setText("＋  Agregar Tarea")
        if hasattr(self, 'banner_edicion'):
            self.banner_edicion.hide()

    # ─────────────────────────────────────────────────────────
    #  MODOS CANVAS
    # ─────────────────────────────────────────────────────────
    def _modo_objetivo(self):
        if not self._pixmap_activo or self._pixmap_activo.isNull():
            fitts_toast.mostrar_toast(
                self, "NO HAY UNA IMAGEN CARGADA AÚN", exito=False)
            return
        self.canvas.activar_modo_objetivo()
        self._set_btn_activo(self.btn_obj, True)
        self._set_btn_activo(self.btn_ini, False)

    def _modo_inicio(self):
        if not self._pixmap_activo or self._pixmap_activo.isNull():
            fitts_toast.mostrar_toast(
                self, "NO HAY UNA IMAGEN CARGADA AÚN", exito=False)
            return
        self.canvas.activar_modo_inicio()
        self._set_btn_activo(self.btn_ini, True)
        self._set_btn_activo(self.btn_obj, False)

    def _limpiar_anotaciones(self):
        self.canvas.limpiar_anotaciones()
        self.config_actual = {}
        self._resetear_metricas()
        self._set_btn_activo(self.btn_obj, False)
        self._set_btn_activo(self.btn_ini, False)

    def _set_btn_activo(self, btn, activo):
        if activo:
            btn.setStyleSheet("background:#D32F2F;color:white;border-radius:6px;padding:10px 20px;font-weight:bold;font-size:14px;")
        else:
            btn.setStyleSheet("background:#212121;color:white;border-radius:6px;padding:10px 20px;font-weight:bold;font-size:14px;")

    # ─────────────────────────────────────────────────────────
    #  CALLBACK CANVAS
    # ─────────────────────────────────────────────────────────
    def _on_config_lista(self, cfg):
        self.config_actual = cfg
        self.m_A.set(f"{cfg['A']:.1f}")
        self.m_Wmen.set(f"{cfg['W']:.1f}")
        self.m_ID.set(f"{cfg['ID']:.4f}")
        self.m_MT.set(f"{cfg['mt_teorico']:.2f}")
        self._set_btn_activo(self.btn_obj, False)
        self._set_btn_activo(self.btn_ini, False)

    def _resetear_metricas(self):
        for m in [self.m_A, self.m_Wmen, self.m_ID, self.m_MT]:
            m.reset()

    # ─────────────────────────────────────────────────────────
    #  GUARDAR / EDITAR
    # ─────────────────────────────────────────────────────────
    def _guardar_tarea(self):
        nombre = self.inp_nombre.text().strip()
        if not nombre:
            fitts_toast.mostrar_toast(
                self, "POR FAVOR, DEFINE EL NOMBRE DE LA TAREA PARA GUARDAR SUS MÉTRICAS",
                exito=False)
            return
        if not self.config_actual or not self._pixmap_activo or self._pixmap_activo.isNull():
            fitts_toast.mostrar_toast(
                self, "POR FAVOR, DEFINE UN OBJETIVO Y POSICIÓN INICIAL PARA GUARDAR",
                exito=False)
            return
        descripcion = ""
        tarea_nombre = nombre
        c = self.config_actual
        tarea = {
            "nombre":      tarea_nombre,
            "descripcion": descripcion,
            "obj_x":      c["obj_x"], "obj_y":    c["obj_y"],
            "obj_w":      c["obj_w"], "obj_h":    c["obj_h"],
            "obj_cx":     c["obj_cx"],"obj_cy":   c["obj_cy"],
            "ini_x":      c["ini_x"], "ini_y":    c["ini_y"],
            "A":          round(c["A"], 2),
            "W":          round(c["W"], 2),
            "W_rect":     c["W_rect"],
            "angulo_deg": round(c["angulo_deg"], 2),
            "ID":         round(c["ID"], 4),
            "mt_teorico": round(c["mt_teorico"], 2),
        }

        if self._editando_idx is not None:
            idx = self._editando_idx
            # La tarea en edición está fuera del listado: se reinserta ahí
            self.tareas.insert(idx, tarea)
            self._pixmaps[idx] = self._pixmap_activo
            self._tarea_editando = None
            self._editando_idx = None
            if hasattr(self, 'banner_edicion'):
                self.banner_edicion.hide()
            self.btn_guardar.setText("＋  Agregar Tarea")
        else:
            new_idx = len(self.tareas)
            self.tareas.append(tarea)
            self._pixmaps[new_idx] = self._pixmap_activo

        self._refrescar_lista_tareas()
        self.inp_nombre.clear()
        self._limpiar_anotaciones()
        fitts_toast.mostrar_toast(self, "LA TAREA HA SIDO GUARDADA CON ÉXITO")

    def _restaurar_tarea_editando(self):
        """Devuelve la tarea en edición a su lugar sin perder datos."""
        if self._tarea_editando is None:
            return
        idx, tarea, px = self._tarea_editando
        self.tareas.insert(idx, tarea)
        self._pixmaps[idx] = px
        self._tarea_editando = None
        self._editando_idx = None
        if hasattr(self, 'banner_edicion'):
            self.banner_edicion.hide()
        self.btn_guardar.setText("＋  Agregar Tarea")
        self._refrescar_lista_tareas()

    def _editar_tarea(self, idx):
        if idx < 0 or idx >= len(self.tareas): return
        t = self.tareas[idx]
        px = self._pixmaps.get(idx)
        if px is None or px.isNull():
            fitts_toast.mostrar_toast(
                self, "ESTA TAREA NO TIENE IMAGEN CARGADA EN MEMORIA", exito=False)
            return
        if self._tarea_editando is not None:
            self._restaurar_tarea_editando()
        px.setDevicePixelRatio(1.0)

        # La tarea sale del listado TAREAS CONFIGURADAS mientras se edita
        self._tarea_editando = (idx, dict(t), px)
        self.tareas.pop(idx)
        self._pixmaps.pop(idx)
        self._refrescar_lista_tareas()

        self._editando_idx  = idx
        self._pixmap_activo = px
        self.canvas.cargar_imagen(
            px,
            rect_obj=QRect(t["obj_x"], t["obj_y"], t["obj_w"], t["obj_h"]),
            punto_ini=QPoint(t["ini_x"], t["ini_y"]),
        )
        self.btn_obj.setEnabled(True); self.btn_ini.setEnabled(True)
        self.banner_edicion.setText(f"✎  Editando: «{t['nombre']}»")
        self.banner_edicion.show()
        self.btn_guardar.setText("💾  Guardar Cambios")
        self.inp_nombre.setText(t["nombre"])
        self.canvas._emitir_si_lista()

    # ─────────────────────────────────────────────────────────
    #  LISTA DE TAREAS CONFIGURADAS (tarjetas)
    # ─────────────────────────────────────────────────────────
    def _crear_tarjeta_tarea(self, idx, t):
        """Tarjeta: cuadro con [nombre izq] ── [✎ editar ✕ eliminar der]."""
        tarj = QFrame()
        tarj.setObjectName("tarjeta_tarea")
        tarj.setStyleSheet(
            "QFrame#tarjeta_tarea {"
            "  background:#FFFFFF; border:1px solid #CCCCCC; border-radius:6px;"
            "}"
        )
        h = QHBoxLayout(tarj)
        h.setContentsMargins(10, 4, 4, 4)
        h.setSpacing(6)

        lbl = QLabel(t.get("nombre", f"Tarea {idx+1}"))
        lbl.setStyleSheet(
            "color:#000000; font-size:12px; font-weight:600;"
            "font-family:'Inter'; background:transparent; border:none;"
        )
        h.addWidget(lbl)

        h.addStretch()

        btn_ed = QPushButton("✎")
        btn_ed.setToolTip("Editar tarea")
        btn_ed.setStyleSheet(
            "background:#212121; color:#FFFFFF; border:none; border-radius:4px;"
            "padding:6px 10px; font-size:13px; font-weight:700;"
        )
        btn_ed.clicked.connect(lambda _=False, i=idx: self._editar_tarea(i))
        h.addWidget(btn_ed)

        btn_del = QPushButton("✕")
        btn_del.setToolTip("Eliminar tarea")
        btn_del.setStyleSheet(
            "background:#D32F2F; color:#FFFFFF; border:none; border-radius:4px;"
            "padding:6px 10px; font-size:13px; font-weight:700;"
        )
        btn_del.clicked.connect(lambda _=False, i=idx: self._eliminar_tarea(i))
        h.addWidget(btn_del)
        return tarj

    def _refrescar_lista_tareas(self):
        lay = self.lista_tareas_lay
        while lay.count():
            item = lay.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()
        n = len(self.tareas)
        if n == 0:
            vacio = QLabel("Sin tareas configuradas")
            vacio.setStyleSheet(
                f"color:{C['texto_ter']};font-size:11px;"
                f"font-family:'Inter';"
            )
            vacio.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lay.addWidget(vacio)
            return
        for i, t in enumerate(self.tareas):
            lay.addWidget(self._crear_tarjeta_tarea(i, t))
        lay.addStretch(1)

    def _eliminar_tarea(self, idx):
        if idx < 0 or idx >= len(self.tareas): return
        from PyQt6.QtWidgets import QDialog
        dlg = fitts_login.DialogoConfirmarEliminar(self.tareas[idx]['nombre'], self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        self.tareas.pop(idx)
        self._pixmaps.pop(idx, None)
        fitts_toast.mostrar_toast(self, "LA TAREA HA SIDO ELIMINADA CON ÉXITO")
        self._refrescar_lista_tareas()
        if self._editando_idx == idx:
            self._editando_idx = None
            self._tarea_editando = None
            if hasattr(self, 'banner_edicion'):
                self.banner_edicion.hide()
            self.btn_guardar.setText("＋  Agregar Tarea")

    # ─────────────────────────────────────────────────────────
    #  EXPORTAR
    # ─────────────────────────────────────────────────────────
    def _exportar_json(self):
        """Exporta el JSON local. Devuelve True si exportó, False si
        canceló el diálogo o falló la escritura."""
        if not self.tareas: return False
        self._restaurar_tarea_editando()
        ruta, _ = QFileDialog.getSaveFileName(
            self, "Guardar JSON", "tareas_fitts.json", "JSON (*.json)"
        )
        if not ruta: return False
        try:
            dir_j = os.path.dirname(ruta)
            guardadas = 0
            tareas_export = []
            for i, t in enumerate(self.tareas):
                tc     = dict(t)
                img_n  = f"captura_{i+1:02d}_{tc['nombre'][:20].replace(' ','_')}.png"
                img_p  = os.path.join(dir_j, img_n)
                px     = self._pixmaps.get(i)
                if px and not px.isNull():
                    px.save(img_p, "PNG")
                    guardadas += 1
                tc["imagen"] = img_n
                tc.pop("imagen_b64", None)   # no incluir b64 en el JSON local
                tareas_export.append(tc)

            with open(ruta, "w", encoding="utf-8") as f:
                json.dump({
                    "version":    "3.0",
                    "creado":     datetime.now().isoformat(),
                    "constantes": {"a": A_CONST, "b": B_CONST},
                    "modelo_W":   "smaller_of",
                    "nombre_conjunto": self.nombre_prueba,
                    "tareas":     tareas_export,
                }, f, ensure_ascii=False, indent=2)

            fitts_toast.mostrar_toast(
                self,
                f"JSON EXPORTADO CORRECTAMENTE\n{os.path.basename(ruta)}\n"
                f"Imágenes exportadas: {guardadas}")
            return True
        except Exception as ex:
            fitts_toast.mostrar_toast(
                self, f"ERROR AL EXPORTAR:\n{ex}", exito=False)
            return False

    def _exportar_y_guardar(self):
        """Paso 3 de la barra: exporta el JSON y, si la nube está activa,
        pregunta si también guarda el conjunto en MongoDB."""
        if not self.tareas or not self._pixmap_activo or self._pixmap_activo.isNull():
            fitts_toast.mostrar_toast(
                self, "PRIMERO CAPTURE O SUBA UNA IMAGEN Y DEFINA LAS TAREAS", exito=False)
            return
        self._restaurar_tarea_editando()
        if not self._exportar_json():
            return
        if self.mongo_activo:
            from PyQt6.QtWidgets import QDialog
            dlg = fitts_login.DialogoExportarMongo(self)
            if dlg.exec() == QDialog.DialogCode.Accepted:
                self._guardar_mongodb()


    # ─────────────────────────────────────────────────────────
    #  DIÁLOGO DE INICIO: ¿REGISTRAR O IMPORTAR?
    # ─────────────────────────────────────────────────────────
    def _mostrar_dialogo_inicio(self):
        """Muestra el diálogo inicial del Tester al abrir la ventana.
        Si la importación falla (canceló, JSON vacío o corrupto), vuelve a
        preguntar REGISTRAR O IMPORTAR hasta que cargue algo o vuelva al inicio."""
        from PyQt6.QtWidgets import QDialog
        if not hasattr(fitts_login, "DialogInicioTester"):
            self._iniciar_sesion()
            return

        while True:
            dlg = fitts_login.DialogInicioTester(self)
            resultado = dlg.exec()

            if resultado == QDialog.DialogCode.Rejected or dlg.eleccion is None:
                # ← volver al inicio: cierra el tester y reabre main
                self._volver_al_inicio()
                return

            if dlg.eleccion == "importar":
                if self._importar_json():
                    break          # conjunto cargado → dashboard
                continue           # canceló/falló → preguntar de nuevo

            # "registrar" → flujo completo de registro de prueba
            if not self._flujo_registrar_prueba():
                return             # canceló el nombre → volvió al inicio
            break

        self._iniciar_sesion()

    def _flujo_registrar_prueba(self):
        """Ventana REGISTRAR PRUEBA (nombre) + aviso de pasos superiores.
        Devuelve False si el usuario canceló (ya volvió al inicio)."""
        from PyQt6.QtWidgets import QDialog
        dlg = fitts_login.DialogoRegistrarPrueba(self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            self._volver_al_inicio()
            return False
        self.nombre_prueba  = dlg.nombre
        self.usuario_actual = dlg.nombre
        fitts_toast.mostrar_toast(
            self,
            "SIGA LOS PASOS DE LA PARTE SUPERIOR,\n"
            "PARA PODER GUARDAR LAS MÉTRICAS DE CADA TAREA")
        return True

    def _importar_json(self):
        """Abre un JSON exportado previamente y carga sus tareas en el tester.
        Devuelve True si importó, False si canceló el archivo o el JSON está
        vacío/corrupto."""
        ruta, _ = QFileDialog.getOpenFileName(
            self, "Importar conjunto JSON", "", "JSON (*.json)"
        )
        if not ruta:
            return False
        try:
            with open(ruta, "r", encoding="utf-8") as f:
                datos = json.load(f)
        except Exception:
            fitts_toast.mostrar_toast(
                self, "IMPORTE UN JSON QUE NO ESTE VACIO O CORRUPTO", exito=False)
            return False

        tareas_raw = datos.get("tareas", [])
        if not tareas_raw:
            fitts_toast.mostrar_toast(
                self, "IMPORTE UN JSON QUE NO ESTE VACIO O CORRUPTO", exito=False)
            return False

        self._restaurar_tarea_editando()
        dir_json = os.path.dirname(ruta)
        self.tareas.clear()
        self._pixmaps.clear()

        try:
            for i, t in enumerate(tareas_raw):
                self.tareas.append(t)
                # Intentar cargar la imagen referenciada
                px = QPixmap()
                # 1) imagen embebida en base64
                b64 = t.get("imagen_b64")
                if b64:
                    px.loadFromData(base64.b64decode(b64))
                # 2) ruta relativa al JSON
                if px.isNull():
                    img_rel = t.get("imagen", "")
                    if img_rel:
                        px = QPixmap(os.path.join(dir_json, img_rel))
                if not px.isNull():
                    self._pixmaps[i] = px

            self._refrescar_lista_tareas()

            # Identidad del tester = nombre del conjunto importado
            nombre_imp = datos.get("nombre_conjunto") or \
                os.path.splitext(os.path.basename(ruta))[0]
            self.nombre_prueba = nombre_imp
            self.usuario_actual = nombre_imp

            # Cargar la primera imagen en el canvas si existe
            if 0 in self._pixmaps:
                self._pixmap_activo = self._pixmaps[0]
                self.canvas.cargar_imagen(self._pixmaps[0])
                self.btn_obj.setEnabled(True)
                self.btn_ini.setEnabled(True)

            fitts_toast.mostrar_toast(
                self,
                f"SE IMPORTARON {len(self.tareas)} TAREA(S) DESDE EL JSON")
            return True

        except Exception as ex:
            fitts_toast.mostrar_toast(
                self, f"ERROR AL IMPORTAR:\n{ex}", exito=False)
            return False

    def _volver_al_inicio(self):
        """Cierra el Tester y reabre la pantalla de bienvenida."""
        self._salida_intencional = True
        try:
            from main import BienvenidaWindow, ESTILO as ESTILO_MAIN
            QApplication.instance().setStyleSheet(ESTILO_MAIN)
            self._bienvenida = BienvenidaWindow()
            self._bienvenida.showMaximized()
        except Exception:
            pass
        self.close()

    # ─────────────────────────────────────────────────────────
    #  CONEXIÓN MONGODB (sin inicio de sesión)
    # ─────────────────────────────────────────────────────────
    def _iniciar_sesion(self):
        """Conecta MongoDB sin login: la identidad del tester es el
        nombre del conjunto de prueba (creado_por = nombre del conjunto)."""
        if not MONGO_OK:
            return
        try:
            fitts_db.conectar()
            self.mongo_activo   = True
        except Exception as ex:
            fitts_toast.mostrar_toast(
                self, f"NO SE PUDO CONECTAR A MONGODB:\n{ex} — MODO LOCAL ACTIVADO",
                exito=False)

    def _guardar_mongodb(self):
        if not self.tareas or not self.mongo_activo:
            return
        from PyQt6.QtWidgets import QDialog
        nombre_conjunto = self.conjunto_cargado_nom if self._mongo_modo \
            else (self.nombre_prueba or "Conjunto sin nombre")
        tareas_mongo = []
        sin_imagen   = []
        for i, t in enumerate(self.tareas):
            tc = dict(t)
            tc.pop("imagen", None)          # clave local ya no es necesaria
            px = self._pixmaps.get(i)
            if px and not px.isNull():
                ba  = QByteArray()
                buf = QBuffer(ba)
                buf.open(QIODevice.OpenModeFlag.WriteOnly)
                px.save(buf, "PNG")
                buf.close()
                tc["imagen_b64"] = base64.b64encode(ba.data()).decode()
            else:
                sin_imagen.append(tc.get("nombre", "?"))
            tareas_mongo.append(tc)
        if sin_imagen:
            fitts_toast.mostrar_toast(
                self,
                "TAREAS SIN IMAGEN:\n" + ", ".join(sin_imagen),
                exito=False)
        try:
            cid = self.conjunto_cargado_id if self._mongo_modo else None
            fitts_db.guardar_conjunto(nombre_conjunto, tareas_mongo, nombre_conjunto, cid)
            self.usuario_actual       = nombre_conjunto
            self.nombre_prueba        = nombre_conjunto
            self.conjunto_cargado_nom = nombre_conjunto
            if self._mongo_modo:
                self._actualizar_banner_conjunto()

            # Ventana de éxito: REGISTRO DE CONJUNTO EXITOSO → volver al inicio
            dlg = fitts_login.DialogoRegistroExitoso(self)
            dlg.exec()
            self._volver_al_inicio()
        except Exception as ex:
            fitts_toast.mostrar_toast(
                self, f"NO SE PUDO GUARDAR EN MONGODB:\n{ex}", exito=False)


    # ─────────────────────────────────────────────────────────
    #  LIMPIAR DATOS
    # ─────────────────────────────────────────────────────────
    def _limpiar_datos(self):
        # La tarea en edición también se descarta: limpiar = borrar todo
        self._tarea_editando = None
        self._editando_idx   = None
        if hasattr(self, 'banner_edicion') and self.banner_edicion is not None:
            self.banner_edicion.hide()
        self.btn_guardar.setText("＋  Agregar Tarea")
        self.tareas = []
        self._refrescar_lista_tareas()
        self._mongo_modo            = False
        self.conjunto_cargado_id    = None
        self.conjunto_cargado_owner = None
        self.conjunto_cargado_nom   = ""
        self._pixmaps               = {}
        self.banner_conjunto.hide()

    # ─────────────────────────────────────────────────────────
    #  CARGAR CONJUNTO DESDE MONGODB (para editar)
    # ─────────────────────────────────────────────────────────
    def _cargar_conjunto_mongodb(self):
        if not MONGO_OK or not self.mongo_activo:
            return
        from PyQt6.QtWidgets import QDialog
        try:
            conjuntos = fitts_db.listar_conjuntos()
        except Exception as ex:
            fitts_toast.mostrar_toast(
                self, f"NO SE PUDO CONECTAR A MONGODB:\n{ex}", exito=False)
            return
        if not conjuntos:
            fitts_toast.mostrar_toast(
                self, "NO HAY CONJUNTOS GUARDADOS EN MONGODB", exito=False)
            return
        dlg = fitts_login.SelectorConjuntoDialog(conjuntos, self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        sel_id = dlg.conjunto_id_seleccionado
        if not sel_id:
            return
        try:
            conjunto = fitts_db.obtener_conjunto(sel_id)
        except Exception as ex:
            fitts_toast.mostrar_toast(
                self, f"NO SE PUDO CARGAR EL CONJUNTO:\n{ex}", exito=False)
            return

        self._restaurar_tarea_editando()
        self.tareas          = []
        self._pixmaps        = {}
        self.conjunto_cargado_id    = sel_id
        self.conjunto_cargado_owner = conjunto.get("creado_por", "")
        self.conjunto_cargado_nom   = conjunto.get("nombre", "")
        self._mongo_modo            = True

        for i, t in enumerate(conjunto.get("tareas", [])):
            tc  = dict(t)
            b64 = tc.get("imagen_b64", "")
            if not tc.get("imagen"):
                tc["imagen"] = tc.get("nombre", f"tarea_{i}")
            if b64:
                px = QPixmap()
                px.loadFromData(base64.b64decode(b64))
                self._pixmaps[i] = px if not px.isNull() else None
            else:
                self._pixmaps[i] = None
            self.tareas.append(tc)

        self._refrescar_lista_tareas()
        self._actualizar_banner_conjunto()

    def _actualizar_banner_conjunto(self):
        es_dueno = (self.usuario_actual == self.conjunto_cargado_owner)
        permiso  = "Propietario" if es_dueno else f"Solo lectura/edición — Propietario: {self.conjunto_cargado_owner}"
        self.banner_conjunto.setText(
            f"✏  Editando conjunto: «{self.conjunto_cargado_nom}»\n{permiso}"
        )
        self.banner_conjunto.show()
        QTimer.singleShot(4000, self.banner_conjunto.hide)

    # ─────────────────────────────────────────────────────────
    #  ELIMINAR CONJUNTO COMPLETO (solo dueño)
    # ─────────────────────────────────────────────────────────
    def _eliminar_conjunto_mongodb(self):
        if not self.conjunto_cargado_id:
            return
        if self.usuario_actual != self.conjunto_cargado_owner:
            fitts_toast.mostrar_toast(
                self, "SOLO EL PROPIETARIO DEL CONJUNTO PUEDE ELIMINARLO", exito=False)
            return
        from PyQt6.QtWidgets import QMessageBox
        resp = QMessageBox.question(
            self, "Eliminar conjunto",
            f"¿Eliminar el conjunto «{self.conjunto_cargado_nom}» de MongoDB?\n"
            "Esta acción no se puede deshacer.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if resp != QMessageBox.StandardButton.Yes:
            return
        try:
            fitts_db.eliminar_conjunto(self.conjunto_cargado_id)
            fitts_toast.mostrar_toast(
                self, "CONJUNTO «{self.conjunto_cargado_nom}» ELIMINADO DE MONGODB")
            self._limpiar_datos()
        except Exception as ex:
            fitts_toast.mostrar_toast(
                self, f"NO SE PUDO ELIMINAR DE MONGODB:\n{ex}", exito=False)


# ─────────────────────────────────────────────────────────────
#  MAIN
# ─────────────────────────────────────────────────────────────
def main():
    app = QApplication(sys.argv)
    app.setWindowIcon(icono_fitts())
    app.setStyleSheet(ESTILO)
    w = TesterWindow()
    w.showMaximized()
    w.arrancar()
    sys.exit(app.exec())


if __name__ == "__main__":
    import traceback
    try:
        main()
    except Exception:
        traceback.print_exc()
        input("Presiona Enter para cerrar...")