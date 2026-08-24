"""
Fitts Lab — Módulo USUARIO
==========================
Flujo:
  1. Carga el archivo JSON generado por el Tester
  2. Muestra cada tarea sobre la captura de pantalla original
  3. El usuario ejecuta la tarea (clic inicial → clic en objetivo)
  4. La app registra MT real, trayectoria del mouse
  5. Muestra resultados: MT Teórico vs Real, ID, trayectoria dibujada

Requiere: PyQt6, Pillow
Instalar:  pip install PyQt6 Pillow
"""

import sys, math, json, os, time, tempfile, subprocess, base64
import numpy as np
from datetime import datetime
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QFileDialog,
    QFrame, QSizePolicy, QListWidget
)
from PyQt6.QtCore import Qt, QRect, QPoint, QPointF, pyqtSignal, QTimer, QSize
from PyQt6.QtGui import (
    QPainter, QColor, QPen, QFont, QPixmap, QCursor
)

# ── MongoDB (opcional) ─────────────────────────────────────────
try:
    import db as fitts_db
    import fitts_login
    import fitts_toast
    MONGO_OK = True
except ImportError:
    MONGO_OK = False

from fitts_icono import icono_fitts, icono_flecha_atras

from model import A_CONST, B_CONST, dist, calc_ID, calc_MT

# ─────────────────────────────────────────────────────────────
#  PALETA / ESTILOS
# ─────────────────────────────────────────────────────────────
C = dict(
    fondo="#D9D9D9", panel="#D9D9D9", card="#FFFFFF", borde="#000000",
    azul="#000000", azul_h="#333333", verde="#004E21", verde_h="#003616",
    rojo="#830000", amarillo="#000000", texto="#000000", texto_sec="#4E4E4E",
    objetivo="#000000", inicio="#000000", exito="#004E21",
    tray_inicio="#000000", tray_fin="#004E21", tray_fallo="#830000",
)

ESTILO = f"""
QMainWindow, QWidget {{
    background-color: {C['fondo']}; color: {C['texto']};
    font-family: 'Inter'; font-size: 13px;
}}
QLabel {{ color: {C['texto']}; background: transparent; }}
QPushButton {{
    border-radius: 8px; padding: 10px 20px;
    font-size: 13px; font-weight: 700;
    border: 3px solid {C['borde']}; background: #000000; color: white;
}}
QPushButton:hover {{ background: #333333; }}
QPushButton#azul  {{ background: {C['azul']};  color: white; }}
QPushButton#azul:hover  {{ background: {C['azul_h']}; }}
QPushButton#verde {{ background: {C['verde']}; color: white; }}
QPushButton#verde:hover {{ background: {C['verde_h']}; }}
QPushButton#rojo  {{ background: {C['rojo']};  color: white; }}
QPushButton#rojo:hover {{ background: #A00000; }}
QPushButton#gris  {{ background: {C['card']};  color: {C['texto']}; }}
QPushButton#gris:hover {{ background: #E0E0E0; }}
QPushButton:disabled {{ background: #D9D9D9; color: #B3B3B3; border: 3px solid #B3B3B3; }}
QTableWidget {{
    background: {C['card']}; border: 3px solid {C['borde']};
    border-radius: 8px; gridline-color: {C['borde']};
}}
QTableWidget::item {{ padding: 6px; }}
QTableWidget::item:selected {{ background: {C['azul']}; color: white; }}
QHeaderView::section {{
    background: {C['card']}; color: {C['texto']};
    padding: 8px; border: none; border-bottom: 3px solid {C['borde']};
    font-weight: 700; font-size: 11px;
}}
QGroupBox {{
    border: 1px solid {C['borde']}; border-radius: 8px;
    margin-top: 10px; padding-top: 8px;
    color: {C['texto_sec']}; font-weight: 700; font-size: 11px;
}}
QGroupBox::title {{ subcontrol-origin: margin; left: 12px; padding: 0 6px; }}
QListWidget {{
    background: {C['card']}; border: 3px solid {C['borde']};
    border-radius: 8px; color: {C['texto']};
}}
QListWidget::item {{ padding: 10px 14px; border-bottom: 2px solid {C['fondo']}; }}
QListWidget::item:selected {{ background: {C['azul']}; color: white; }}
QListWidget::item:hover {{ background: #F0F0F0; }}
QScrollBar:vertical {{
    background: {C['fondo']}; width: 10px; border-radius: 5px;
}}
QScrollBar::handle:vertical {{
    background: {C['borde']}; border-radius: 5px; min-height: 30px;
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
"""

