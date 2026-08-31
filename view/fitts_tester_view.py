"""
view/fitts_tester_view.py — Vista del Módulo Tester
===================================================
Maquetación visual, widgets, layouts y estilos para el módulo Tester.
No realiza llamadas a bases de datos ni lógica de negocio.
"""

import sys
import math
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QFileDialog, QFrame, QLineEdit,
    QSizePolicy, QScrollArea
)
from PyQt6.QtCore import Qt, QRect, QPoint, pyqtSignal, QTimer
from PyQt6.QtGui import (
    QPainter, QColor, QPen, QFont, QPixmap, QLinearGradient
)

import view.fitts_toast as fitts_toast
from view.fitts_icono import icono_fitts
from model.fitts_model import dist, w_menor, calc_ID, calc_MT

# ─────────────────────────────────────────────────────────────
#  PALETA — Dark Mode Profesional (Data-Dense Dashboard)
# ─────────────────────────────────────────────────────────────
C = dict(
    fondo        = "#0A0E17",
    fondo_panel  = "#111827",
    fondo_card   = "#1E293B",
    fondo_input  = "#1E293B",
    borde        = "#334155",
    borde_fuerte = "#475569",
    azul         = "#2563EB",
    azul_claro   = "#1E3A5F",
    naranja      = "#F97316",
    verde        = "#10B981",
    ambar        = "#F59E0B",
    texto        = "#F8FAFC",
    texto_sec    = "#94A3B8",
    texto_ter    = "#64748B",
    objetivo     = "#EF4444",
    inicio_pt    = "#3B82F6",
    linea_A      = "#6366F1",
    azul_header  = "#93C5FD",
)

