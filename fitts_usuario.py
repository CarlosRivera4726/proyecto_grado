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

from fitts_icono import icono_fitts, icono_volver, icono_avanzar
from config.theme import (
    C, ESTILO_APP, qss_btn_primario, qss_btn_secundario, qss_btn_mini, qss_card,
)

from model import A_CONST, B_CONST, dist, calc_ID, calc_MT

# ─────────────────────────────────────────────────────────────
#  ESTILOS QSS — tema centralizado (config/theme.py)
# ─────────────────────────────────────────────────────────────
ESTILO = ESTILO_APP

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
            self._finalizar_tarea(timeout=True)
            if MONGO_OK:
                from fitts_login import DialogoTiempoAgotado
                dlg = DialogoTiempoAgotado(self.window())
                dlg.exec()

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
        """Mueve cursor al punto inicial. El cronómetro arranca en el primer
        mouse move (no en el clic en objetivo)."""
        if self.fase != self.FASE_ESPERA or not self.tarea:
            return
        ix, iy = self.tarea["ini_x"], self.tarea["ini_y"]
        iw = self._a_widget(ix, iy)
        QCursor.setPos(self.mapToGlobal(iw))
        self.t_inicio     = 0
        self.trayectoria  = [QPointF(ix, iy)]
        self.tiempos_tray = [0.0]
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

    def _finalizar_tarea(self, timeout=False):
        """Finaliza por timeout. Sin éxito/fallo."""
        if not self.tarea:
            return
        t_fin = time.perf_counter()
        tiempo_ms = (t_fin - self.t_inicio) * 1000 if self.t_inicio else 0
        A = self.tarea.get("A", 0)
        W = self.tarea.get("W", 0)
        ID = calc_ID(A, W)
        mt_t = calc_MT(A, W)
        tiempos_relativos = [t - self.t_inicio for t in self.tiempos_tray] if self.t_inicio else []
        self.resultado = {
            "nombre": self.tarea.get("nombre", ""),
            "timeout": timeout,
            "A": A,
            "W": W,
            "ID": ID,
            "mt_teorico": mt_t,
            "mt_real": tiempo_ms,
            "delta": tiempo_ms - mt_t,
            "trayectoria": [(p.x(), p.y()) for p in self.trayectoria],
            "tiempos_tray": tiempos_relativos,
            "clic_x": 0,
            "clic_y": 0,
            "clics_posiciones": self.clics,
            "cantidad_clics": len(self.clics),
            "heatmap": None,
        }
        hm = self._generar_heatmap()
        if hm:
            self.resultado["heatmap"] = hm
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
            # Primer mouse move arranca el cronómetro
            if self.t_inicio == 0:
                self.t_inicio = time.perf_counter()
                self.tiempos_tray[0] = self.t_inicio
            pt = self._a_original(self.mouse_w)
            self.trayectoria.append(pt)
            self.tiempos_tray.append(time.perf_counter())
        self.update()

    def mousePressEvent(self, e):
        if not self.tarea: return
        p = e.position().toPoint()
        po = self._a_original(p)

        if self.fase == self.FASE_MOVER:
            # Solo registra el clic; la tarea termina con "Siguiente"
            self.clics.append((po.x(), po.y()))
            self.update()

    def finalizar(self):
        """Finaliza la tarea al clickear 'Siguiente'."""
        if self.fase != self.FASE_MOVER or not self.tarea:
            return
        t_fin = time.perf_counter()
        tiempo_ms = (t_fin - self.t_inicio) * 1000 if self.t_inicio else 0
        A  = self.tarea.get("A", 0)
        W  = self.tarea.get("W", 0)
        ID = calc_ID(A, W)
        mt_t = calc_MT(A, W)

        tiempos_relativos = [t - self.t_inicio for t in self.tiempos_tray] if self.t_inicio else []

        self.resultado = {
            "nombre": self.tarea.get("nombre", ""),
            "A": A, "W": W, "ID": ID,
            "mt_teorico": mt_t,
            "mt_real": tiempo_ms,
            "delta": tiempo_ms - mt_t,
            "trayectoria": [(p.x(), p.y()) for p in self.trayectoria],
            "tiempos_tray": tiempos_relativos,
            "clic_x": 0, "clic_y": 0,
            "clics_posiciones": self.clics,
            "cantidad_clics": len(self.clics),
            "heatmap": None,
        }
        hm = self._generar_heatmap()
        if hm:
            self.resultado["heatmap"] = hm

        self.fase = self.FASE_FIN
        self._timer_timeout.stop()
        self.prueba_completada.emit(self.resultado)

    # ── Generación de heatmap ───────────────────────────────────────
    def _interpolate_trajectory(self, spacing=4.0):
        """Interpola la trayectoria cada ~spacing px para evitar huecos
        cuando el mouse se mueve rápido. Cada punto recibe dt proporcional
        al segmento que lo genera."""
        pts = [(p.x(), p.y()) for p in self.trayectoria]
        ts  = list(self.tiempos_tray)
        if len(pts) < 2:
            return [(pts[0][0], pts[0][1], 0.0)] if pts else []
        out = []
        for i in range(1, len(pts)):
            x0, y0 = pts[i - 1]
            x1, y1 = pts[i]
            dt = ts[i] - ts[i - 1]
            L  = math.hypot(x1 - x0, y1 - y0)
            n  = max(1, int(L / spacing))
            seg = dt / n
            for k in range(n):
                f = k / n
                out.append((x0 + (x1 - x0) * f,
                            y0 + (y1 - y0) * f,
                            seg))
        # Punto final del último segmento
        out.append((pts[-1][0], pts[-1][1], 0.0))
        return out

    def _generar_heatmap(self):
        """Genera una imagen de mapa de calor basada en la trayectoria
        interpolada y el tiempo que el mouse permaneció en cada zona.
        Rojo = más tiempo, Verde = menos tiempo."""
        if not self.pixmap_original or len(self.trayectoria) < 2:
            return None

        traj = self._interpolate_trajectory()

        orig_w = self.pixmap_original.width()
        orig_h = self.pixmap_original.height()

        # Escalar para rendimiento (max 600px de ancho)
        scale = min(1.0, 600.0 / orig_w)
        w = int(orig_w * scale)
        h = int(orig_h * scale)

        heat = np.zeros((h, w), dtype=np.float64)
        radio = max(20, int(50 * scale))  # radio de Gauss

        # Calcular tiempo entre puntos consecutivos (incluye primer punto)
        for i in range(len(traj)):
            px = traj[i][0] * scale
            py = traj[i][1] * scale
            dt = traj[i][2]  # segundos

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
                        val = dt * math.exp(-d2 / (2.0 * (radio / 2.0)**2))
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
                if v < 0.005:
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
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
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
            col_obj = QColor(C['objetivo'])
            col_obj.setAlpha(255)
            p.setPen(QPen(col_obj, 2))
            p.setBrush(QColor(col_obj.red(), col_obj.green(), col_obj.blue(), 50))
            p.drawRect(rw)
            cx_w = rw.x()+rw.width()//2; cy_w = rw.y()+rw.height()//2
            p.setPen(QPen(col_obj, 1))
            p.drawLine(cx_w-10, cy_w, cx_w+10, cy_w)
            p.drawLine(cx_w, cy_w-10, cx_w, cy_w+10)

        # Trayectoria (un solo color, sin éxito/fallo)
        if len(self.trayectoria) >= 2:
            color_tray = QColor(C['tray_inicio'])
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

        # Instrucción
        if self.fase == self.FASE_ESPERA:
            self._instruccion(p, "Presiona  ▶ Iniciar Tarea  para comenzar")
        elif self.fase == self.FASE_MOVER:
            self._instruccion(p, "② ¡Mueve al OBJETIVO y haz clic lo más rápido posible!")
        elif self.fase == self.FASE_FIN and self.resultado:
            msg   = f"Tarea completada — MT Real: {self.resultado['mt_real']:.0f} ms  |  MT Teórico: {self.resultado['mt_teorico']:.0f} ms"
            self._instruccion(p, msg, C['texto'])

        # Cursor mientras se mueve
        if self.fase == self.FASE_MOVER:
            mw = self.mouse_w
            p.setPen(QPen(QColor(C['amarillo']), 1))
            p.drawLine(mw.x()-10, mw.y(), mw.x()+10, mw.y())
            p.drawLine(mw.x(), mw.y()-10, mw.x(), mw.y()+10)

    def _instruccion(self, p, texto, color=None):
        p.setBrush(QColor(C['card']))
        p.setPen(QPen(QColor(C['borde']), 1))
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
        self.setStyleSheet(f"QFrame{{background:{C['card']};border:none;border-radius:10px;}}")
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
        barra.setFixedHeight(70)
        barra.setStyleSheet(f"background:{C['card']};border-bottom:none;")
        bl = QHBoxLayout(barra); bl.setContentsMargins(20,0,20,0)
        ico = QLabel()
        ico.setPixmap(icono_fitts().pixmap(38, 38))
        tit = QLabel("Módulo Usuario"); tit.setStyleSheet(f"font-size:17px;font-weight:700;color:{C['texto']};")

        self.btn_volver_inicio = QPushButton(" Volver al inicio")
        self.btn_volver_inicio.setIcon(icono_volver("#111827"))
        self.btn_volver_inicio.setIconSize(QSize(22, 22))
        self.btn_volver_inicio.setFixedHeight(50)
        self.btn_volver_inicio.setStyleSheet(
            "QPushButton#gris { border: 3px solid #E5E7EB; border-radius: 8px;}"
        )
        self.btn_volver_inicio.setObjectName("gris")
        self.btn_volver_inicio.clicked.connect(self._volver_al_inicio)

        # ── Widgets de flujos antiguos (ocultos hasta definir el nuevo flujo) ──
        self.btn_cargar = QPushButton("📂  Cargar JSON de tareas")
        self.btn_cargar.setObjectName("azul")
        self.btn_cargar.clicked.connect(self._cargar_json)
        self.btn_cargar.setVisible(False)

        # Botones de reporte (habilitados al terminar todas las tareas)
        self.btn_csv = QPushButton("📊  Generar reporte CSV")
        self.btn_csv.setObjectName("azul")
        self.btn_csv.setEnabled(False)
        self.btn_csv.clicked.connect(self._exportar_csv)
        self.btn_csv.setVisible(False)

        self.btn_pdf = QPushButton("📄  Generar reporte PDF")
        self.btn_pdf.setObjectName("azul")
        self.btn_pdf.setEnabled(False)
        self.btn_pdf.clicked.connect(self._generar_pdf)
        self.btn_pdf.setVisible(False)

        # Botón toggle panel Tareas
        self.btn_toggle_tareas = QPushButton("📋  Ocultar tareas")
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
        self.btn_iniciar = QPushButton("Iniciar tarea")
        self.btn_iniciar.setObjectName("verde")
        self.btn_iniciar.setEnabled(False)
        self.btn_iniciar.clicked.connect(self._iniciar_prueba)
        self.btn_repetir = QPushButton("Repetir")
        self.btn_repetir.setObjectName("gris")
        self.btn_repetir.setEnabled(False)
        self.btn_repetir.clicked.connect(self._repetir)
        self.btn_siguiente = QPushButton("Siguiente")
        self.btn_siguiente.setObjectName("azul")
        self.btn_siguiente.setIcon(icono_avanzar("#111827"))
        self.btn_siguiente.setIconSize(QSize(20, 20))
        self.btn_siguiente.iconPosition = Qt.Edge.RightEdge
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
        self.conjunto_actual_nom = ""
        try:
            with open(ruta, encoding="utf-8") as f:
                data = json.load(f)
        except Exception:
            fitts_toast.mostrar_toast(
                self, "IMPORTE UN JSON QUE NO ESTE VACIO O CORRUPTO", exito=False)
            return False

        self.tareas    = data.get("tareas", [])
        self.conjunto_actual_nom = data.get("nombre_conjunto", "")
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
            self.btn_toggle_tareas.setText("📋  Mostrar tareas")
        else:
            self.btn_toggle_tareas.setText("📋  Ocultar tareas")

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
        # La tarea termina con "Siguiente", no con clic en objetivo
        self.btn_siguiente.setEnabled(True)

    def _repetir(self):
        idx = self.idx_actual
        if idx >= 0:
            self._seleccionar_tarea(idx)
            self._iniciar_prueba()

    def _siguiente_tarea(self):
        # Finalizar tarea actual si aún está en progreso
        if self.canvas.fase == CanvasPrueba.FASE_MOVER:
            self.canvas.finalizar()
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
        self.m_mtr.set(f"{res['mt_real']:.0f}")
        dif = res['delta']
        self.m_dif.set(f"{dif:+.0f}",
                       C['exito'] if dif <= 0 else C['amarillo'])
        self.btn_repetir.setEnabled(True)
        self.btn_siguiente.setEnabled(True)
        self.btn_iniciar.setEnabled(True)


        # Guardar resultado en MongoDB si hay sesión activa
        if self.mongo_activo and self.conjunto_actual_id:
            try:
                resultado_clean = {
                    k: v for k, v in res.items()
                    if k not in ("heatmap", "trayectoria", "tiempos_tray")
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
            nombre = self.tareas[self.idx_actual]['nombre']
            item_lista.setText(f"  ✓ {nombre}")
            item_lista.setForeground(QColor(C['exito']))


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
        if completas:
            # Forzar estilo primario: el stylesheet inline de la barra
            # superior puede tapar el QSS global de QPushButton#azul
            self.btn_csv.setStyleSheet(qss_btn_primario())
            self.btn_pdf.setStyleSheet(qss_btn_primario())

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
                # Sección 1: metadatos
                writer.writerow(["Prueba", self.conjunto_actual_nom or ""])
                writer.writerow(["Usuario", self.usuario_actual or ""])
                writer.writerow(["Fecha", datetime.now().strftime("%d/%m/%Y %H:%M:%S")])
                writer.writerow([])
                # Sección 2: configuración de tareas
                writer.writerow(["Tarea","Inicio_X","Inicio_Y","Obj_X","Obj_Y","Obj_W","Obj_H","A (px)","W (px)","ID (bits)"])
                for t in self.tareas:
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
                # Sección 3: resultados
                writer.writerow(["Tarea","Tiempo (ms)","MT Teórico (ms)","Δ (ms)","Clics","Puntos_Trayectoria","Duracion_Trayectoria (s)"])
                for r in self.resultados:
                    tt = r.get("tiempos_tray", [])
                    duracion = tt[-1] if tt else (r.get("mt_real", 0) / 1000.0)
                    writer.writerow([
                        r.get("nombre",""),
                        f"{r.get('mt_real',0):.1f}",
                        f"{r.get('mt_teorico',0):.1f}",
                        f"{r.get('delta',0):+.1f}",
                        r.get("cantidad_clics", ""),
                        len(r.get("trayectoria", [])),
                        f"{duracion:.3f}"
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

            # ── Estilos reutilizables (tema de la app) ──
            hdr_style = TableStyle([
                ('BACKGROUND',   (0, 0), (-1, 0), rl_colors.HexColor("#0A66C2")),
                ('TEXTCOLOR',    (0, 0), (-1, 0), rl_colors.white),
                ('FONTNAME',     (0, 0), (-1, 0), 'Helvetica-Bold'),
                ('FONTSIZE',     (0, 0), (-1, 0), 9),
                ('ALIGN',        (0, 0), (-1, 0), 'CENTER'),
                ('VALIGN',       (0, 0), (-1, 0), 'MIDDLE'),
                ('TOPPADDING',   (0, 0), (-1, 0), 7),
                ('BOTTOMPADDING',(0, 0), (-1, 0), 7),
            ])
            body_style = TableStyle([
                ('FONTSIZE',     (0, 1), (-1, -1), 8),
                ('ALIGN',        (0, 1), (-1, -1), 'CENTER'),
                ('VALIGN',       (0, 1), (-1, -1), 'MIDDLE'),
                ('GRID',         (0, 0), (-1, -1), 0.5, rl_colors.HexColor("#E5E7EB")),
                ('ROWBACKGROUNDS', (0, 1), (-1, -1),
                 [rl_colors.HexColor("#F7F7F8"), rl_colors.white]),
                ('TOPPADDING',   (0, 1), (-1, -1), 5),
                ('BOTTOMPADDING',(0, 1), (-1, -1), 5),
            ])
            meta_table_style = TableStyle([
                ('FONTSIZE',     (0, 0), (-1, -1), 9),
                ('ALIGN',        (0, 0), (0, -1), 'RIGHT'),
                ('ALIGN',        (1, 0), (1, -1), 'LEFT'),
                ('FONTNAME',     (0, 0), (0, -1), 'Helvetica-Bold'),
                ('TEXTCOLOR',    (0, 0), (0, -1), rl_colors.HexColor("#4B5563")),
                ('TEXTCOLOR',    (1, 0), (1, -1), rl_colors.HexColor("#111827")),
                ('ROWBACKGROUNDS', (0, 0), (-1, -1),
                 [rl_colors.HexColor("#F7F7F8"), rl_colors.white]),
                ('TOPPADDING',   (0, 0), (-1, -1), 4),
                ('BOTTOMPADDING',(0, 0), (-1, -1), 4),
                ('LEFTPADDING',  (0, 0), (-1, -1), 8),
                ('RIGHTPADDING', (0, 0), (-1, -1), 8),
            ])

            # Título
            titulo_style = ParagraphStyle(
                'Titulo', parent=styles['Title'],
                fontSize=20, spaceAfter=4,
                textColor=rl_colors.HexColor("#0A66C2")
            )
            elements.append(Paragraph("Reporte de Resultados", titulo_style))

            # Subtítulo con fecha
            sub_style = ParagraphStyle(
                'Sub', parent=styles['Normal'],
                fontSize=10, spaceAfter=16,
                textColor=rl_colors.HexColor("#4B5563")
            )
            elements.append(Paragraph(
                f"Generado: {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}", sub_style))

            # Ancho total de las tablas (suma de la tabla de resultados)
            ancho_res = sum([1.6, 0.7, 0.6, 0.7, 1.0, 0.9, 0.8, 0.7]) * inch

            # Tabla de información general (3 filas, 2 columnas)
            if isinstance(self.usuario_actual, dict):
                usuario_str = f"{self.usuario_actual.get('nombres', '')} {self.usuario_actual.get('apellidos', '')}".strip() or "—"
            elif isinstance(self.usuario_actual, str):
                usuario_str = self.usuario_actual or "—"
            else:
                usuario_str = "—"
            info_data = [
                ["Prueba:",  self.conjunto_actual_nom or "—"],
                ["Usuario:", usuario_str],
                ["Fecha:",   datetime.now().strftime('%d/%m/%Y %H:%M:%S')],
            ]
            info_tabla = Table(info_data,
                               colWidths=[1.6*inch, ancho_res - 1.6*inch])
            info_tabla.setStyle(meta_table_style)
            elements.append(info_tabla)
            elements.append(Spacer(1, 8))

            # Tabla de datos del usuario (una fila por campo)
            if isinstance(self.usuario_actual, dict):
                datos = self.usuario_actual
                user_data = [
                    ["Nombre:",          datos.get("nombres", "")],
                    ["Apellido:",        datos.get("apellidos", "")],
                    ["Edad:",            str(datos.get("edad", ""))],
                    ["Escolaridad:",     datos.get("escolaridad", "")],
                    ["Correo:",          datos.get("correo", "")],
                    ["Sitio Web:",       datos.get("sitio_web", "") or "—"],
                    ["Navegador:",       datos.get("navegador", "")],
                    ["Fecha Evaluación:", datos.get("fecha_evaluacion", "")],
                ]
                user_tabla = Table(user_data,
                                   colWidths=[1.6*inch, ancho_res - 1.6*inch])
                user_tabla.setStyle(meta_table_style)
                elements.append(user_tabla)
            elements.append(Spacer(1, 14))

            # Tabla de resultados
            encabezados = ["Tarea", "A (px)", "W (px)",
                           "ID (bits)", "MT Teórico (ms)", "MT Real (ms)", "Δ (ms)", "Clics"]
            data = [encabezados]
            for r in self.resultados:
                data.append([
                    r["nombre"],
                    f"{r['A']:.0f}",
                    f"{r['W']}",
                    f"{r['ID']:.3f}",
                    f"{r['mt_teorico']:.1f}",
                    f"{r['mt_real']:.0f}",
                    f"{r['delta']:+.0f}",
                    str(r.get("cantidad_clics", "")),
                ])

            col_widths = [1.6*inch, 0.7*inch, 0.6*inch,
                          0.7*inch, 1.0*inch, 0.9*inch, 0.8*inch, 0.7*inch]
            tabla = Table(data, colWidths=col_widths, repeatRows=1)
            tabla.setStyle(hdr_style)
            tabla.setStyle(body_style)
            elements.append(tabla)
            elements.append(Spacer(1, 18))

            # Resumen (total pruebas + tiempo total)
            n_total      = len(self.resultados)
            suma_mt_real = sum(r["mt_real"] for r in self.resultados)
            resumen_style = ParagraphStyle(
                'Resumen', parent=styles['Normal'],
                fontSize=10, spaceAfter=14,
                textColor=rl_colors.HexColor("#111827")
            )
            elements.append(Paragraph(
                f"<b>Total de pruebas:</b> {n_total}  |  "
                f"<b>Tiempo total:</b> {suma_mt_real:.0f} ms", resumen_style))

            # Detalle por tarea (tabla)
            elements.append(Spacer(1, 6))
            detalle_title = ParagraphStyle('DetalleTitle', parent=styles['Heading2'],
                                           fontSize=14, spaceAfter=8,
                                           textColor=rl_colors.HexColor("#0A66C2"))
            elements.append(Paragraph("Detalle por Tarea", detalle_title))
            det_data = [["Tarea", "Puntos Trayectoria", "Duración (s)", "Clics"]]
            for r in self.resultados:
                tt = r.get("tiempos_tray", [])
                dur = tt[-1] if tt else 0.0
                det_data.append([
                    r["nombre"],
                    str(len(r.get("trayectoria", []))),
                    f"{dur:.3f}",
                    str(r.get("cantidad_clics", 0)),
                ])
            det_tabla = Table(det_data,
                              colWidths=[2.5*inch, 1.5*inch, 1.5*inch, 1.0*inch],
                              repeatRows=1)
            det_tabla.setStyle(hdr_style)
            det_tabla.setStyle(body_style)
            elements.append(det_tabla)
            elements.append(Spacer(1, 16))

            # Mapas de calor por tarea
            from reportlab.platypus import Image as RLImage
            heatmaps_incluidos = False
            for r in self.resultados:
                hm = r.get("heatmap")
                if hm and os.path.exists(hm):
                    if not heatmaps_incluidos:
                        elements.append(Spacer(1, 6))
                        hm_title = ParagraphStyle(
                            'HMTitle', parent=styles['Heading2'],
                            fontSize=14, spaceAfter=10,
                            textColor=rl_colors.HexColor("#0A66C2")
                        )
                        elements.append(Paragraph("Mapas de Calor por Tarea", hm_title))
                        heatmaps_incluidos = True

                    lbl_style = ParagraphStyle(
                        'HMLabel', parent=styles['Normal'],
                        fontSize=10, spaceAfter=6, spaceBefore=10,
                        textColor=rl_colors.HexColor("#333333")
                    )
                    elements.append(Paragraph(
                        f"{r['nombre']} — MT Real: {r['mt_real']:.0f} ms  |  "
                        f"MT Teórico: {r['mt_teorico']:.0f} ms",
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