# ─────────────────────────────────────────────────────────────
#  CANVAS DE PRUEBA (usuario ejecuta la tarea)
# ─────────────────────────────────────────────────────────────
class CanvasPrueba(QWidget):
    prueba_completada = pyqtSignal(dict)   # resultado completo

    FASE_ESPERA  = 0   # mostrando la tarea, esperando btn Iniciar
    FASE_INICIO  = 1   # usuario debe clic en punto inicial
    FASE_MOVER   = 2   # usuario se mueve al objetivo
    FASE_FIN     = 3   # terminó (éxito o fallo)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(640, 400)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.CrossCursor)

        self.pixmap_original = None
        self.pixmap_scaled   = None
        self.escala          = 1.0
        self.tarea           = None
        self.fase            = self.FASE_ESPERA

        self.t_inicio        = 0.0
        self.trayectoria     = []   # lista de (QPointF, timestamp) en coords originales
        self.tiempos_tray    = []   # timestamps paralelos
        self.mouse_w         = QPoint(0, 0)   # pos mouse en coords widget

        self.resultado       = None
        self._lock_mouse     = False
        self._lock_pos       = QPoint(0, 0)
        self.clics           = []
        self._visual_off     = True
        self.parpadeo        = True
        self._timer_p        = QTimer(self)
        self._timer_p.timeout.connect(self._tick_parpadeo)
        self._timer_p.start(500)
        self._timer_timeout  = QTimer(self)
        self._timer_timeout.setSingleShot(True)
        self._timer_timeout.timeout.connect(self._on_timeout)

    def _on_timeout(self):
        if self.fase == self.FASE_MOVER:
            self._finalizar_tarea(exito=False, timeout=True)

    def _tick_parpadeo(self):
        self.parpadeo = not self.parpadeo
        self.update()

    # ── Carga ────────────────────────────────────────────────
    def cargar_tarea(self, tarea: dict, pixmap: QPixmap):
        self.tarea           = tarea
        self.pixmap_original = pixmap
        self.fase            = self.FASE_ESPERA
        self.resultado       = None
        self.trayectoria     = []
        self.clics           = []
        self._lock_mouse     = False
        self._escalar()
        self.update()

    def iniciar_directo(self):
        """Mueve cursor al punto inicial y arranca el cronómetro sin clic previo."""
        if self.fase != self.FASE_ESPERA or not self.tarea:
            return
        ix, iy = self.tarea["ini_x"], self.tarea["ini_y"]
        iw = self._a_widget(ix, iy)
        QCursor.setPos(self.mapToGlobal(iw))
        self.t_inicio     = time.perf_counter()
        self.trayectoria  = [QPointF(ix, iy)]
        self.tiempos_tray = [self.t_inicio]
        self.clics        = []
        self._lock_mouse  = False
        self.resultado    = None
        self.fase         = self.FASE_MOVER
        self._timer_timeout.start(60000)
        self.update()

    def _escalar(self):
        if not self.pixmap_original: return
        self.pixmap_scaled = self.pixmap_original.scaled(
            self.size(),
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation
        )
        self.escala = self.pixmap_scaled.width() / self.pixmap_original.width()

    def resizeEvent(self, e):
        self._escalar(); self.update()

    def _offset(self):
        if not self.pixmap_scaled: return QPoint(0,0)
        return QPoint(
            (self.width()  - self.pixmap_scaled.width())  // 2,
            (self.height() - self.pixmap_scaled.height()) // 2
        )

    def _a_original(self, p: QPoint):
        off = self._offset()
        return QPointF((p.x()-off.x())/self.escala, (p.y()-off.y())/self.escala)

    def _a_widget(self, x, y):
        off = self._offset()
        return QPoint(int(x*self.escala+off.x()), int(y*self.escala+off.y()))

    def _finalizar_tarea(self, exito=False, timeout=False):
        if not self.tarea:
            return
        t_fin = time.perf_counter()
        tiempo_ms = (t_fin - self.t_inicio) * 1000 if self.t_inicio else 0
        A = self.tarea.get("A", 0)
        W = self.tarea.get("W", 0)
        ID = calc_ID(A, W)
        mt_t = calc_MT(A, W)
        self.resultado = {
            "nombre": self.tarea.get("nombre", ""),
            "exito": exito,
            "timeout": timeout,
            "A": A,
            "W": W,
            "ID": ID,
            "mt_teorico": mt_t,
            "mt_real": tiempo_ms,
            "delta": tiempo_ms - mt_t,
            "trayectoria": [(p.x(), p.y()) for p in self.trayectoria],
            "clic_x": 0,
            "clic_y": 0,
            "clics_posiciones": self.clics,
            "cantidad_clics": len(self.clics),
            "heatmap": None,
        }
        self.fase = self.FASE_FIN
        self._timer_timeout.stop()
        self.prueba_completada.emit(self.resultado)

    # ── Eventos mouse ────────────────────────────────────────
    def mouseMoveEvent(self, e):
        self.mouse_w = e.position().toPoint()
        if self._lock_mouse:
            QCursor.setPos(self.mapToGlobal(self._lock_pos))
            return
        if self.fase == self.FASE_MOVER:
            pt = self._a_original(self.mouse_w)
            self.trayectoria.append(pt)
            self.tiempos_tray.append(time.perf_counter())
        self.update()

    def mousePressEvent(self, e):
        if not self.tarea: return
        p = e.position().toPoint()
        po = self._a_original(p)

        if self.fase == self.FASE_MOVER:
            self.clics.append((po.x(), po.y()))
            
            # ¿Está en el objetivo?
            ox = self.tarea["obj_x"]; oy = self.tarea["obj_y"]
            ow = self.tarea["obj_w"]; oh = self.tarea["obj_h"]
            exito = (ox <= po.x() <= ox+ow) and (oy <= po.y() <= oy+oh)

            if exito:
                t_fin     = time.perf_counter()
                tiempo_ms = (t_fin - self.t_inicio) * 1000
                self.trayectoria.append(po)
                self.tiempos_tray.append(t_fin)

                A  = self.tarea["A"]
                W  = self.tarea["W"]
                ID = calc_ID(A, W)
                mt_t = calc_MT(A, W)

                self.resultado = {
                    "nombre":     self.tarea["nombre"],
                    "exito":      exito,
                    "A":          A,
                    "W":          W,
                    "ID":         ID,
                    "mt_teorico": mt_t,
                    "mt_real":    tiempo_ms,
                    "delta":      tiempo_ms - mt_t,
                    "trayectoria": [(p.x(), p.y()) for p in self.trayectoria],
                    "clic_x":     po.x(),
                    "clic_y":     po.y(),
                    "clics_posiciones": self.clics,
                    "cantidad_clics": len(self.clics),
                    "heatmap":    None,
                }
                # Generar mapa de calor
                hm_path = self._generar_heatmap()
                if hm_path:
                    self.resultado["heatmap"] = hm_path

                self.fase = self.FASE_FIN
                self.prueba_completada.emit(self.resultado)
            
            self.update()

    # ── Generación de heatmap ───────────────────────────────────────
    def _generar_heatmap(self):
        """Genera una imagen de mapa de calor basada en la trayectoria
        y el tiempo que el mouse permaneció en cada zona.
        Rojo = más tiempo, Verde = menos tiempo."""
        if not self.pixmap_original or len(self.trayectoria) < 2:
            return None

        orig_w = self.pixmap_original.width()
        orig_h = self.pixmap_original.height()

        # Escalar para rendimiento (max 600px de ancho)
        scale = min(1.0, 600.0 / orig_w)
        w = int(orig_w * scale)
        h = int(orig_h * scale)

        heat = np.zeros((h, w), dtype=np.float64)
        radio = max(12, int(25 * scale))  # radio de Gauss

        # Calcular tiempo entre puntos consecutivos
        for i in range(1, len(self.trayectoria)):
            px = self.trayectoria[i].x() * scale
            py = self.trayectoria[i].y() * scale
            dt = self.tiempos_tray[i] - self.tiempos_tray[i - 1]  # segundos

            # Coordenadas enteras
            cx, cy = int(px), int(py)
            x0 = max(0, cx - radio)
            x1 = min(w, cx + radio + 1)
            y0 = max(0, cy - radio)
            y1 = min(h, cy + radio + 1)

            # Splash gaussiano pesado por dt
            for yy in range(y0, y1):
                for xx in range(x0, x1):
                    d2 = (xx - cx)**2 + (yy - cy)**2
                    if d2 <= radio * radio:
                        val = dt * math.exp(-d2 / (2.0 * (radio / 2.5)**2))
                        heat[yy, xx] += val

        max_val = heat.max()
        if max_val <= 0:
            return None

        heat /= max_val  # normalizar a 0–1

        # Crear imagen RGBA con gradiente verde→amarillo→rojo
        from PIL import Image
        img_bg = self.pixmap_original.scaled(
            w, h,
            Qt.AspectRatioMode.IgnoreAspectRatio,
            Qt.TransformationMode.SmoothTransformation
        )
        # Convertir QPixmap a PIL
        buf = img_bg.toImage()
        buf = buf.convertToFormat(buf.Format.Format_RGBA8888)
        ptr = buf.bits()
        ptr.setsize(buf.sizeInBytes())
        bg_arr = np.frombuffer(ptr, dtype=np.uint8).reshape((h, w, 4)).copy()

        # Crear overlay de calor
        overlay = np.zeros((h, w, 4), dtype=np.uint8)
        for yy in range(h):
            for xx in range(w):
                v = heat[yy, xx]
                if v < 0.01:
                    continue
                # Gradiente: verde(0) → amarillo(0.5) → rojo(1)
                if v < 0.5:
                    t = v / 0.5
                    r_c = int(255 * t)
                    g_c = 255
                else:
                    t = (v - 0.5) / 0.5
                    r_c = 255
                    g_c = int(255 * (1 - t))
                alpha = int(min(200, 80 + 180 * v))
                overlay[yy, xx] = [r_c, g_c, 0, alpha]

        # Componer bg + overlay
        bg_pil = Image.fromarray(bg_arr, 'RGBA')
        ov_pil = Image.fromarray(overlay, 'RGBA')
        result = Image.alpha_composite(bg_pil, ov_pil)

        # Guardar en temp
        fd, path = tempfile.mkstemp(suffix='.png', prefix='heatmap_')
        os.close(fd)
        result.save(path)
        return path

    # ── Pintura ──────────────────────────────────────────────
    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), QColor(C['fondo']))

        if not self.pixmap_scaled or not self.tarea:
            p.setPen(QColor(C['texto_sec']))
            p.setFont(QFont("Inter", 13))
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter,
                       "Carga un archivo JSON para ver las tareas")
            return

        off = self._offset()
        p.drawPixmap(off, self.pixmap_scaled)

        if self._visual_off:
            return

        t = self.tarea

        # Objetivo — solo visible al finalizar (feedback post-tarea)
        if self.fase == self.FASE_FIN:
            ox = t["obj_x"]; oy = t["obj_y"]
            ow = t["obj_w"]; oh = t["obj_h"]
            rw = QRect(
                int(ox*self.escala+off.x()), int(oy*self.escala+off.y()),
                int(ow*self.escala),         int(oh*self.escala)
            )
            col_obj = QColor(
                C['exito'] if (self.resultado and self.resultado["exito"]) else C['rojo']
            )
            col_obj.setAlpha(255)
            p.setPen(QPen(col_obj, 2))
            p.setBrush(QColor(col_obj.red(), col_obj.green(), col_obj.blue(), 50))
            p.drawRect(rw)
            cx_w = rw.x()+rw.width()//2; cy_w = rw.y()+rw.height()//2
            p.setPen(QPen(col_obj, 1))
            p.drawLine(cx_w-10, cy_w, cx_w+10, cy_w)
            p.drawLine(cx_w, cy_w-10, cx_w, cy_w+10)

        # Trayectoria
        if len(self.trayectoria) >= 2:
            color_tray = QColor(C['tray_fin'] if (self.resultado and self.resultado["exito"])
                                else C['tray_fallo'] if self.resultado
                                else C['tray_inicio'])
            for i in range(1, len(self.trayectoria)):
                p0 = self.trayectoria[i-1]
                p1 = self.trayectoria[i]
                alpha_tray = int(80 + 170 * i / len(self.trayectoria))
                color_tray.setAlpha(alpha_tray)
                p.setPen(QPen(color_tray, 2))
                p.drawLine(
                    self._a_widget(p0.x(), p0.y()),
                    self._a_widget(p1.x(), p1.y())
                )

        # Punto de clic final
        if self.resultado:
            cw = self._a_widget(self.resultado["clic_x"], self.resultado["clic_y"])
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(C['exito'] if self.resultado["exito"] else C['rojo']))
            p.drawEllipse(cw, 6, 6)

        # Instrucción
        if self.fase == self.FASE_ESPERA:
            self._instruccion(p, "Presiona  ▶ Iniciar Tarea  para comenzar")
        elif self.fase == self.FASE_MOVER:
            self._instruccion(p, "② ¡Mueve al OBJETIVO y haz clic lo más rápido posible!")
        elif self.fase == self.FASE_FIN and self.resultado:
            exito = self.resultado["exito"]
            msg   = f"{'✓ ÉXITO' if exito else '✗ FALLO'} — MT Real: {self.resultado['mt_real']:.0f} ms  |  MT Teórico: {self.resultado['mt_teorico']:.0f} ms"
            color = C['exito'] if exito else C['rojo']
            self._instruccion(p, msg, color)

        # Cursor mientras se mueve
        if self.fase == self.FASE_MOVER:
            mw = self.mouse_w
            p.setPen(QPen(QColor(C['amarillo']), 1))
            p.drawLine(mw.x()-10, mw.y(), mw.x()+10, mw.y())
            p.drawLine(mw.x(), mw.y()-10, mw.x(), mw.y()+10)

    def _instruccion(self, p, texto, color=None):
        p.setBrush(QColor("#FFFFFF"))
        p.setPen(QPen(QColor(C['borde']), 2))
        p.drawRoundedRect(10, self.height()-44, self.width()-20, 34, 6, 6)
        p.setPen(QColor(color or C['texto']))
        p.setFont(QFont("Inter", 11, QFont.Weight.Bold))
        p.drawText(QRect(10, self.height()-44, self.width()-20, 34),
                   Qt.AlignmentFlag.AlignCenter, texto)


