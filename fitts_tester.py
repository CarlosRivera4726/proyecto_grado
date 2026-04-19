"""
Fitts Lab — Módulo TESTER  v3
==============================
Rediseño completo:
  - Tema claro institucional (blanco, azul pizarrón, acentos ámbar)
  - Flujo de 3 pasos guiado visualmente en panel lateral izquierdo
  - Panel de métricas compacto integrado al flujo
  - Tabla mejorada con indicadores visuales por columna
  - W = proyección sobre eje del movimiento (MacKenzie 1992)
  - Edición: recargar captura y redibujar

Requiere: PyQt6
Instalar:  pip install PyQt6
"""

import sys, math, json, os, time, shutil, base64, tempfile
from datetime import datetime
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QFileDialog, QTableWidget, QTableWidgetItem,
    QFrame, QGroupBox, QHeaderView, QMessageBox, QLineEdit,
    QSizePolicy, QScrollArea, QAbstractItemView
)
from PyQt6.QtCore import Qt, QRect, QPoint, QSize, pyqtSignal, QTimer
from PyQt6.QtGui import (
    QPainter, QColor, QPen, QBrush, QFont, QPixmap,
    QScreen, QLinearGradient, QPainterPath
)

# ── MongoDB (opcional) ─────────────────────────────────────────
try:
    import fitts_db
    import fitts_login
    MONGO_OK = True
except ImportError:
    MONGO_OK = False

# ─────────────────────────────────────────────────────────────
#  MODELO
# ─────────────────────────────────────────────────────────────
A_CONST = 0
B_CONST = 237

def dist(x1, y1, x2, y2):
    return math.sqrt((x2-x1)**2 + (y2-y1)**2)

def w_proyectado(ow, oh, ix, iy, cx, cy):
    dx = cx - ix; dy = cy - iy
    d  = math.sqrt(dx*dx + dy*dy)
    if d == 0: return ow
    return ow * abs(dx/d) + oh * abs(dy/d)

def calc_ID(A, W):
    if W <= 0: return 0
    v = A/W + 1
    return math.log2(v) if v > 0 else 0

def calc_MT(A, W):
    return A_CONST + B_CONST * calc_ID(A, W)

# ─────────────────────────────────────────────────────────────
#  PALETA — Institucional claro
# ─────────────────────────────────────────────────────────────
C = dict(
    fondo        = "#F9FAFB",
    fondo_panel  = "#FFFFFF",
    fondo_sidebar= "#212121",
    fondo_card   = "#FFFFFF",
    fondo_input  = "#FFFFFF",
    borde        = "#E5E7EB",
    borde_fuerte = "#D1D5DB",
    azul         = "#D32F2F",   # Red
    azul_claro   = "#FEE2E2",
    azul_sidebar = "#B91C1C",
    naranja      = "#D32F2F",   
    verde        = "#2E7D32",   
    verde_claro  = "#E8F5E9",
    rojo         = "#212121",   # Black 
    rojo_claro   = "#424242",
    ambar        = "#F57C00",
    ambar_claro  = "#FFF3E0",
    texto        = "#111827",
    texto_sec    = "#6B7280",
    texto_ter    = "#9CA3AF",
    texto_inv    = "#FFFFFF",
    texto_sidebar= "#E0E0E0",
    paso_pend    = "#E0E0E0",
    paso_act     = "#D32F2F",
    paso_done    = "#212121",
    objetivo     = "#D32F2F",
    inicio_pt    = "#212121",
    linea_A      = "#757575",
    w_proj       = "#D32F2F",
    azul_marino  = "#283593",  # Dark Blue
    azul_header  = "#1A237E",
)