# ─────────────────────────────────────────────────────────────
#  ESTILOS QSS
# ─────────────────────────────────────────────────────────────
ESTILO = f"""
QMainWindow, QWidget {{
    background-color: {C['fondo']};
    color: {C['texto']};
    font-family: 'Inter';
    font-size: 13px;
}}
QLabel {{
    color: {C['texto']};
    background: transparent;
}}
QLabel#header {{
    color: {C['azul_header']};
    font-size: 14px;
    font-weight: 700;
}}
QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox {{
    background: {C['fondo_input']};
    border: 1.5px solid {C['borde']};
    border-radius: 8px;
    color: {C['texto']};
    padding: 8px 12px;
    font-size: 13px;
    font-weight: 500;
}}
QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus {{
    border-color: {C['azul']};
    background-color: #0F172A;
}}
QComboBox::drop-down {{ border: none; padding-right: 8px; }}
QComboBox QAbstractItemView {{
    background-color: {C['fondo_card']};
    color: {C['texto']};
    selection-background-color: {C['azul']};
    border: 1px solid {C['borde']};
    border-radius: 6px;
}}
QPushButton {{
    border-radius: 8px;
    padding: 8px 18px;
    font-size: 13px;
    font-weight: 600;
    border: none;
    background: {C['azul']};
    color: white;
}}
QPushButton:hover {{ background: #3B82F6; }}
QPushButton:pressed {{ background: #1D4ED8; }}
QPushButton:disabled {{ background: {C['fondo_card']}; color: {C['texto_ter']}; border: 1px solid {C['borde']}; }}
QPushButton#activo {{
    background: {C['verde']};
    color: white;
}}
QPushButton#activo:hover {{ background: #059669; }}
QPushButton#secundario {{
    background: {C['fondo_card']};
    color: {C['texto']};
    border: 1px solid {C['borde']};
}}
QPushButton#secundario:hover {{ background: #334155; }}
QPushButton#peligro {{
    background: #DC2626;
    color: white;
}}
QPushButton#peligro:hover {{ background: #EF4444; }}
QTableWidget {{
    background: {C['fondo_card']};
    border: 1px solid {C['borde']};
    border-radius: 8px;
    gridline-color: {C['borde']};
    color: {C['texto']};
}}
QTableWidget::item {{
    padding: 8px 12px;
    border: none;
}}
QTableWidget::item:selected {{
    background: {C['azul_claro']};
    color: {C['texto']};
}}
QHeaderView::section {{
    background: #0F172A;
    color: {C['texto_sec']};
    padding: 10px 14px;
    border: none;
    border-bottom: 1px solid {C['borde']};
    font-weight: 700;
    font-size: 11px;
    letter-spacing: 0.5px;
}}
QScrollBar:vertical {{ background: {C['fondo_panel']}; width: 8px; border-radius: 4px; margin: 0; }}
QScrollBar::handle:vertical {{ background: {C['borde']}; border-radius: 4px; min-height: 30px; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QScrollBar:horizontal {{ background: {C['fondo_panel']}; height: 8px; border-radius: 4px; }}
QScrollBar::handle:horizontal {{ background: {C['borde']}; border-radius: 4px; }}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{ width: 0; }}
QMessageBox {{ background: {C['fondo_card']}; color: {C['texto']}; }}
QSplitter::handle {{ background: {C['borde']}; width: 1px; }}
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
                border: 1px solid {C['borde']};
                border-left: 3px solid {color_val};
                border-radius: 8px;
            }}
        """)
        self.setFixedHeight(76)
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
            f"color:{color_val};font-size:18px;font-weight:700;"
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
            f"color:{self._color};font-size:18px;font-weight:700;"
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
        self.setStyleSheet(
            f"background:{C['fondo_card']};border-radius:10px;"
            f"border:1px solid {C['borde']};"
        )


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
        self._tp.timeout.connect(lambda: [setattr(self, 'parpadeo', not self.parpadeo), self.update()])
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
        self._escalar()
        self.update()

    def _escalar(self):
        if not self.pixmap_original:
            return
        self.pixmap_scaled = self.pixmap_original.scaled(
            self.size(),
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        self.escala = self.pixmap_scaled.width() / self.pixmap_original.width()

    def _offset(self):
        if not self.pixmap_scaled:
            return QPoint(0, 0)
        return QPoint(
            (self.width()  - self.pixmap_scaled.width())  // 2,
            (self.height() - self.pixmap_scaled.height()) // 2,
        )

    def _a_orig(self, p):
        off = self._offset()
        return QPoint(int((p.x() - off.x()) / self.escala), int((p.y() - off.y()) / self.escala))

    def _a_w(self, x, y):
        off = self._offset()
        return QPoint(int(x * self.escala + off.x()), int(y * self.escala + off.y()))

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
        if not self.pixmap_original:
            return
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
            self.drag_act = e.position().toPoint()
            self.update()

    def mouseReleaseEvent(self, e):
        if self.arrastrando and self.modo == self.MODO_OBJETIVO:
            self.arrastrando = False
            p1 = self._a_orig(self.drag_ini)
            p2 = self._a_orig(e.position().toPoint())
            x, y = min(p1.x(), p2.x()), min(p1.y(), p2.y())
            w, h = abs(p2.x() - p1.x()), abs(p2.y() - p1.y())
            if w > 5 and h > 5:
                self.rect_objetivo = QRect(x, y, w, h)
            self._desactivar()
            self._emitir_si_lista()
        self.update()

    def _emitir_si_lista(self):
        if not (self.rect_objetivo and self.punto_inicio):
            return
        ro = self.rect_objetivo
        cx = ro.x() + ro.width() / 2
        cy = ro.y() + ro.height() / 2
        ix = self.punto_inicio.x()
        iy = self.punto_inicio.y()
        A  = dist(ix, iy, cx, cy)
        W  = w_menor(ro.width(), ro.height())
        ang = math.degrees(math.atan2(cy - iy, cx - ix))
        self.configuracion_lista.emit({
            "obj_x": ro.x(), "obj_y": ro.y(),
            "obj_w": ro.width(), "obj_h": ro.height(),
            "obj_cx": cx, "obj_cy": cy,
            "ini_x": ix, "ini_y": iy,
            "A": A, "W": W, "W_rect": ro.width(),
            "angulo_deg": ang,
            "ID": calc_ID(A, W), "mt_teorico": calc_MT(A, W),
        })

    # ── Pintura ──────────────────────────────────────────────
    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)

        if not self.pixmap_scaled:
            p.fillRect(self.rect(), QColor(C['fondo']))
            p.setPen(QPen(QColor(C['borde']), 1))
            paso = 32
            for x in range(0, self.width(), paso):
                p.drawLine(x, 0, x, self.height())
            for y in range(0, self.height(), paso):
                p.drawLine(0, y, self.width(), y)
            p.setPen(QColor(C['texto_ter']))
            p.setFont(QFont("Inter", 14))
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter,
                       "Captura o carga una pantalla\npara comenzar")
            return

        off = self._offset()
        p.fillRect(self.rect(), QColor(C['fondo']))
        p.drawPixmap(off, self.pixmap_scaled)

        shadow_pen = QPen(QColor(0, 0, 0, 30), 3)
        p.setPen(shadow_pen)
        p.drawRect(off.x(), off.y(), self.pixmap_scaled.width(), self.pixmap_scaled.height())

        if self.rect_objetivo:
            ro = self.rect_objetivo
            rw = QRect(
                int(ro.x() * self.escala + off.x()), int(ro.y() * self.escala + off.y()),
                int(ro.width() * self.escala), int(ro.height() * self.escala),
            )
            p.setPen(QPen(QColor(0, 0, 0, 100), 1))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRect(rw.adjusted(-1, -1, 1, 1))

            p.setPen(QPen(QColor(C['objetivo']), 1, Qt.PenStyle.SolidLine))
            p.setBrush(QColor(220, 38, 38, 15))
            p.drawRect(rw)

            txt = f"{ro.width()} × {ro.height()} px"
            f_tooltip = QFont("Inter", 10)
            f_tooltip.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 0.5)
            p.setFont(f_tooltip)
            fm = p.fontMetrics()
            tw = fm.horizontalAdvance(txt) + 16
            th = fm.height() + 10
            lbl_bg = QRect(rw.right() + 8, rw.bottom() + 8, tw, th)

            if lbl_bg.right() > self.width() - 10:
                lbl_bg.moveRight(rw.x() - 8)
            if lbl_bg.bottom() > self.height() - 10:
                lbl_bg.moveBottom(rw.y() - 8)

            p.setPen(QPen(QColor(255, 255, 255, 30), 1))
            p.setBrush(QColor(30, 30, 32, 230))
            p.drawRoundedRect(lbl_bg, 6, 6)

            p.setPen(QColor(240, 240, 240))
            p.drawText(lbl_bg, Qt.AlignmentFlag.AlignCenter, txt)

        if self.arrastrando:
            x = min(self.drag_ini.x(), self.drag_act.x())
            y = min(self.drag_ini.y(), self.drag_act.y())
            w = abs(self.drag_act.x() - self.drag_ini.x())
            h = abs(self.drag_act.y() - self.drag_ini.y())

            p.setPen(QPen(QColor(0, 0, 0, 100), 1))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRect(x - 1, y - 1, w + 2, h + 2)

            p.setPen(QPen(QColor(C['objetivo']), 1, Qt.PenStyle.SolidLine))
            p.setBrush(QColor(220, 38, 38, 15))
            p.drawRect(x, y, w, h)

            po = self._a_orig(self.drag_act)
            po2 = self._a_orig(self.drag_ini)
            aw = abs(po.x() - po2.x())
            ah = abs(po.y() - po2.y())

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

        if self.punto_inicio:
            iw = self._a_w(self.punto_inicio.x(), self.punto_inicio.y())
            if self.parpadeo:
                p.setPen(QPen(QColor(C['inicio_pt']), 2))
                p.setBrush(QColor(37, 99, 235, 20))
                p.drawEllipse(iw, 22, 22)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(C['inicio_pt']))
            p.drawEllipse(iw, 9, 9)
            p.setBrush(QColor("white"))
            p.drawEllipse(iw, 3, 3)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(C['inicio_pt']))
            lbl = QRect(iw.x() + 16, iw.y() - 11, 56, 20)
            p.drawRoundedRect(lbl, 4, 4)
            p.setPen(QColor("white"))
            p.setFont(QFont("Inter", 9, QFont.Weight.Bold))
            p.drawText(lbl, Qt.AlignmentFlag.AlignCenter, "INICIO")

        if self.rect_objetivo and self.punto_inicio:
            ro = self.rect_objetivo
            cx = ro.x() + ro.width() / 2
            cy = ro.y() + ro.height() / 2
            cw = self._a_w(cx, cy)
            iw = self._a_w(self.punto_inicio.x(), self.punto_inicio.y())

            p.setPen(QPen(QColor(C['linea_A']), 1.5, Qt.PenStyle.DashLine))
            p.drawLine(iw, cw)
            A = dist(self.punto_inicio.x(), self.punto_inicio.y(), cx, cy)
            mx = (iw.x() + cw.x()) // 2
            my = (iw.y() + cw.y()) // 2

            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(C['linea_A']))
            la = QRect(mx - 32, my - 24, 68, 18)
            p.drawRoundedRect(la, 4, 4)
            p.setPen(QColor("white"))
            p.setFont(QFont("Inter", 9, QFont.Weight.Bold))
            p.drawText(la, Qt.AlignmentFlag.AlignCenter, f"A={A:.0f}px")

            W = w_menor(ro.width(), ro.height())
            rw_rect = QRect(
                int(ro.x() * self.escala + off.x()),
                int(ro.y() * self.escala + off.y()),
                int(ro.width() * self.escala),
                int(ro.height() * self.escala),
            )
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(C['naranja']))
            lw = QRect(rw_rect.x(), rw_rect.bottom() + 6, 110, 18)
            p.drawRoundedRect(lw, 4, 4)
            p.setPen(QColor("white"))
            p.drawText(lw, Qt.AlignmentFlag.AlignCenter, f"W={W:.1f}px")

        if self.modo in (self.MODO_OBJETIVO, self.MODO_INICIO):
            txt = ("① Arrastra para dibujar el OBJETIVO"
                   if self.modo == self.MODO_OBJETIVO
                   else "② Haz clic para marcar el INICIO del mouse")
            color_borde = QColor(C['objetivo'] if self.modo == self.MODO_OBJETIVO else C['inicio_pt'])
            p.setPen(QPen(color_borde, 3))
            p.setBrush(Qt.BrushStyle.NoBrush)
            if self.pixmap_scaled:
                p.drawRect(off.x(), off.y(), self.pixmap_scaled.width(), self.pixmap_scaled.height())
            bh = 42
            p.setPen(Qt.PenStyle.NoPen)
            grad = QLinearGradient(0, self.height() - bh, 0, self.height())
            grad.setColorAt(0, QColor(0, 0, 0, 0))
            grad.setColorAt(1, QColor(0, 0, 0, 180))
            p.setBrush(grad)
            p.drawRect(0, self.height() - bh, self.width(), bh)
            p.setPen(QColor("white"))
            p.setFont(QFont("Inter", 11, QFont.Weight.Bold))
            p.drawText(QRect(0, self.height() - bh, self.width(), bh), Qt.AlignmentFlag.AlignCenter, txt)