# ─────────────────────────────────────────────────────────────
#  TARJETA DE MÉTRICA
# ─────────────────────────────────────────────────────────────
class Metrica(QFrame):
    def __init__(self, titulo, unidad, color, parent=None):
        super().__init__(parent)
        self.setStyleSheet(f"QFrame{{background:{C['card']};border:1px solid {C['borde']};border-radius:10px;}}")
        lay = QVBoxLayout(self); lay.setSpacing(2); lay.setContentsMargins(12,10,12,10)
        t = QLabel(titulo.upper())
        t.setStyleSheet(f"color:{C['texto_sec']};font-size:10px;font-weight:700;letter-spacing:0.8px;border:none;background:transparent;")
        self.val = QLabel("—")
        self.val.setStyleSheet(f"color:{color};font-size:20px;font-weight:700;border:none;background:transparent;")
        u = QLabel(unidad)
        u.setStyleSheet(f"color:{C['texto_sec']};font-size:10px;border:none;background:transparent;")
        lay.addWidget(t); lay.addWidget(self.val); lay.addWidget(u)

    def set(self, v, color=None):
        self.val.setText(str(v))
        if color:
            self.val.setStyleSheet(f"color:{color};font-size:20px;font-weight:700;border:none;background:transparent;")


# ─────────────────────────────────────────────────────────────
#  VENTANA PRINCIPAL USUARIO
# ─────────────────────────────────────────────────────────────
class UsuarioWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Módulo Usuario")
        self.setWindowIcon(icono_fitts())
        self.setMinimumSize(960, 600)
        self.showMaximized()

        self.tareas      = []
        self.pixmaps     = {}    # nombre_imagen -> QPixmap
        self.idx_actual  = -1
        self.resultados  = []
        self.tareas_completadas = set()
        self.dir_json    = ""
        self.usuario_actual      = None
        self.mongo_activo        = False
        self.conjunto_actual_id  = None
        self.conjunto_actual_nom = ""
        self._salida_intencional = False

        self._build_ui()

    def arrancar(self):
        """Flujo inicial FUERA del constructor: abre el diálogo CARGAR DATOS;
        cancelar vuelve al inicio sin re-renderizar la pantalla."""
        self._abrir_carga_datos()

    def _abrir_carga_datos(self):
        """Diálogo CARGAR DATOS (JSON / MongoDB). Cancelar → volver al inicio."""
        from PyQt6.QtWidgets import QDialog
        dlg = fitts_login.DialogoCargarDatos(self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            self._volver_al_inicio()
            return
        dlg2 = fitts_login.DialogoRegistroUsuario(self)
        if dlg2.exec() != QDialog.DialogCode.Accepted:
            self._volver_al_inicio()
            return
        self.usuario_actual = dlg2.datos_usuario
        fitts_toast.mostrar_toast(self, "REGISTRO ÉXITOSO", exito=True)

        info = fitts_login.DialogoInfoTiempo(self)
        if info.exec() != QDialog.DialogCode.Accepted:
            self._volver_al_inicio()
            return

    def closeEvent(self, e):
        """X de la ventana del Usuario → volver a la pantalla de inicio."""
        if not getattr(self, "_salida_intencional", False):
            try:
                from main import BienvenidaWindow, ESTILO as ESTILO_MAIN
                QApplication.instance().setStyleSheet(ESTILO_MAIN)
                self._bienvenida = BienvenidaWindow()
                self._bienvenida.showMaximized()
            except Exception:
                pass
        e.accept()

    def _volver_al_inicio(self):
        """Cierra el Usuario y reabre la pantalla de bienvenida."""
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
    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(0,0,0,0); root.setSpacing(0)

        # Barra superior
        barra = QWidget()
        barra.setFixedHeight(54)
        barra.setStyleSheet(f"background:{C['panel']};border-bottom:3px solid {C['borde']};")
        bl = QHBoxLayout(barra); bl.setContentsMargins(20,0,20,0)
        ico = QLabel()
        ico.setPixmap(icono_fitts().pixmap(38, 38))
        tit = QLabel("Módulo Usuario"); tit.setStyleSheet(f"font-size:16px;font-weight:700;color:{C['texto']};")

        self.btn_volver_inicio = QPushButton(" VOLVER AL INICIO")
        self.btn_volver_inicio.setIcon(icono_flecha_atras(color="#000000"))
        self.btn_volver_inicio.setIconSize(QSize(18, 18))
        self.btn_volver_inicio.setObjectName("gris")
        self.btn_volver_inicio.clicked.connect(self._volver_al_inicio)

        # ── Widgets de flujos antiguos (ocultos hasta definir el nuevo flujo) ──
        self.btn_cargar = QPushButton("📂  Cargar JSON de Tareas")
        self.btn_cargar.setObjectName("azul")
        self.btn_cargar.clicked.connect(self._cargar_json)
        self.btn_cargar.setVisible(False)

        # Botones de reporte (habilitados al terminar todas las tareas)
        self.btn_csv = QPushButton("📊  GENERAR REPORTE CSV")
        self.btn_csv.setObjectName("azul")
        self.btn_csv.setEnabled(False)
        self.btn_csv.clicked.connect(self._exportar_csv)
        self.btn_csv.setVisible(False)

        self.btn_pdf = QPushButton("📄  GENERAR REPORTE PDF")
        self.btn_pdf.setObjectName("azul")
        self.btn_pdf.setEnabled(False)
        self.btn_pdf.clicked.connect(self._generar_pdf)
        self.btn_pdf.setVisible(False)

        # Botón toggle panel Tareas
        self.btn_toggle_tareas = QPushButton("📋  Ocultar Tareas")
        self.btn_toggle_tareas.setObjectName("gris")
        self.btn_toggle_tareas.clicked.connect(self._toggle_tareas)
        self.btn_toggle_tareas.setVisible(False)

        self.btn_mongo_u = QPushButton("☁  Cargar desde MongoDB")
        self.btn_mongo_u.setObjectName("azul")
        self.btn_mongo_u.clicked.connect(self._cargar_mongodb)
        self.btn_mongo_u.setVisible(False)

        self.lbl_usuario_u = QLabel("")
        self.lbl_usuario_u.setStyleSheet(
            f"color:{C['texto_sec']};font-size:12px;"
        )
        self.lbl_usuario_u.setVisible(False)

        bl.addWidget(ico); bl.addSpacing(8)
        bl.addWidget(tit); bl.addStretch()
        bl.addWidget(self.btn_csv)
        bl.addWidget(self.btn_pdf)
        bl.addWidget(self.btn_volver_inicio)
        root.addWidget(barra)

        # ── Área central: canvas + controles ──
        izq = QWidget(); izq.setMinimumWidth(500)
        izq_lay = QVBoxLayout(izq)
        izq_lay.setContentsMargins(16,16,8,16); izq_lay.setSpacing(10)

        # Métricas (ocultas, usadas internamente)
        self.m_A   = Metrica("Distancia A",   "px",  C['inicio'])
        self.m_W   = Metrica("Ancho W",       "px",  C['objetivo'])
        self.m_ID  = Metrica("Índice ID",     "bits",C['amarillo'])
        self.m_mtt = Metrica("MT Teórico",    "ms",  C['azul'])
        self.m_mtr = Metrica("MT Real",       "ms",  C['verde'])
        self.m_dif = Metrica("Δ (real−teór)", "ms",  C['amarillo'])
        for m in [self.m_A, self.m_W, self.m_ID, self.m_mtt, self.m_mtr, self.m_dif]:
            m.setVisible(False)

        # Canvas
        self.canvas = CanvasPrueba()
        self.canvas.prueba_completada.connect(self._on_resultado)
        izq_lay.addWidget(self.canvas, 1)

        # Controles inferiores (centrados)
        fila_ctrl = QHBoxLayout()
        fila_ctrl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.btn_iniciar = QPushButton("▶  Iniciar Tarea")
        self.btn_iniciar.setObjectName("verde")
        self.btn_iniciar.setEnabled(False)
        self.btn_iniciar.clicked.connect(self._iniciar_prueba)
        self.btn_repetir = QPushButton("↺  Repetir")
        self.btn_repetir.setObjectName("gris")
        self.btn_repetir.setEnabled(False)
        self.btn_repetir.clicked.connect(self._repetir)
        self.btn_siguiente = QPushButton("Siguiente →")
        self.btn_siguiente.setObjectName("azul")
        self.btn_siguiente.setEnabled(False)
        self.btn_siguiente.clicked.connect(self._siguiente_tarea)
        fila_ctrl.addWidget(self.btn_iniciar)
        fila_ctrl.addWidget(self.btn_repetir)
        fila_ctrl.addWidget(self.btn_siguiente)
        izq_lay.addLayout(fila_ctrl)

        root.addWidget(izq)

        # ── Lista de tareas (solo lógica, sin panel visual) ──
        self.panel_tareas = QWidget()
        self.lista_tareas = QListWidget()
        self.lista_tareas.currentRowChanged.connect(self._seleccionar_tarea)

    # ─────────────────────────────────────────────────────────
    #  CARGA DE JSON
    # ─────────────────────────────────────────────────────────
    def _cargar_json(self):
        """Carga un conjunto desde JSON local.
        True → cargado, False → fallo (toast ya mostrado), None → canceló."""
        ruta, _ = QFileDialog.getOpenFileName(
            self, "Abrir JSON de tareas", "", "JSON (*.json)"
        )
        if not ruta: return None
        self.dir_json = os.path.dirname(ruta)
        try:
            with open(ruta, encoding="utf-8") as f:
                data = json.load(f)
        except Exception:
            fitts_toast.mostrar_toast(
                self, "IMPORTE UN JSON QUE NO ESTE VACIO O CORRUPTO", exito=False)
            return False

        self.tareas    = data.get("tareas", [])
        if not self.tareas:
            fitts_toast.mostrar_toast(
                self, "IMPORTE UN JSON QUE NO ESTE VACIO O CORRUPTO", exito=False)
            return False
        self.pixmaps   = {}
        self.resultados= []
        self.tareas_completadas = set()
        self.idx_actual= -1
        self.lista_tareas.clear()
        self.btn_pdf.setEnabled(False)
        self.btn_csv.setEnabled(False)

        for t in self.tareas:
            img_path = os.path.join(self.dir_json, t["imagen"])
            px = QPixmap(img_path)
            self.pixmaps[t["imagen"]] = px if not px.isNull() else None
            self.lista_tareas.addItem(f"  {t['nombre']}")

        if self.tareas:
            self.lista_tareas.setCurrentRow(0)
        return True

    # ─────────────────────────────────────────────────────────
    #  NAVEGACIÓN DE TAREAS
    # ─────────────────────────────────────────────────────────
    def _seleccionar_tarea(self, idx):
        if idx < 0 or idx >= len(self.tareas): return
        self.idx_actual = idx
        tarea = self.tareas[idx]
        px    = self.pixmaps.get(tarea["imagen"])
        if px:
            self.canvas.cargar_tarea(tarea, px)
        self.btn_iniciar.setEnabled(True)
        self.btn_repetir.setEnabled(False)
        self.btn_siguiente.setEnabled(False)
        self._actualizar_metricas(tarea)
        self.m_mtr.set("—"); self.m_dif.set("—")

    def _actualizar_metricas(self, t):
        self.m_A.set(f"{t['A']:.0f}")
        self.m_W.set(str(t['W']))
        self.m_ID.set(f"{t['ID']:.3f}")
        self.m_mtt.set(f"{t['mt_teorico']:.1f}")

    def _toggle_tareas(self):
        visible = self.panel_tareas.isVisible()
        self.panel_tareas.setVisible(not visible)
        if visible:
            self.btn_toggle_tareas.setText("📋  Mostrar Tareas")
        else:
            self.btn_toggle_tareas.setText("📋  Ocultar Tareas")

    def _iniciar_prueba(self):
        if self.idx_actual < 0:
            return
        self.btn_iniciar.setEnabled(False)
        self.btn_repetir.setEnabled(False)
        self.btn_siguiente.setEnabled(False)

        tarea = self.tareas[self.idx_actual]
        # Mover mouse a posición inicial
        ix, iy = tarea["ini_x"], tarea["ini_y"]
        iw = self.canvas._a_widget(ix, iy)
        QCursor.setPos(self.canvas.mapToGlobal(iw))

        # Mostrar contador de 3 segundos
        from fitts_login import DescripcionCountdownDialog
        from PyQt6.QtWidgets import QDialog
        dlg = DescripcionCountdownDialog(
            tarea.get("nombre", ""),
            tarea.get("descripcion", ""),
            segundos=3,
            parent=self
        )
        if dlg.exec() != QDialog.DialogCode.Accepted:
            self.btn_iniciar.setEnabled(True)
            return

        self.canvas.iniciar_directo()

    def _repetir(self):
        idx = self.idx_actual
        if idx >= 0:
            self._seleccionar_tarea(idx)
            self._iniciar_prueba()

    def _siguiente_tarea(self):
        siguiente = self.idx_actual + 1
        if siguiente < len(self.tareas):
            self.lista_tareas.setCurrentRow(siguiente)
        else:
            from PyQt6.QtWidgets import QDialog
            dlg = fitts_login.DialogoFinalizado(self)
            if dlg.exec() == QDialog.DialogCode.Accepted:
                self.btn_csv.setVisible(True)
                self.btn_pdf.setVisible(True)
                self.btn_csv.setEnabled(True)
                self.btn_pdf.setEnabled(True)

    # ─────────────────────────────────────────────────────────
    #  RESULTADO
    # ─────────────────────────────────────────────────────────
    def _on_resultado(self, res: dict):
        self.resultados.append(res)
        self.tareas_completadas.add(self.idx_actual)
        self._actualizar_botones_reporte()
        self.m_mtr.set(f"{res['mt_real']:.0f}",
                       C['exito'] if res['exito'] else C['rojo'])
        dif = res['delta']
        self.m_dif.set(f"{dif:+.0f}",
                       C['exito'] if dif <= 0 else C['amarillo'])
        self.btn_repetir.setEnabled(True)
        self.btn_siguiente.setEnabled(True)
        if res.get("timeout"):
            from PyQt6.QtWidgets import QDialog
            dlg = fitts_login.DialogoTiempoAgotado(self)
            dlg.exec()


        # Guardar resultado en MongoDB si hay sesión activa
        if self.mongo_activo and self.conjunto_actual_id:
            try:
                resultado_clean = {
                    k: v for k, v in res.items()
                    if k not in ("heatmap", "trayectoria")
                }
                fitts_db.guardar_resultado(
                    self.conjunto_actual_id,
                    self.conjunto_actual_nom,
                    self.usuario_actual,
                    resultado_clean,
                )
            except Exception:
                pass

        # Marcar tarea completada en la lista
        item_lista = self.lista_tareas.item(self.idx_actual)
        if item_lista:
            icono = "✓ " if res['exito'] else "✗ "
            nombre = self.tareas[self.idx_actual]['nombre']
            item_lista.setText(f"  {icono}{nombre}")
            item_lista.setForeground(
                QColor(C['exito'] if res['exito'] else C['rojo'])
            )


    # ─────────────────────────────────────────────────────────
    #  SESIÓN MONGODB
    # ─────────────────────────────────────────────────────────
    def _iniciar_sesion(self):
        if not MONGO_OK:
            return
        from PyQt6.QtWidgets import QDialog
        dlg = fitts_login.LoginDialog(self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            self._volver_al_inicio()
            return
        datos_usuario = dlg.datos_usuario
        try:
            fitts_db.login_usuario(datos_usuario)
            self.usuario_actual = f"{datos_usuario.get('nombre', '')} {datos_usuario.get('apellido', '')}".strip()
            self.mongo_activo   = True
            self.lbl_usuario_u.setText(f"👤  {self.usuario_actual}")
        except Exception as ex:
            fitts_toast.mostrar_toast(
                self, f"NO SE PUDO CONECTAR A MONGODB:\n{ex} — MODO LOCAL ACTIVADO",
                exito=False)

    def _cargar_mongodb(self):
        """Carga un conjunto desde MongoDB.
        True → cargado, False → fallo (toast ya mostrado), None → canceló."""
        if not MONGO_OK:
            fitts_toast.mostrar_toast(self, "MONGODB NO DISPONIBLE", exito=False)
            return False
        from PyQt6.QtWidgets import QDialog
        try:
            conjuntos = fitts_db.listar_conjuntos()
        except Exception:
            fitts_toast.mostrar_toast(self, "MONGODB NO DISPONIBLE", exito=False)
            return False
        if not conjuntos:
            fitts_toast.mostrar_toast(
                self, "NO HAY CONJUNTOS DE PRUEBA GUARDADOS EN MONGODB", exito=False)
            return False
        dlg = fitts_login.SelectorConjuntoDialog(conjuntos, self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return None
        sel_id = dlg.conjunto_id_seleccionado
        if not sel_id:
            return None
        try:
            conjunto = fitts_db.obtener_conjunto(sel_id)
        except Exception:
            fitts_toast.mostrar_toast(self, "MONGODB NO DISPONIBLE", exito=False)
            return False

        self.tareas     = []
        self.pixmaps    = {}
        self.resultados = []
        self.tareas_completadas = set()
        self.idx_actual = -1
        self.conjunto_actual_id  = sel_id
        self.conjunto_actual_nom = conjunto.get("nombre", "")
        self.lista_tareas.clear()
        self.btn_pdf.setEnabled(False)
        self.btn_csv.setEnabled(False)

        for t in conjunto.get("tareas", []):
            tc  = dict(t)
            b64 = tc.pop("imagen_b64", "")
            key = tc.get("nombre", f"tarea_{len(self.tareas)}")
            tc["imagen"] = key
            if b64:
                px = QPixmap()
                px.loadFromData(base64.b64decode(b64))
                self.pixmaps[key] = px if not px.isNull() else None
            else:
                self.pixmaps[key] = None
            self.tareas.append(tc)
            self.lista_tareas.addItem(f"  {tc['nombre']}")

        if self.tareas:
            self.lista_tareas.setCurrentRow(0)
        return True

    # ─────────────────────────────────────────────────────────
    #  REPORTES (CSV / PDF)
    # ─────────────────────────────────────────────────────────
    def _actualizar_botones_reporte(self):
        completas = bool(self.tareas) and len(self.tareas_completadas) >= len(self.tareas)
        self.btn_csv.setEnabled(completas)
        self.btn_pdf.setEnabled(completas)

    def _reportes_listos(self):
        if not (self.tareas and len(self.tareas_completadas) >= len(self.tareas)):
            fitts_toast.mostrar_toast(
                self, "COMPLETA TODAS LAS TAREAS ANTES DE GENERAR EL REPORTE",
                exito=False)
            return False
        return True

    def _exportar_csv(self):
        if not self._reportes_listos():
            return
        ruta, _ = QFileDialog.getSaveFileName(
            self, "Guardar Reporte CSV",
            os.path.join(self.dir_json or os.path.expanduser("~"),
                         f"Reporte_Fitts_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"),
            "CSV (*.csv)"
        )
        if not ruta:
            return
        try:
            import csv as csv_mod
            with open(ruta, "w", encoding="utf-8-sig", newline="") as f:
                writer = csv_mod.writer(f)
                # Metadatos
                writer.writerow(["Prueba", self.conjunto_actual_nom or ""])
                writer.writerow(["Usuario", self.usuario_actual or ""])
                writer.writerow([])
                # Cabecera métricas de prueba por tarea
                writer.writerow(["Tarea","Inicio_X","Inicio_Y","Obj_X","Obj_Y","Obj_W","Obj_H","A (px)","W (px)","ID (bits)"])
                for i, t in enumerate(self.tareas):
                    A = t.get("A", "")
                    W = t.get("W", "")
                    ID = t.get("ID", "")
                    writer.writerow([
                        t.get("nombre",""),
                        t.get("ini_x",""),
                        t.get("ini_y",""),
                        t.get("obj_x",""),
                        t.get("obj_y",""),
                        t.get("obj_w",""),
                        t.get("obj_h",""),
                        A, W, ID
                    ])
                writer.writerow([])
                # Resultados
                writer.writerow(["Tarea","Exito","Cantidad_Clics","Trayectoria_X","Trayectoria_Y","MT_Real (ms)","MT_Teorico (ms)","Delta (ms)"])
                for r in self.resultados:
                    tray = r.get("trayectoria", [])
                    xs = ";".join(str(p[0]) for p in tray)
                    ys = ";".join(str(p[1]) for p in tray)
                    writer.writerow([
                        r.get("nombre",""),
                        "Exito" if r.get("exito") else "Fallo",
                        r.get("cantidad_clics", ""),
                        xs,
                        ys,
                        f"{r.get('mt_real',0):.1f}",
                        f"{r.get('mt_teorico',0):.1f}",
                        f"{r.get('delta',0):+.1f}"
                    ])
            fitts_toast.mostrar_toast(
                self, f"REPORTE CSV GUARDADO EN:\n{ruta}")
        except Exception as ex:
            fitts_toast.mostrar_toast(
                self, f"NO SE PUDO GENERAR EL CSV:\n{ex}", exito=False)

    # ─────────────────────────────────────────────────────────
    #  GENERAR REPORTE PDF
    # ─────────────────────────────────────────────────────────
    def _generar_pdf(self):
        if not self._reportes_listos():
            return

        ruta, _ = QFileDialog.getSaveFileName(
            self, "Guardar Reporte PDF", 
            os.path.join(self.dir_json or os.path.expanduser("~"),
                         f"Reporte_Fitts_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"),
            "PDF (*.pdf)"
        )
        if not ruta:
            return

        try:
            from reportlab.lib.pagesizes import LETTER
            from reportlab.lib import colors as rl_colors
            from reportlab.lib.units import inch
            from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
            from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle

            doc = SimpleDocTemplate(ruta, pagesize=LETTER,
                                    topMargin=0.8*inch, bottomMargin=0.6*inch,
                                    leftMargin=0.7*inch, rightMargin=0.7*inch)
            styles = getSampleStyleSheet()
            elements = []

            # Título
            titulo_style = ParagraphStyle(
                'Titulo', parent=styles['Title'],
                fontSize=20, spaceAfter=6,
                textColor=rl_colors.HexColor("#1F6FEB")
            )
            elements.append(Paragraph("Fitts Lab — Reporte de Resultados", titulo_style))

            # Subtítulo con fecha
            sub_style = ParagraphStyle(
                'Sub', parent=styles['Normal'],
                fontSize=10, spaceAfter=20,
                textColor=rl_colors.HexColor("#555555")
            )
            elements.append(Paragraph(
                f"Generado: {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}", sub_style))
            elements.append(Spacer(1, 12))

            # Tabla de resultados
            encabezados = ["Tarea", "Resultado", "A (px)", "W (px)",
                           "ID (bits)", "MT Teórico (ms)", "MT Real (ms)", "Δ (ms)", "Clics"]
            data = [encabezados]
            for r in self.resultados:
                data.append([
                    r["nombre"],
                    "Éxito" if r["exito"] else "Fallo",
                    f"{r['A']:.0f}",
                    f"{r['W']}",
                    f"{r['ID']:.3f}",
                    f"{r['mt_teorico']:.1f}",
                    f"{r['mt_real']:.0f}",
                    f"{r['delta']:+.0f}",
                    str(r.get("cantidad_clics", "")),
                ])

            col_widths = [1.0*inch, 0.6*inch, 0.55*inch, 0.55*inch,
                          0.6*inch, 0.9*inch, 0.75*inch, 0.55*inch, 0.5*inch]
            tabla = Table(data, colWidths=col_widths, repeatRows=1)

            estilo_tabla = TableStyle([
                ('BACKGROUND',   (0, 0), (-1, 0), rl_colors.HexColor("#1F6FEB")),
                ('TEXTCOLOR',    (0, 0), (-1, 0), rl_colors.white),
                ('FONTNAME',     (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE',     (0, 0), (-1, 0), 9),
                ('FONTSIZE',     (0, 1), (-1, -1), 8),
                ('ALIGN',        (0, 0), (-1, -1), 'CENTER'),
                ('VALIGN',       (0, 0), (-1, -1), 'MIDDLE'),
                ('GRID',         (0, 0), (-1, -1), 0.5, rl_colors.HexColor("#CCCCCC")),
                ('ROWBACKGROUNDS', (0, 1), (-1, -1),
                 [rl_colors.HexColor("#F8F9FA"), rl_colors.white]),
                ('TOPPADDING',   (0, 0), (-1, -1), 6),
                ('BOTTOMPADDING',(0, 0), (-1, -1), 6),
            ])

            # Colorear columna resultado
            for i, r in enumerate(self.resultados, start=1):
                if r["exito"]:
                    estilo_tabla.add('TEXTCOLOR', (1, i), (1, i),
                                    rl_colors.HexColor("#238636"))
                else:
                    estilo_tabla.add('TEXTCOLOR', (1, i), (1, i),
                                    rl_colors.HexColor("#DA3633"))

            tabla.setStyle(estilo_tabla)
            elements.append(tabla)
            elements.append(Spacer(1, 18))

            # Resumen
            n_exitos = sum(1 for r in self.resultados if r["exito"])
            n_total  = len(self.resultados)
            avg_mt   = sum(r["mt_real"] for r in self.resultados) / n_total
            avg_delta= sum(r["delta"] for r in self.resultados) / n_total

            resumen_style = ParagraphStyle(
                'Resumen', parent=styles['Normal'],
                fontSize=10, spaceAfter=4,
                textColor=rl_colors.HexColor("#333333")
            )
            elements.append(Paragraph(f"<b>Total pruebas:</b> {n_total}", resumen_style))
            elements.append(Paragraph(f"<b>Éxitos:</b> {n_exitos} / {n_total}  "
                                      f"({n_exitos/n_total*100:.0f}%)", resumen_style))
            elements.append(Paragraph(f"<b>MT Real promedio:</b> {avg_mt:.1f} ms", resumen_style))
            elements.append(Paragraph(f"<b>Δ promedio:</b> {avg_delta:+.1f} ms", resumen_style))
            elements.append(Spacer(1, 12))

            # Detalle trayectoria y clics por tarea
            detalle_title = ParagraphStyle('DetalleTitle', parent=styles['Heading2'], fontSize=14, spaceAfter=8, textColor=rl_colors.HexColor("#1F6FEB"))
            elements.append(Paragraph("Detalle por Tarea", detalle_title))
            for r in self.resultados:
                tarea_nombre = r.get("nombre","")
                clics = r.get("cantidad_clics",0)
                tray = r.get("trayectoria", [])
                # resumen trayectoria como puntos
                pts = ", ".join([f"({p[0]},{p[1]})" for p in tray[:20]])
                if len(tray) > 20:
                    pts += ", ..."
                elements.append(Paragraph(f"<b>{tarea_nombre}</b>", styles['Heading3']))
                elements.append(Paragraph(f"Clics: {clics}", resumen_style))
                elements.append(Paragraph(f"Trayectoria: {pts}", resumen_style))
                elements.append(Spacer(1, 6))
            elements.append(Spacer(1, 24))

            # Mapas de calor por tarea
            from reportlab.platypus import Image as RLImage
            heatmaps_incluidos = False
            for r in self.resultados:
                hm = r.get("heatmap")
                if hm and os.path.exists(hm):
                    if not heatmaps_incluidos:
                        hm_title = ParagraphStyle(
                            'HMTitle', parent=styles['Heading2'],
                            fontSize=14, spaceAfter=10,
                            textColor=rl_colors.HexColor("#1F6FEB")
                        )
                        elements.append(Paragraph("Mapas de Calor por Tarea", hm_title))
                        heatmaps_incluidos = True

                    lbl_style = ParagraphStyle(
                        'HMLabel', parent=styles['Normal'],
                        fontSize=10, spaceAfter=6, spaceBefore=10,
                        textColor=rl_colors.HexColor("#333333")
                    )
                    estado = "Éxito" if r["exito"] else "Fallo"
                    elements.append(Paragraph(
                        f"<b>{r['nombre']}</b> — {estado}  |  "
                        f"MT Real: {r['mt_real']:.0f}ms  |  Δ: {r['delta']:+.0f}ms",
                        lbl_style))

                    # Ajustar imagen al ancho disponible
                    img_width = 6.1 * inch
                    from PIL import Image as PILImage
                    pil_img = PILImage.open(hm)
                    iw, ih = pil_img.size
                    pil_img.close()
                    aspect = ih / iw
                    img_height = img_width * aspect
                    if img_height > 4.0 * inch:
                        img_height = 4.0 * inch
                        img_width = img_height / aspect

                    elements.append(RLImage(hm, width=img_width, height=img_height))
                    elements.append(Spacer(1, 10))

            doc.build(elements)

            fitts_toast.mostrar_toast(
                self, f"REPORTE PDF GUARDADO EN:\n{ruta}")

            # Abrir el PDF automáticamente
            if sys.platform == 'win32':
                os.startfile(ruta)
            elif sys.platform == 'darwin':
                subprocess.Popen(['open', ruta])
            else:
                subprocess.Popen(['xdg-open', ruta])

        except ImportError:
            fitts_toast.mostrar_toast(
                self,
                "SE REQUIERE LA LIBRERIA 'REPORTLAB' PARA GENERAR PDFs\n"
                "Instálala con: pip install reportlab",
                exito=False)
        except Exception as ex:
            fitts_toast.mostrar_toast(
                self, f"NO SE PUDO GENERAR EL PDF:\n{ex}", exito=False)


# ─────────────────────────────────────────────────────────────
#  MAIN
# ─────────────────────────────────────────────────────────────
def main():
    app = QApplication(sys.argv)
    app.setWindowIcon(icono_fitts())
    app.setStyleSheet(ESTILO)
    w = UsuarioWindow()
    w.show()
    w.arrancar()
    sys.exit(app.exec())

if __name__ == "__main__":
    import traceback
    try:
        main()
    except Exception:
        traceback.print_exc()
        input("Presiona Enter para cerrar...")