# ─────────────────────────────────────────────────────────────
#  ESTILOS QSS
# ─────────────────────────────────────────────────────────────
ESTILO = f"""
QMainWindow, QWidget {{
    background-color: {C['fondo']};
    color: {C['texto']};
    font-family: 'Segoe UI', Arial, sans-serif;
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
    font-family: 'Segoe UI', Arial, sans-serif;
}}
QLineEdit {{
    background: {C['fondo_input']};
    border: 1px solid {C['borde_fuerte']};
    border-radius: 6px;
    color: {C['texto']};
    padding: 10px 14px;
    font-size: 14px;
}}
QPushButton {{
    border-radius: 6px;
    padding: 10px 20px;
    font-size: 14px;
    font-weight: bold;
    border: none;
    background: #212121;
    color: white;
}}
QPushButton:hover {{ background: #424242; }}
QPushButton:disabled {{ background: #616161; color: #BDBDBD; }}
QPushButton#activo {{
    background: #D32F2F;
    color: white;
}}
QPushButton#activo:hover {{ background: #B71C1C; }}
QTableWidget {{
    background: {C['fondo_card']};
    border: 1px solid {C['borde']};
    border-radius: 6px;
    gridline-color: {C['borde']};
    color: {C['texto']};
}}
QTableWidget::item {{
    padding: 10px 12px;
    border: none;
}}
QTableWidget::item:selected {{
    background: {C['azul_claro']};
    color: {C['azul']};
}}
QHeaderView::section {{
    background: {C['fondo_card']};
    color: {C['texto']};
    padding: 12px 14px;
    border: none;
    border-bottom: 2px solid {C['borde']};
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
#  INDICADOR DE PASO (sidebar)
# ─────────────────────────────────────────────────────────────
ESTADO_PENDIENTE  = 0
ESTADO_ACTIVO     = 1
ESTADO_COMPLETADO = 2

class IndicadorPaso(QWidget):
    """Burbuja numerada + título + descripción para el panel de pasos."""

    def __init__(self, numero, titulo, descripcion, parent=None):
        super().__init__(parent)
        self.numero      = numero
        self.titulo      = titulo
        self.descripcion = descripcion
        self.estado      = ESTADO_PENDIENTE
        self.setFixedHeight(72)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def set_estado(self, estado):
        self.estado = estado
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        # Color según estado
        if self.estado == ESTADO_ACTIVO:
            burbuja_bg   = QColor(C['paso_act'])
            burbuja_txt  = QColor(C['texto_inv'])
            titulo_color = QColor("#FFFFFF")
            desc_color   = QColor("#93C5FD")
            # Fondo de fila activa
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(255, 255, 255, 18))
            p.drawRoundedRect(0, 4, self.width(), self.height()-8, 8, 8)
        elif self.estado == ESTADO_COMPLETADO:
            burbuja_bg   = QColor(C['paso_done'])
            burbuja_txt  = QColor(C['texto_inv'])
            titulo_color = QColor("#A7F3D0")
            desc_color   = QColor("#6EE7B7")
        else:
            burbuja_bg   = QColor(255, 255, 255, 30)
            burbuja_txt  = QColor(C['texto_sidebar'])
            titulo_color = QColor(C['texto_sidebar'])
            desc_color   = QColor("#64748B")

        # Burbuja
        p.setBrush(burbuja_bg)
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(16, (self.height()-36)//2, 36, 36)

        # Número o check
        p.setPen(burbuja_txt)
        if self.estado == ESTADO_COMPLETADO:
            p.setFont(QFont("Segoe UI", 14, QFont.Weight.Bold))
            p.drawText(QRect(16, (self.height()-36)//2, 36, 36),
                       Qt.AlignmentFlag.AlignCenter, "✓")
        else:
            p.setFont(QFont("Segoe UI", 13, QFont.Weight.Bold))
            p.drawText(QRect(16, (self.height()-36)//2, 36, 36),
                       Qt.AlignmentFlag.AlignCenter, str(self.numero))

        # Conector vertical (no para el último)
        if self.numero < 3:
            p.setPen(QPen(QColor(255, 255, 255, 40), 2))
            bx = 16 + 18
            by = (self.height()-36)//2 + 36
            p.drawLine(bx, by, bx, self.height())

        # Título
        p.setPen(titulo_color)
        f_titulo = QFont("Segoe UI", 12, QFont.Weight.Bold)
        p.setFont(f_titulo)
        p.drawText(QRect(64, (self.height()-36)//2 + 2,
                         self.width()-76, 18),
                   Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                   self.titulo)

        # Descripción
        p.setPen(desc_color)
        p.setFont(QFont("Segoe UI", 10))
        p.drawText(QRect(64, (self.height()-36)//2 + 20,
                         self.width()-76, 16),
                   Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                   self.descripcion)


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
            f"letter-spacing:1px;font-family:'Segoe UI',Arial,sans-serif;"
            f"border:none;"
        )

        self.lbl_v = QLabel("—")
        self.lbl_v.setStyleSheet(
            f"color:{color_val};font-size:19px;font-weight:700;"
            f"font-family:'Segoe UI',Arial,sans-serif;border:none;"
        )

        lbl_u = QLabel(unidad)
        lbl_u.setStyleSheet(
            f"color:{C['texto_ter']};font-size:10px;"
            f"font-family:'Segoe UI',Arial,sans-serif;border:none;"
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
            f"font-family:'Segoe UI',Arial,sans-serif;border:none;"
        )


# ─────────────────────────────────────────────────────────────
#  CANVAS DE CONFIGURACIÓN
# ─────────────────────────────────────────────────────────────
class CanvasConfig(QWidget):
    configuracion_lista = pyqtSignal(dict)
    paso_cambiado       = pyqtSignal(int)   # emite el paso actual (1 o 2)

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
        self.paso_cambiado.emit(1)

    def activar_modo_inicio(self):
        self.modo = self.MODO_INICIO
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.paso_cambiado.emit(2)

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
        W  = w_proyectado(ro.width(), ro.height(), ix, iy, cx, cy)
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
            p.setFont(QFont("Georgia", 14))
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
            f_tooltip = QFont("Segoe UI", 10)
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
            f_tooltip = QFont("Segoe UI", 10)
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
            p.setFont(QFont("Segoe UI", 9, QFont.Weight.Bold))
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
            p.setFont(QFont("Segoe UI", 9, QFont.Weight.Bold))
            p.drawText(la, Qt.AlignmentFlag.AlignCenter, f"A={A:.0f}px")
            # Etiqueta W_proj
            W = w_proyectado(ro.width(),ro.height(),
                             self.punto_inicio.x(),self.punto_inicio.y(),cx,cy)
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
            p.setFont(QFont("Segoe UI", 11, QFont.Weight.Bold))
            p.drawText(QRect(0, self.height()-bh, self.width(), bh),
                       Qt.AlignmentFlag.AlignCenter, txt)


# ─────────────────────────────────────────────────────────────
#  SIDEBAR DE PASOS
# ─────────────────────────────────────────────────────────────
class SidebarPasos(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedWidth(260)
        self.setStyleSheet(f"background:{C['fondo_sidebar']};")
        self._build()

    def _build(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)

        # Logo / título
        header = QWidget()
        header.setFixedHeight(80)
        header.setStyleSheet(
            f"background: qlineargradient(x1:0,y1:0,x2:1,y2:1,"
            f"stop:0 #1E3A5F, stop:1 #1E2D40);"
            f"border-bottom: 1px solid rgba(255,255,255,0.08);"
        )
        hl = QVBoxLayout(header)
        hl.setContentsMargins(20, 16, 20, 16)
        lbl_logo = QLabel("◈  Fitts Lab")
        lbl_logo.setStyleSheet(
            "color:white;font-size:18px;font-weight:700;"
            "font-family:'Segoe UI',sans-serif;letter-spacing:0.5px;"
            "background:transparent;"
        )
        lbl_sub = QLabel("Módulo Tester")
        lbl_sub.setStyleSheet(
            f"color:{C['texto_sidebar']};font-size:11px;"
            f"font-family:'Segoe UI',sans-serif;background:transparent;"
        )
        hl.addWidget(lbl_logo)
        hl.addWidget(lbl_sub)
        lay.addWidget(header)

        # Separador
        sep1 = QWidget(); sep1.setFixedHeight(1)
        sep1.setStyleSheet(f"background:rgba(255,255,255,0.06);")
        lay.addWidget(sep1)

        # Título sección pasos
        lbl_flujo = QLabel("FLUJO DE TRABAJO")
        lbl_flujo.setFixedHeight(36)
        lbl_flujo.setStyleSheet(
            f"color:#475569;font-size:10px;font-weight:700;"
            f"letter-spacing:1.5px;padding-left:20px;"
            f"font-family:'Segoe UI',sans-serif;background:transparent;"
        )
        lay.addWidget(lbl_flujo)

        # Pasos
        pasos_data = [
            (1, "Cargar Pantalla",   "Captura o abre una imagen"),
            (2, "Definir Objetivo",  "Arrastra para dibujar el rect."),
            (3, "Marcar Inicio",     "Clic en la pos. del mouse"),
        ]
        self.indicadores = []
        for n, t, d in pasos_data:
            ind = IndicadorPaso(n, t, d)
            self.indicadores.append(ind)
            lay.addWidget(ind)

        sep2 = QWidget(); sep2.setFixedHeight(1)
        sep2.setStyleSheet(f"background:rgba(255,255,255,0.06);margin:8px 0;")
        lay.addWidget(sep2)

        # Fórmulas
        lay.addWidget(self._formula_widget())

        lay.addStretch()

        # Info versión
        lbl_ver = QLabel("Ley de Fitts — ISO 9241-11:2018\nv3.0")
        lbl_ver.setStyleSheet(
            f"color:#334155;font-size:10px;padding:16px 20px;"
            f"font-family:'Segoe UI',sans-serif;background:transparent;"
        )
        lbl_ver.setAlignment(Qt.AlignmentFlag.AlignBottom)
        lay.addWidget(lbl_ver)

    def _formula_widget(self):
        w = QWidget()
        w.setStyleSheet(
            "background:rgba(255,255,255,0.04);"
            "border-radius:8px;margin:8px 12px;"
        )
        l = QVBoxLayout(w); l.setContentsMargins(14, 12, 14, 12); l.setSpacing(4)
        for txt, color in [
            ("MT = a + b · ID",        "#93C5FD"),
            ("ID = log₂(A / W + 1)",   "#A5F3FC"),
            ("W = w·|cosθ| + h·|sinθ|","#FCD34D"),
            ("a = 0   b = 237 ms/bit", "#94A3B8"),
        ]:
            lbl = QLabel(txt)
            lbl.setStyleSheet(
                f"color:{color};font-size:11px;"
                f"font-family:'Segoe UI',sans-serif;"
                f"background:transparent;"
            )
            l.addWidget(lbl)
        return w

    def set_paso(self, paso_activo, pasos_completos):
        """
        paso_activo: 1-3 (o 0 = ninguno)
        pasos_completos: set de números completados
        """
        for i, ind in enumerate(self.indicadores, start=1):
            if i in pasos_completos:
                ind.set_estado(ESTADO_COMPLETADO)
            elif i == paso_activo:
                ind.set_estado(ESTADO_ACTIVO)
            else:
                ind.set_estado(ESTADO_PENDIENTE)


# ─────────────────────────────────────────────────────────────
#  VENTANA PRINCIPAL
# ─────────────────────────────────────────────────────────────
class TesterWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Fitts Lab — Módulo Tester")
        self.setMinimumSize(1000, 640)

        self.tareas         = []
        self.config_actual  = {}
        self._pixmap_activo = None
        self._editando_idx  = None
        self._pasos_done    = set()
        self.usuario_actual = None
        self.mongo_activo   = False
        self.conjunto_cargado_id    = None
        self.conjunto_cargado_owner = None
        self.conjunto_cargado_nom   = ""
        self._mongo_modo            = False
        self._pixmaps_mongo         = {}

        self._build_ui()
        self._sync_pasos(0)
        self.showMaximized()
        self._iniciar_sesion()

    # ─────────────────────────────────────────────────────────
    def _build_ui(self):
        root_widget = QWidget()
        self.setCentralWidget(root_widget)

        # ═══════════════════════════════════════════════════════
        #  LAYOUT RAÍZ: 3 columnas fijas lado a lado
        #  [SIDEBAR 260px] | [CANVAS flexible] | [PANEL DER 360px]
        # ═══════════════════════════════════════════════════════
        root_lay = QHBoxLayout(root_widget)
        root_lay.setContentsMargins(0, 0, 0, 0)
        root_lay.setSpacing(0)

        # ── COL 1: SIDEBAR (fijo) ────────────────────────────


        # ── COL 2: CANVAS (se estira) ─────────────────────────
        col_canvas = QWidget()
        col_canvas.setStyleSheet(f"background:{C['fondo']};")
        ccl = QVBoxLayout(col_canvas)
        ccl.setContentsMargins(0, 0, 0, 0)
        ccl.setSpacing(0)
        root_lay.addWidget(col_canvas, 1)   # stretch=1 → ocupa todo el espacio restante



        # ── BREACRUMB TOP BAR ─────────────────────────
        breadcrumb_w = QWidget()
        breadcrumb_w.setFixedHeight(75)
        breadcrumb_w.setStyleSheet(
            f"background:{C['fondo_panel']};"
            f"border-bottom:1px solid {C['borde']};"
        )
        bcl = QHBoxLayout(breadcrumb_w)
        bcl.setContentsMargins(20, 0, 20, 0)
        bcl.setSpacing(10)

        # Fitts Lab Logo
        lbl_logo = QLabel("▣  Fitts Lab")
        lbl_logo.setStyleSheet(f"color: {C['texto']}; font-size: 16px; font-weight: bold; padding-right: 30px;")
        bcl.addWidget(lbl_logo)

        # Paso 1 (Capturar + Cargar)
        paso1_w = QWidget()
        paso1_lay = QHBoxLayout(paso1_w); paso1_lay.setContentsMargins(0,0,0,0); paso1_lay.setSpacing(10)
        self.btn_captura = QPushButton("📷 1. Capturar Pantalla")
        self.btn_captura.setStyleSheet("background:#212121;color:white;border-radius:6px;padding:10px 20px;font-weight:bold;font-size:14px;")
        self.btn_captura.clicked.connect(self._capturar_pantalla)
        paso1_lay.addWidget(self.btn_captura)
        
        self.btn_cargar = QPushButton("📁 1. Cargar Imag")
        self.btn_cargar.setStyleSheet("background:#212121;color:white;border-radius:6px;padding:10px 20px;font-weight:bold;font-size:14px;")
        self.btn_cargar.clicked.connect(self._cargar_imagen)
        paso1_lay.addWidget(self.btn_cargar)
        
        bcl.addWidget(paso1_w)

        flecha1 = QLabel("➔")
        flecha1.setStyleSheet(f"color:{C['borde_fuerte']}; font-size:24px; font-weight:bold; margin: 0 10px;")
        bcl.addWidget(flecha1)

        # Paso 2
        self.btn_obj = QPushButton("🎯 2. Definir Objetivo")
        self.btn_obj.setStyleSheet("background:#212121;color:white;border-radius:6px;padding:10px 20px;font-weight:bold;font-size:14px;")
        self.btn_obj.setEnabled(False)
        self.btn_obj.clicked.connect(self._modo_objetivo)
        bcl.addWidget(self.btn_obj)

        flecha2 = QLabel("➔")
        flecha2.setStyleSheet(f"color:{C['borde_fuerte']}; font-size:24px; font-weight:bold; margin: 0 10px;")
        bcl.addWidget(flecha2)

        # Paso 3
        self.btn_ini = QPushButton("📄 3. Posición Inicial")
        self.btn_ini.setStyleSheet("background:#212121;color:white;border-radius:6px;padding:10px 20px;font-weight:bold;font-size:14px;")
        self.btn_ini.setEnabled(False)
        self.btn_ini.clicked.connect(self._modo_inicio)
        bcl.addWidget(self.btn_ini)
        bcl.addStretch()
        self.lbl_usuario_t = QLabel("Sin sesión")
        self.lbl_usuario_t.setStyleSheet(
            f"color:{C['texto_sec']};font-size:12px;"
            f"font-family:'Segoe UI',sans-serif;"
        )
        bcl.addWidget(self.lbl_usuario_t)
        ccl.addWidget(breadcrumb_w)



        # Canvas — ocupa todo el espacio vertical restante
        self.canvas = CanvasConfig()
        self.canvas.configuracion_lista.connect(self._on_config_lista)
        self.canvas.paso_cambiado.connect(lambda n: self._sync_pasos(n))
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
        pdl.addWidget(lbl_met)

        lbl_met_sub = QLabel("W proyectado sobre eje del movimiento (MacKenzie 1992)")
        lbl_met_sub.setStyleSheet(
            f"font-size:10px;color:{C['texto_ter']};"
            f"font-family:'Segoe UI',sans-serif;"
        )
        lbl_met_sub.setWordWrap(True)
        pdl.addWidget(lbl_met_sub)

        # Grid 2×3 de tarjetas
        grid_m = QWidget()
        gml = QHBoxLayout(grid_m)
        gml.setContentsMargins(0, 0, 0, 0); 
        gml.setSpacing(8)
        col1 = QVBoxLayout(); col1.setSpacing(8)
        col2 = QVBoxLayout(); col2.setSpacing(8)

        self.m_A     = TarjetaMetrica("Distancia A",   "píxeles",  C['linea_A'])
        self.m_Wrect = TarjetaMetrica("W rect",        "px (ref)", C['texto_sec'])
        self.m_Wproj = TarjetaMetrica("W proyectado",  "píxeles",  C['naranja'])
        self.m_ang   = TarjetaMetrica("Ángulo θ",      "grados",   C['ambar'])
        self.m_ID    = TarjetaMetrica("Índice ID",     "bits",     C['azul'])
        self.m_MT    = TarjetaMetrica("MT Teórico",    "ms",       C['verde'])

        col1.addWidget(self.m_A)
        col1.addWidget(self.m_Wrect)
        col1.addWidget(self.m_ID)
        col2.addWidget(self.m_Wproj)
        col2.addWidget(self.m_ang)
        col2.addWidget(self.m_MT)
        gml.addLayout(col1); gml.addLayout(col2)
        pdl.addWidget(grid_m)

        # Separador
        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.HLine)
        sep.setStyleSheet(f"background:{C['borde']};max-height:1px;")
        pdl.addWidget(sep)

        # ── Guardar tarea ──
        lbl_guardar = QLabel("Guardar Tarea")
        lbl_guardar.setObjectName("header")
        pdl.addWidget(lbl_guardar)

        lbl_nombre = QLabel("Nombre de la tarea")
        lbl_nombre.setStyleSheet(
            f"font-size:11px;color:{C['texto_sec']};"
            f"font-family:'Segoe UI',sans-serif;"
        )
        pdl.addWidget(lbl_nombre)
        self.inp_nombre = QLineEdit()
        self.inp_nombre.setPlaceholderText("Ej: Botón Guardar - pantalla principal")
        pdl.addWidget(self.inp_nombre)

        lbl_desc = QLabel("Descripción de la tarea *")
        lbl_desc.setStyleSheet(
            f"font-size:11px;color:{C['texto_sec']};"
            f"font-family:'Segoe UI',sans-serif;"
        )
        pdl.addWidget(lbl_desc)
        self.inp_descripcion = QLineEdit()
        self.inp_descripcion.setPlaceholderText(
            "Ej: Haz clic en el botón Guardar ubicado en la barra superior"
        )
        pdl.addWidget(self.inp_descripcion)

        self.btn_guardar = QPushButton("Guardar Tarea")
        self.btn_guardar.setStyleSheet("background:#212121;color:white;border-radius:6px;padding:10px 20px;font-weight:bold;font-size:14px;")
        self.btn_guardar.setEnabled(False)
        self.btn_guardar.clicked.connect(self._guardar_tarea)
        pdl.addWidget(self.btn_guardar)

        # Banner de edición (oculto por defecto)
        self.banner_edicion = QLabel("")
        self.banner_edicion.setStyleSheet(
            f"background:{C['azul_claro']};color:{C['azul']};padding:8px 12px;"
            f"border-radius:4px;font-weight:bold;font-size:12px;"
            f"font-family:'Segoe UI',sans-serif;"
        )
        self.banner_edicion.hide()
        pdl.addWidget(self.banner_edicion)

        # Separador
        sep2 = QFrame()
        sep2.setFrameShape(QFrame.Shape.HLine)
        sep2.setStyleSheet(f"background:{C['borde']};max-height:1px;")
        pdl.addWidget(sep2)

        # ── Tabla ──
        lbl_tabla = QLabel("Tareas Configuradas")
        lbl_tabla.setObjectName("header")
        pdl.addWidget(lbl_tabla)

        self.tabla = QTableWidget(0, 5)
        self.tabla.setHorizontalHeaderLabels(["Nombre", "ID", "MT", "W", "A"])
        self.tabla.horizontalHeader().setSectionResizeMode(
            0, QHeaderView.ResizeMode.Stretch
        )
        for i in range(1, 5):
            self.tabla.horizontalHeader().setSectionResizeMode(
                i, QHeaderView.ResizeMode.ResizeToContents
            )
        self.tabla.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.tabla.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.tabla.setAlternatingRowColors(True)
        self.tabla.verticalHeader().setVisible(False)
        self.tabla.setShowGrid(False)
        self.tabla.itemSelectionChanged.connect(self._on_seleccion_tabla)
        self.tabla.setMinimumHeight(200)
        pdl.addWidget(self.tabla)

        # Botones de acción tabla
        f_tab_acc = QHBoxLayout()
        self.btn_editar = QPushButton("✎ Editar")
        self.btn_editar.setStyleSheet("background:#212121;color:white;border-radius:6px;padding:10px 20px;font-weight:bold;font-size:14px;")
        self.btn_editar.setEnabled(False)
        self.btn_editar.clicked.connect(self._editar_tarea)
        f_tab_acc.addWidget(self.btn_editar)

        self.btn_eliminar = QPushButton("✕ Eliminar")
        self.btn_eliminar.setStyleSheet("background:#D32F2F;color:white;border-radius:6px;padding:10px 20px;font-weight:bold;font-size:14px;")
        self.btn_eliminar.setEnabled(False)
        self.btn_eliminar.clicked.connect(self._eliminar_tarea)
        f_tab_acc.addWidget(self.btn_eliminar)
        pdl.addLayout(f_tab_acc)

        self.btn_exportar = QPushButton("📄 EXPORTAR REPORTE CSV")
        self.btn_exportar.setStyleSheet("background:#212121;color:white;border-radius:6px;padding:10px 20px;font-weight:bold;font-size:14px;")
        self.btn_exportar.setEnabled(False)
        self.btn_exportar.clicked.connect(self._exportar_json)

        self.btn_limpiar = QPushButton("Limpiar Datos")
        self.btn_limpiar.setStyleSheet("background:#212121;color:white;border-radius:6px;padding:10px 20px;font-weight:bold;font-size:14px;")
        self.btn_limpiar.clicked.connect(self._limpiar_datos)

        pdl.addWidget(self.btn_limpiar)
        pdl.addWidget(self.btn_exportar)

        # Banner conjunto cargado
        self.banner_conjunto = QLabel("")
        self.banner_conjunto.setStyleSheet(
            "background:#E8F5E9;color:#2E7D32;padding:8px 12px;"
            "border-radius:4px;font-weight:bold;font-size:12px;"
        )
        self.banner_conjunto.setWordWrap(True)
        self.banner_conjunto.hide()
        pdl.addWidget(self.banner_conjunto)

        # Fila MongoDB
        f_mongo = QHBoxLayout()
        self.btn_mongo = QPushButton("☁  Guardar en MongoDB")
        self.btn_mongo.setStyleSheet(
            "background:#1F6FEB;color:white;border-radius:6px;"
            "padding:10px 20px;font-weight:bold;font-size:14px;"
        )
        self.btn_mongo.setEnabled(False)
        self.btn_mongo.clicked.connect(self._guardar_mongodb)
        f_mongo.addWidget(self.btn_mongo)

        self.btn_cargar_conjunto = QPushButton("📂  Cargar")
        self.btn_cargar_conjunto.setStyleSheet(
            "background:#1F6FEB;color:white;border-radius:6px;"
            "padding:10px 16px;font-weight:bold;font-size:14px;"
        )
        self.btn_cargar_conjunto.setEnabled(False)
        self.btn_cargar_conjunto.clicked.connect(self._cargar_conjunto_mongodb)
        f_mongo.addWidget(self.btn_cargar_conjunto)
        pdl.addLayout(f_mongo)

        self.btn_eliminar_conjunto = QPushButton("🗑  Eliminar Conjunto Completo")
        self.btn_eliminar_conjunto.setStyleSheet(
            "background:#B71C1C;color:white;border-radius:6px;"
            "padding:10px 20px;font-weight:bold;font-size:13px;"
        )
        self.btn_eliminar_conjunto.setEnabled(False)
        self.btn_eliminar_conjunto.clicked.connect(self._eliminar_conjunto_mongodb)
        pdl.addWidget(self.btn_eliminar_conjunto)



    # ─────────────────────────────────────────────────────────
    #  SYNC PASOS SIDEBAR
    # ─────────────────────────────────────────────────────────
    def _sync_pasos(self, activo):
        if not hasattr(self, 'btn_obj'): return
        pass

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
        self._pixmap_activo = pixmap
        self._editando_idx  = None
        self.canvas.cargar_imagen(pixmap)
        self.btn_obj.setEnabled(True)
        self.btn_ini.setEnabled(True)
        self.config_actual = {}
        self._resetear_metricas()
        self.btn_guardar.setEnabled(False)
        self.btn_guardar.setText("＋  Agregar Tarea")
        if hasattr(self, 'banner_edicion'):
            self.banner_edicion.hide()
        self._pasos_done = {1}
        self._sync_pasos(2)

    # ─────────────────────────────────────────────────────────
    #  MODOS CANVAS
    # ─────────────────────────────────────────────────────────
    def _modo_objetivo(self):
        self.canvas.activar_modo_objetivo()
        self._set_btn_activo(self.btn_obj, True, C['objetivo'])
        self._set_btn_activo(self.btn_ini, False, C['inicio_pt'])

    def _modo_inicio(self):
        self.canvas.activar_modo_inicio()
        self._set_btn_activo(self.btn_ini, True, C['inicio_pt'])
        self._set_btn_activo(self.btn_obj, False, C['objetivo'])

    def _limpiar_anotaciones(self):
        self.canvas.limpiar_anotaciones()
        self.config_actual = {}
        self._resetear_metricas()
        self.btn_guardar.setEnabled(False)
        self._set_btn_activo(self.btn_obj, False, C['objetivo'])
        self._set_btn_activo(self.btn_ini, False, C['inicio_pt'])
        self._pasos_done -= {2, 3}
        self._sync_pasos(2 if self._pixmap_activo else 0)

    def _set_btn_activo(self, btn, activo, color):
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
        self.m_Wrect.set(str(cfg['W_rect']))
        self.m_Wproj.set(f"{cfg['W']:.1f}")
        self.m_ang.set(f"{cfg['angulo_deg']:.1f}")
        self.m_ID.set(f"{cfg['ID']:.4f}")
        self.m_MT.set(f"{cfg['mt_teorico']:.2f}")
        self.btn_guardar.setEnabled(True)
        self._set_btn_activo(self.btn_obj, False, C['objetivo'])
        self._set_btn_activo(self.btn_ini, False, C['inicio_pt'])
        self._pasos_done |= {2, 3}
        self._sync_pasos(0)

    def _resetear_metricas(self):
        for m in [self.m_A, self.m_Wrect, self.m_Wproj,
                  self.m_ang, self.m_ID, self.m_MT]:
            m.reset()

    # ─────────────────────────────────────────────────────────
    #  GUARDAR / EDITAR
    # ─────────────────────────────────────────────────────────
    def _guardar_tarea(self):
        if not self.config_actual or not self._pixmap_activo: return
        nombre      = self.inp_nombre.text().strip()
        descripcion = self.inp_descripcion.text().strip()
        if not descripcion:
            QMessageBox.warning(self, "Campo requerido",
                "La descripción de la tarea es obligatoria.")
            self.inp_descripcion.setFocus()
            return
        # Almacenar imagen: b64 en modo mongo, archivo local en modo normal
        if self._mongo_modo:
            fd, tmp_p = tempfile.mkstemp(suffix=".png")
            os.close(fd)
            self._pixmap_activo.save(tmp_p, "PNG")
            with open(tmp_p, "rb") as fimg:
                img_b64 = base64.b64encode(fimg.read()).decode()
            os.unlink(tmp_p)
        else:
            ts    = int(time.time())
            img_n = f"captura_{ts}.png"
            img_p = os.path.join(os.path.dirname(os.path.abspath(__file__)), img_n)
            self._pixmap_activo.save(img_p, "PNG")

        tarea_nombre = nombre or (
            self.tareas[self._editando_idx]["nombre"]
            if self._editando_idx is not None else f"Tarea {len(self.tareas)+1}"
        )
        c = self.config_actual
        tarea = {
            "nombre":      tarea_nombre,
            "descripcion": descripcion,
            "obj_x":      c["obj_x"],"obj_y":     c["obj_y"],
            "obj_w":      c["obj_w"],"obj_h":     c["obj_h"],
            "obj_cx":     c["obj_cx"],"obj_cy":   c["obj_cy"],
            "ini_x":      c["ini_x"],"ini_y":     c["ini_y"],
            "A":          round(c["A"],2),
            "W":          round(c["W"],2),
            "W_rect":     c["W_rect"],
            "angulo_deg": round(c["angulo_deg"],2),
            "ID":         round(c["ID"],4),
            "mt_teorico": round(c["mt_teorico"],2),
        }
        # Adjuntar referencia de imagen
        if self._mongo_modo:
            tarea["imagen_b64"] = img_b64
            tarea["imagen"] = tarea["nombre"]
        else:
            tarea["imagen"] = img_n

        if self._editando_idx is not None:
            idx = self._editando_idx
            self.tareas[idx] = tarea
            if self._mongo_modo:
                self._pixmaps_mongo[idx] = self._pixmap_activo
            self._editando_idx = None
            if hasattr(self, 'banner_edicion'):
                self.banner_edicion.hide()
            self.btn_guardar.setText("＋  Agregar Tarea")
        else:
            new_idx = len(self.tareas)
            self.tareas.append(tarea)
            if self._mongo_modo:
                self._pixmaps_mongo[new_idx] = self._pixmap_activo

        self._refrescar_tabla()
        self.inp_nombre.clear()
        self.inp_descripcion.clear()
        self.btn_guardar.setEnabled(False)
        if hasattr(self, 'btn_exportar'):
            self.btn_exportar.setEnabled(True)
        if hasattr(self, 'btn_mongo') and self.mongo_activo:
            self.btn_mongo.setEnabled(True)
        self._limpiar_anotaciones()
        self._pasos_done = set()
        self._sync_pasos(0)

    def _editar_tarea(self):
        fila = self.tabla.currentRow()
        if fila < 0: return
        t = self.tareas[fila]
        # Pixmap: desde dict mongo o desde archivo local
        if self._mongo_modo and fila in self._pixmaps_mongo:
            px = self._pixmaps_mongo[fila]
        else:
            img_p = os.path.join(os.path.dirname(os.path.abspath(__file__)), t.get("imagen", ""))
            px = QPixmap(img_p)
            if px.isNull():
                QMessageBox.warning(self, "Imagen no encontrada", f"No se encontró:\n{img_p}")
                return
        px.setDevicePixelRatio(1.0)
        self._editando_idx  = fila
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
        self.btn_guardar.setEnabled(True)
        self.inp_nombre.setText(t["nombre"])
        self.inp_descripcion.setText(t.get("descripcion", ""))
        self._pasos_done = {1, 2, 3}
        self._sync_pasos(0)
        self.canvas._emitir_si_lista()

    # ─────────────────────────────────────────────────────────
    #  TABLA
    # ─────────────────────────────────────────────────────────
    def _refrescar_tabla(self):
        self.tabla.setRowCount(0)
        for t in self.tareas:
            r = self.tabla.rowCount()
            self.tabla.insertRow(r)
            self.tabla.setRowHeight(r, 36)
            datos = [
                (t.get('nombre', f'Tarea {r+1}'), C['texto'], Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
                (f"{t['ID']:.2f}", C['texto'], Qt.AlignmentFlag.AlignCenter),
                (f"{t['mt_teorico']:.2f}s", C['texto'], Qt.AlignmentFlag.AlignCenter),
                (f"{t['W']:.0f}px", C['texto'], Qt.AlignmentFlag.AlignCenter),
                (f"{t['A']:.1f}px", C['texto'], Qt.AlignmentFlag.AlignCenter),
            ]
            for col,(v, color, align) in enumerate(datos):
                item = QTableWidgetItem(v)
                item.setTextAlignment(align)
                item.setForeground(QColor(color))
                f = QFont("Segoe UI", 12 if col==0 else 11)
                if col == 0: f.setWeight(QFont.Weight.Medium)
                item.setFont(f)
                self.tabla.setItem(r, col, item)

    def _on_seleccion_tabla(self):
        hay = self.tabla.currentRow() >= 0
        if hasattr(self, 'btn_editar'):
            self.btn_editar.setEnabled(hay)
        if hasattr(self, 'btn_eliminar'):
            self.btn_eliminar.setEnabled(hay)

    def _eliminar_tarea(self):
        fila = self.tabla.currentRow()
        if fila < 0: return
        resp = QMessageBox.question(
            self, "Eliminar tarea",
            f"¿Eliminar «{self.tareas[fila]['nombre']}»?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if resp == QMessageBox.StandardButton.Yes:
            self.tareas.pop(fila)
            self._refrescar_tabla()
            if not self.tareas and hasattr(self, 'btn_exportar'): self.btn_exportar.setEnabled(False)
            if self._editando_idx == fila:
                self._editando_idx = None
                if hasattr(self, 'banner_edicion'):
                    self.banner_edicion.hide()
                self.btn_guardar.setText("＋  Agregar Tarea")

    # ─────────────────────────────────────────────────────────
    #  EXPORTAR
    # ─────────────────────────────────────────────────────────
    def _exportar_json(self):
        if not self.tareas: return
        ruta, _ = QFileDialog.getSaveFileName(
            self, "Guardar JSON", "tareas_fitts.json", "JSON (*.json)"
        )
        if not ruta: return
        try:
            with open(ruta, "w", encoding="utf-8") as f:
                json.dump({
                    "version":    "3.0",
                    "creado":     datetime.now().isoformat(),
                    "constantes": {"a": A_CONST, "b": B_CONST},
                    "modelo_W":   "proyeccion_eje_movimiento",
                    "tareas":     self.tareas,
                }, f, ensure_ascii=False, indent=2)
            dir_j = os.path.dirname(ruta)
            copiadas = 0
            for t in self.tareas:
                src = os.path.join(os.path.dirname(os.path.abspath(__file__)), t["imagen"])
                dst = os.path.join(dir_j, t["imagen"])
                try:
                    if os.path.exists(src) and os.path.abspath(src) != os.path.abspath(dst):
                        shutil.copy2(src, dst); copiadas += 1
                except (PermissionError, OSError):
                    pass
            QMessageBox.information(
                self, "Exportado",
                f"✓ Guardado en:\n{ruta}\n\n"
                f"Imágenes copiadas: {copiadas}\n\n"
                f"Comparte la carpeta completa con el dispositivo del usuario.",
            )
        except Exception as ex:
            QMessageBox.warning(self, "Error al exportar", str(ex))


    # ─────────────────────────────────────────────────────────
    #  SESIÓN MONGODB
    # ─────────────────────────────────────────────────────────
    def _iniciar_sesion(self):
        if not MONGO_OK:
            return
        from PyQt6.QtWidgets import QDialog
        dlg = fitts_login.LoginDialog(self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        nombre = dlg.nombre
        try:
            fitts_db.login_usuario(nombre)
            self.usuario_actual = nombre
            self.mongo_activo   = True
            self.btn_mongo.setEnabled(len(self.tareas) > 0)
            self.btn_cargar_conjunto.setEnabled(True)
            self.lbl_usuario_t.setText(f"👤  {nombre}")
        except Exception as ex:
            from PyQt6.QtWidgets import QMessageBox
            QMessageBox.warning(
                self, "MongoDB",
                f"No se pudo conectar a MongoDB:\n{ex}\n\nModo local activado.",
            )

    def _guardar_mongodb(self):
        if not self.tareas or not self.mongo_activo:
            return
        from PyQt6.QtWidgets import QDialog, QMessageBox
        nombre_sugerido = self.conjunto_cargado_nom if self._mongo_modo else ""
        dlg = fitts_login.GuardarConjuntoDialog(nombre_sugerido, parent=self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        nombre_conjunto = dlg.nombre
        tareas_mongo = []
        for t in self.tareas:
            tc = dict(t)
            if "imagen_b64" not in tc:
                # Tarea local: leer imagen desde archivo
                img_p = os.path.join(os.path.dirname(os.path.abspath(__file__)), t.get("imagen", ""))
                if os.path.exists(img_p):
                    with open(img_p, "rb") as f:
                        tc["imagen_b64"] = base64.b64encode(f.read()).decode()
            tc.pop("imagen", None)
            tareas_mongo.append(tc)
        try:
            cid = self.conjunto_cargado_id if self._mongo_modo else None
            fitts_db.guardar_conjunto(nombre_conjunto, tareas_mongo, self.usuario_actual, cid)
            self.conjunto_cargado_nom = nombre_conjunto
            if self._mongo_modo:
                self._actualizar_banner_conjunto()
            QMessageBox.information(
                self, "Guardado",
                f"✓ Conjunto «{nombre_conjunto}» {'actualizado' if cid else 'guardado'} en MongoDB.",
            )
        except Exception as ex:
            QMessageBox.critical(self, "Error MongoDB", f"No se pudo guardar:\n{ex}")


    # ─────────────────────────────────────────────────────────
    #  LIMPIAR DATOS
    # ─────────────────────────────────────────────────────────
    def _limpiar_datos(self):
        self.tareas = []
        self.tabla.setRowCount(0)
        self._mongo_modo            = False
        self.conjunto_cargado_id    = None
        self.conjunto_cargado_owner = None
        self.conjunto_cargado_nom   = ""
        self._pixmaps_mongo         = {}
        self.banner_conjunto.hide()
        self.btn_eliminar_conjunto.setEnabled(False)
        self.btn_mongo.setText("☁  Guardar en MongoDB")
        self.btn_mongo.setEnabled(False)
        self.btn_exportar.setEnabled(False)

    # ─────────────────────────────────────────────────────────
    #  CARGAR CONJUNTO DESDE MONGODB (para editar)
    # ─────────────────────────────────────────────────────────
    def _cargar_conjunto_mongodb(self):
        if not MONGO_OK or not self.mongo_activo:
            return
        from PyQt6.QtWidgets import QDialog, QMessageBox
        try:
            conjuntos = fitts_db.listar_conjuntos()
        except Exception as ex:
            QMessageBox.critical(self, "Error MongoDB", f"No se pudo conectar:\n{ex}")
            return
        if not conjuntos:
            QMessageBox.information(self, "Sin datos",
                "No hay conjuntos guardados en MongoDB.")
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
            QMessageBox.critical(self, "Error MongoDB", f"No se pudo cargar:\n{ex}")
            return

        self.tareas             = []
        self._pixmaps_mongo     = {}
        self.tabla.setRowCount(0)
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
                self._pixmaps_mongo[i] = px if not px.isNull() else None
            else:
                self._pixmaps_mongo[i] = None
            self.tareas.append(tc)

        self._refrescar_tabla()
        self._actualizar_banner_conjunto()
        self.btn_mongo.setText("☁  Actualizar en MongoDB")
        self.btn_mongo.setEnabled(True)
        self.btn_exportar.setEnabled(bool(self.tareas))

        # Solo el dueño puede eliminar el conjunto
        es_dueno = (self.usuario_actual == self.conjunto_cargado_owner)
        self.btn_eliminar_conjunto.setEnabled(es_dueno)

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
            QMessageBox.warning(self, "Sin permiso",
                "Solo el propietario del conjunto puede eliminarlo.")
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
            QMessageBox.information(self, "Eliminado",
                f"✓ Conjunto «{self.conjunto_cargado_nom}» eliminado de MongoDB.")
            self._limpiar_datos()
        except Exception as ex:
            QMessageBox.critical(self, "Error MongoDB", f"No se pudo eliminar:\n{ex}")


# ─────────────────────────────────────────────────────────────
#  MAIN
# ─────────────────────────────────────────────────────────────
def main():
    app = QApplication(sys.argv)
    app.setStyleSheet(ESTILO)
    w = TesterWindow()
    w.showMaximized()
    sys.exit(app.exec())


if __name__ == "__main__":
    import traceback
    try:
        app = QApplication(sys.argv)
        app.setStyleSheet(ESTILO)
        w = TesterWindow()
        w.showMaximized()
        sys.exit(app.exec())
    except Exception as e:
        traceback.print_exc()
        input("Presiona Enter para cerrar...")