# ─────────────────────────────────────────────────────────────
#  VISTA PRINCIPAL DEL TESTER (Widget puro de UI)
# ─────────────────────────────────────────────────────────────
class FittsTesterView(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setStyleSheet(ESTILO)
        self._build_ui()

    def _build_ui(self):
        root_lay = QHBoxLayout(self)
        root_lay.setContentsMargins(0, 0, 0, 0)
        root_lay.setSpacing(0)

        # ── Columna izquierda: Canvas + Breadcrumb ──
        col_canvas = QWidget()
        col_canvas.setStyleSheet(f"background:{C['fondo']};")
        ccl = QVBoxLayout(col_canvas)
        ccl.setContentsMargins(0, 0, 0, 0)
        ccl.setSpacing(0)
        root_lay.addWidget(col_canvas, 1)

        # Barra Breadcrumb superior
        breadcrumb_w = QWidget()
        breadcrumb_w.setFixedHeight(66)
        breadcrumb_w.setStyleSheet(
            f"background:{C['fondo_panel']};border-bottom:1px solid {C['borde']};"
        )
        bcl = QHBoxLayout(breadcrumb_w)
        bcl.setContentsMargins(18, 0, 18, 0)
        bcl.setSpacing(10)

        lbl_logo = QLabel()
        lbl_logo.setPixmap(icono_fitts().pixmap(40, 40))
        lbl_logo.setStyleSheet("padding-right: 16px;")
        bcl.addWidget(lbl_logo)

        lbl_title = QLabel("Módulo Tester")
        lbl_title.setStyleSheet(
            f"font-size:16px;font-weight:700;color:{C['texto']};padding-right:20px;"
        )
        bcl.addWidget(lbl_title)

        # Separador vertical
        sep_v = QFrame()
        sep_v.setFixedSize(1, 30)
        sep_v.setStyleSheet(f"background:{C['borde']};")
        bcl.addWidget(sep_v)
        bcl.addSpacing(10)

        # Paso 1
        paso1_w = QWidget()
        paso1_lay = QHBoxLayout(paso1_w)
        paso1_lay.setContentsMargins(0, 0, 0, 0)
        paso1_lay.setSpacing(8)
        self.btn_captura = QPushButton("📸  Captura de Pantalla")
        self.btn_captura.setStyleSheet(
            f"background:{C['fondo_card']};color:{C['texto']};border:1px solid {C['borde']};"
            "border-radius:7px;padding:7px 14px;font-weight:600;font-size:12px;"
        )
        paso1_lay.addWidget(self.btn_captura)

        self.btn_cargar = QPushButton("🖼  Subir Imagen")
        self.btn_cargar.setStyleSheet(
            f"background:{C['fondo_card']};color:{C['texto']};border:1px solid {C['borde']};"
            "border-radius:7px;padding:7px 14px;font-weight:600;font-size:12px;"
        )
        paso1_lay.addWidget(self.btn_cargar)
        bcl.addWidget(paso1_w)

        flecha1 = QLabel("›")
        flecha1.setStyleSheet(f"color:{C['texto_sec']}; font-size:22px; font-weight:bold; margin: 0 6px;")
        bcl.addWidget(flecha1)

        # Paso 2
        paso2_w = QWidget()
        paso2_lay = QHBoxLayout(paso2_w)
        paso2_lay.setContentsMargins(0, 0, 0, 0)
        paso2_lay.setSpacing(8)
        self.btn_obj = QPushButton("🎯  Definir Objetivo")
        self.btn_obj.setStyleSheet(
            f"background:{C['fondo_card']};color:{C['texto']};border:1px solid {C['borde']};"
            "border-radius:7px;padding:7px 14px;font-weight:600;font-size:12px;"
        )
        paso2_lay.addWidget(self.btn_obj)

        flecha2 = QLabel("›")
        flecha2.setStyleSheet(f"color:{C['texto_sec']}; font-size:22px; font-weight:bold; margin: 0 6px;")
        paso2_lay.addWidget(flecha2)

        self.btn_ini = QPushButton("⊙  Posición Inicial")
        self.btn_ini.setStyleSheet(
            f"background:{C['fondo_card']};color:{C['texto']};border:1px solid {C['borde']};"
            "border-radius:7px;padding:7px 14px;font-weight:600;font-size:12px;"
        )
        paso2_lay.addWidget(self.btn_ini)
        bcl.addWidget(paso2_w)

        bcl.addStretch()

        self.btn_ver_resultados = QPushButton("📊  Resultados de Usuarios")
        self.btn_ver_resultados.setStyleSheet(
            f"background:{C['azul']};color:white;border:none;"
            "border-radius:7px;padding:7px 14px;font-weight:700;font-size:12px;"
        )
        self.btn_ver_resultados.setToolTip("Ver y exportar las pruebas y métricas realizadas por los usuarios en MongoDB")
        bcl.addWidget(self.btn_ver_resultados)

        ccl.addWidget(breadcrumb_w)

        # Canvas
        self.canvas = CanvasConfig()
        ccl.addWidget(self.canvas, 1)

        # Divisor visual
        div_der = QWidget()
        div_der.setFixedWidth(1)
        div_der.setStyleSheet(f"background:{C['borde']};")
        root_lay.addWidget(div_der)

        # ── Columna derecha: Panel de control ──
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
                background: {C['borde']}; border-radius: 3px; min-height: 40px;
            }}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
        """)

        panel_der = QWidget()
        panel_der.setStyleSheet(f"background:{C['fondo_panel']};")
        pdl = QVBoxLayout(panel_der)
        pdl.setContentsMargins(18, 18, 14, 18)
        pdl.setSpacing(12)

        scroll_area.setWidget(panel_der)
        outer_lay.addWidget(scroll_area)
        root_lay.addWidget(panel_der_outer)

        # Métricas
        lbl_met = QLabel("Métricas Calculadas")
        lbl_met.setObjectName("header")
        lbl_met.setAlignment(Qt.AlignmentFlag.AlignCenter)
        pdl.addWidget(lbl_met)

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
        pdl.addWidget(grid_m)

        sep = QFrame()
        sep.setFixedHeight(1)
        sep.setStyleSheet(f"background:{C['borde']}; border:none;")
        pdl.addWidget(sep)

        # Guardar tarea
        lbl_nombre = QLabel("NOMBRE DE LA TAREA ACTUAL")
        lbl_nombre.setStyleSheet(f"font-size:10px;color:{C['texto_sec']};font-family:'Inter';font-weight:700;letter-spacing:0.8px;")
        pdl.addWidget(lbl_nombre)

        self.inp_nombre = QLineEdit()
        self.inp_nombre.setPlaceholderText("Ej: Botón Guardar - pantalla principal")
        pdl.addWidget(self.inp_nombre)

        self.btn_guardar = QPushButton("💾  GUARDAR MÉTRICAS DE LA TAREA")
        self.btn_guardar.setStyleSheet(
            f"background:{C['azul']};color:white;border-radius:8px;padding:10px 20px;font-weight:700;font-size:13px;border:none;"
        )
        pdl.addWidget(self.btn_guardar)

        # Banner edición
        self.banner_edicion = QLabel("")
        self.banner_edicion.setStyleSheet(
            f"background:#1E3A5F;color:{C['azul_header']};padding:8px 12px;"
            f"border-radius:6px;font-weight:600;font-size:12px;font-family:'Inter';"
            f"border:1px solid {C['azul']};"
        )
        self.banner_edicion.hide()
        pdl.addWidget(self.banner_edicion)

        sep2 = QFrame()
        sep2.setFixedHeight(1)
        sep2.setStyleSheet(f"background:{C['borde']}; border:none;")
        pdl.addWidget(sep2)

        # Caja tareas configuradas
        self.caja_tareas = QFrame()
        self.caja_tareas.setStyleSheet(
            f"QFrame{{background:{C['fondo_card']};border:1px solid {C['borde']};border-radius:8px;}}"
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

        self.banner_conjunto = QLabel("")
        self.banner_conjunto.setStyleSheet(
            "background:#E8F5E9;color:#2E7D32;padding:8px 12px;border-radius:4px;font-weight:bold;font-size:12px;"
        )
        self.banner_conjunto.setWordWrap(True)
        self.banner_conjunto.hide()
        caja_lay.addWidget(self.banner_conjunto)

        pdl.addWidget(self.caja_tareas, 1)

        sep_volver = QFrame()
        sep_volver.setFixedHeight(1)
        sep_volver.setStyleSheet(f"background:{C['borde']}; border:none;")
        pdl.addWidget(sep_volver)

        self.btn_exportar = QPushButton("EXPORTAR A JSON Y GUARDAR")
        self.btn_exportar.setStyleSheet(
            "background:#212121;color:white;border-radius:6px;padding:10px 20px;font-weight:bold;font-size:13px;"
        )
        pdl.addWidget(self.btn_exportar)

        self.btn_volver = QPushButton("← VOLVER AL INICIO")
        self.btn_volver.setStyleSheet(
            f"background:{C['fondo_panel']};color:{C['texto']};border:1px solid {C['borde']};border-radius:6px;padding:10px 20px;font-size:13px;font-weight:700;"
        )
        pdl.addWidget(self.btn_volver)

    def renderizar_lista_tareas(self, tareas, on_editar=None, on_eliminar=None):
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
                f"QFrame#tarjeta_tarea {{ background:{C['fondo_card']}; border:1px solid {C['borde']}; border-radius:6px; }}"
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
            btn_ed.setStyleSheet(
                f"background:{C['fondo_panel']}; color:{C['texto']}; border:1px solid {C['borde']}; border-radius:4px; padding:6px 10px; font-size:13px; font-weight:700;"
            )
            if on_editar:
                btn_ed.clicked.connect(lambda _=False, idx=i: on_editar(idx))
            h.addWidget(btn_ed)

            btn_del = QPushButton("✕")
            btn_del.setToolTip("Eliminar tarea")
            btn_del.setStyleSheet(
                "background:#D32F2F; color:#FFFFFF; border:none; border-radius:4px; padding:6px 10px; font-size:13px; font-weight:700;"
            )
            if on_eliminar:
                btn_del.clicked.connect(lambda _=False, idx=i: on_eliminar(idx))
            h.addWidget(btn_del)

            lay.addWidget(tarj)
        lay.addStretch(1)


# ─────────────────────────────────────────────────────────────
#  CONTENEDOR/DELEGADO PARA COMPATIBILIDAD CON TESTS
# ─────────────────────────────────────────────────────────────
from viewmodel.fitts_tester_vm import FittsTesterViewModel


class TesterWindow(QMainWindow):
    """
    Ventana que integra FittsTesterView y FittsTesterViewModel.
    Expone atributos para mantener total compatibilidad con tests y ejecución directa.
    """
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Módulo Tester")
        self.setWindowIcon(icono_fitts())
        self.setMinimumSize(1000, 640)

        # 1. Instanciar Vista pura
        self.vista = FittsTesterView(self)
        self.setCentralWidget(self.vista)

        # 2. Instanciar ViewModel y enlazar
        self.vm = FittsTesterViewModel(self.vista)

    # Delegación de propiedades para tests y compatibilidad
    @property
    def canvas(self): return self.vista.canvas
    @property
    def btn_captura(self): return self.vista.btn_captura
    @property
    def btn_cargar(self): return self.vista.btn_cargar
    @property
    def btn_obj(self): return self.vista.btn_obj
    @property
    def btn_ini(self): return self.vista.btn_ini
    @property
    def btn_guardar(self): return self.vista.btn_guardar
    @property
    def btn_exportar(self): return self.vista.btn_exportar
    @property
    def btn_volver(self): return self.vista.btn_volver
    @property
    def btn_ver_resultados(self): return self.vista.btn_ver_resultados
    @property
    def inp_nombre(self): return self.vista.inp_nombre
    @property
    def m_A(self): return self.vista.m_A
    @property
    def m_Wmen(self): return self.vista.m_Wmen
    @property
    def m_ID(self): return self.vista.m_ID
    @property
    def m_MT(self): return self.vista.m_MT
    @property
    def banner_edicion(self): return self.vista.banner_edicion
    @property
    def banner_conjunto(self): return self.vista.banner_conjunto
    @property
    def lista_tareas_lay(self): return self.vista.lista_tareas_lay

    # Delegación de estado del ViewModel
    @property
    def tareas(self): return self.vm.tareas
    @tareas.setter
    def tareas(self, v): self.vm.tareas = v

    @property
    def config_actual(self): return self.vm.config_actual
    @config_actual.setter
    def config_actual(self, v): self.vm.config_actual = v

    @property
    def _pixmap_activo(self): return self.vm._pixmap_activo
    @_pixmap_activo.setter
    def _pixmap_activo(self, v): self.vm._pixmap_activo = v

    @property
    def _editando_idx(self): return self.vm._editando_idx
    @_editando_idx.setter
    def _editando_idx(self, v): self.vm._editando_idx = v

    @property
    def usuario_actual(self): return self.vm.usuario_actual
    @usuario_actual.setter
    def usuario_actual(self, v): self.vm.usuario_actual = v

    @property
    def nombre_prueba(self): return self.vm.nombre_prueba
    @nombre_prueba.setter
    def nombre_prueba(self, v): self.vm.nombre_prueba = v

    @property
    def mongo_activo(self): return self.vm.mongo_activo
    @mongo_activo.setter
    def mongo_activo(self, v): self.vm.mongo_activo = v

    @property
    def conjunto_cargado_id(self): return self.vm.conjunto_cargado_id
    @conjunto_cargado_id.setter
    def conjunto_cargado_id(self, v): self.vm.conjunto_cargado_id = v

    @property
    def conjunto_cargado_owner(self): return self.vm.conjunto_cargado_owner
    @conjunto_cargado_owner.setter
    def conjunto_cargado_owner(self, v): self.vm.conjunto_cargado_owner = v

    @property
    def conjunto_cargado_nom(self): return self.vm.conjunto_cargado_nom
    @conjunto_cargado_nom.setter
    def conjunto_cargado_nom(self, v): self.vm.conjunto_cargado_nom = v

    @property
    def _mongo_modo(self): return self.vm._mongo_modo
    @_mongo_modo.setter
    def _mongo_modo(self, v): self.vm._mongo_modo = v

    @property
    def _pixmaps(self): return self.vm._pixmaps
    @_pixmaps.setter
    def _pixmaps(self, v): self.vm._pixmaps = v

    @property
    def _salida_intencional(self): return self.vm._salida_intencional
    @_salida_intencional.setter
    def _salida_intencional(self, v): self.vm._salida_intencional = v

    @property
    def _tarea_editando(self): return self.vm._tarea_editando
    @_tarea_editando.setter
    def _tarea_editando(self, v): self.vm._tarea_editando = v

    # Métodos delegados al ViewModel
    def arrancar(self): return self.vm.arrancar()
    def _cargar_pixmap(self, px): return self.vm._cargar_pixmap(px)
    def _guardar_tarea(self): return self.vm._guardar_tarea()
    def _editar_tarea(self, idx): return self.vm._editar_tarea(idx)
    def _restaurar_tarea_editando(self): return self.vm._restaurar_tarea_editando()
    def _eliminar_tarea(self, idx): return self.vm._eliminar_tarea(idx)
    def _exportar_json(self): return self.vm._exportar_json()
    def _importar_json(self): return self.vm._importar_json()
    def _guardar_mongodb(self): return self.vm._guardar_mongodb()
    def _iniciar_sesion(self): return self.vm._iniciar_sesion()
    def _limpiar_datos(self): return self.vm._limpiar_datos()
    def _limpiar_anotaciones(self): return self.vm._limpiar_anotaciones()
    def _modo_objetivo(self): return self.vm._modo_objetivo()
    def _modo_inicio(self): return self.vm._modo_inicio()
    def _exportar_y_guardar(self): return self.vm._exportar_y_guardar()
    def _flujo_registrar_prueba(self): return self.vm._flujo_registrar_prueba()
    def _abrir_historial_resultados(self): return self.vm._abrir_historial_resultados()
    def _volver_al_inicio(self):
        self.vm._salida_intencional = True
        self.close()
