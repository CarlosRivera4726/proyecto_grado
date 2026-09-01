"""
view/fitts_usuario_view.py — Vista del Módulo Usuario
=====================================================
Maquetación visual, canvas de ejecución de pruebas de la Ley de Fitts,
paneles de métricas y lista de tareas.
"""

import math
import os
import time
import tempfile
import numpy as np

from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QFrame, QSizePolicy, QSplitter, QListWidget
)
from PyQt6.QtCore import Qt, QRect, QPoint, QPointF, QSize, pyqtSignal, QTimer
from PyQt6.QtGui import (
    QPainter, QColor, QPen, QFont, QPixmap, QCursor
)

import view.fitts_toast as fitts_toast
from view.fitts_icono import icono_fitts, icono_volver, icono_avanzar
from model.fitts_model import calc_ID, calc_MT
from config.theme import C, ESTILO_APP

ESTILO = ESTILO_APP



# ─────────────────────────────────────────────────────────────
#  CANVAS DE PRUEBA (usuario ejecuta la tarea)
# ─────────────────────────────────────────────────────────────
class CanvasPrueba(QWidget):
    prueba_completada = pyqtSignal(dict)
    tiempo_agotado = pyqtSignal()

    FASE_ESPERA = 0
    FASE_INICIO = 1
    FASE_MOVER  = 2
    FASE_FIN    = 3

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
        self.trayectoria     = []
        self.tiempos_tray    = []
        self.mouse_w         = QPoint(0, 0)

        self.resultado       = None
        self._lock_mouse     = False
        self._lock_pos       = QPoint(0, 0)
        self.clics           = []
        self._visual_off     = True
        self.parpadeo        = True
        self._timer_p        = QTimer(self)
        self._timer_p.timeout.connect(self._tick_parpadeo)
        self._timer_p.start(500)
        self._timer_timeout = QTimer(self)
        self._timer_timeout.setSingleShot(True)
        self._timer_timeout.timeout.connect(self._on_timeout)

    def _on_timeout(self):
        if self.fase == self.FASE_MOVER:
            self._finalizar_tarea(timeout=True)
            self.tiempo_agotado.emit()

    def _tick_parpadeo(self):
        self.parpadeo = not self.parpadeo
        self.update()

    def cargar_tarea(self, tarea: dict, pixmap: QPixmap):
        self.tarea           = tarea
        self.pixmap_original = pixmap
        self.fase            = self.FASE_ESPERA
        self.resultado       = None
        self.trayectoria     = []
        self.tiempos_tray    = []
        self.clics           = []
        self._lock_mouse     = False
        self._timer_timeout.stop()
        self._escalar()
        self.update()

    def iniciar_directo(self):
        if self.fase != self.FASE_ESPERA or not self.tarea:
            return
        ix, iy = self.tarea["ini_x"], self.tarea["ini_y"]
        iw = self._a_widget(ix, iy)
        QCursor.setPos(self.mapToGlobal(iw))
        self.t_inicio     = 0.0
        self.trayectoria  = [QPointF(ix, iy)]
        self.tiempos_tray = [0.0]
        self.clics        = []
        self._lock_mouse  = False
        self.resultado    = None
        self.fase         = self.FASE_MOVER
        self._timer_timeout.start(60000)
        self.update()

    def _escalar(self):
        if not self.pixmap_original:
            return
        self.pixmap_scaled = self.pixmap_original.scaled(
            self.size(),
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation
        )
        self.escala = self.pixmap_scaled.width() / self.pixmap_original.width()

    def resizeEvent(self, e):
        self._escalar()
        self.update()

    def _offset(self):
        if not self.pixmap_scaled:
            return QPoint(0, 0)
        return QPoint(
            (self.width()  - self.pixmap_scaled.width())  // 2,
            (self.height() - self.pixmap_scaled.height()) // 2
        )

    def _a_original(self, p: QPoint):
        off = self._offset()
        return QPointF((p.x() - off.x()) / self.escala, (p.y() - off.y()) / self.escala)

    def _a_widget(self, x, y):
        off = self._offset()
        return QPoint(int(x * self.escala + off.x()), int(y * self.escala + off.y()))

    def mouseMoveEvent(self, e):
        self.mouse_w = e.position().toPoint()
        if self._lock_mouse:
            QCursor.setPos(self.mapToGlobal(self._lock_pos))
            return
        if self.fase == self.FASE_MOVER:
            if self.t_inicio == 0:
                self.t_inicio = time.perf_counter()
                self.tiempos_tray[0] = self.t_inicio
            pt = self._a_original(self.mouse_w)
            self.trayectoria.append(pt)
            self.tiempos_tray.append(time.perf_counter())
        self.update()

    def mousePressEvent(self, e):
        if not self.tarea:
            return
        if self.fase == self.FASE_MOVER:
            po = self._a_original(e.position().toPoint())
            self.clics.append((po.x(), po.y()))
            self.update()

    def finalizar(self):
        if self.fase == self.FASE_MOVER:
            self._finalizar_tarea(timeout=False)

    def _finalizar_tarea(self, timeout=False):
        if not self.tarea:
            return
        t_fin = time.perf_counter()
        tiempo_ms = (t_fin - self.t_inicio) * 1000 if self.t_inicio else 0
        A = self.tarea.get("A", 0)
        W = self.tarea.get("W", 0)
        mt_t = calc_MT(A, W)
        tiempos_relativos = [
            t - self.t_inicio for t in self.tiempos_tray
        ] if self.t_inicio else []
        self.resultado = {
            "nombre": self.tarea.get("nombre", ""),
            "timeout": timeout,
            "A": A,
            "W": W,
            "ID": calc_ID(A, W),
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
        heatmap = self._generar_heatmap()
        if heatmap:
            self.resultado["heatmap"] = heatmap
        self.fase = self.FASE_FIN
        self._timer_timeout.stop()
        self.prueba_completada.emit(self.resultado)

    def _interpolate_trajectory(self, spacing=4.0):
        puntos = [(p.x(), p.y()) for p in self.trayectoria]
        tiempos = list(self.tiempos_tray)
        if len(puntos) < 2:
            return [(puntos[0][0], puntos[0][1], 0.0)] if puntos else []
        interpolada = []
        for i in range(1, len(puntos)):
            x0, y0 = puntos[i - 1]
            x1, y1 = puntos[i]
            dt = tiempos[i] - tiempos[i - 1]
            longitud = math.hypot(x1 - x0, y1 - y0)
            pasos = max(1, int(longitud / spacing))
            tiempo_segmento = dt / pasos
            for paso in range(pasos):
                factor = paso / pasos
                interpolada.append((
                    x0 + (x1 - x0) * factor,
                    y0 + (y1 - y0) * factor,
                    tiempo_segmento,
                ))
        interpolada.append((puntos[-1][0], puntos[-1][1], 0.0))
        return interpolada

    def _generar_heatmap(self):
        if not self.pixmap_original or len(self.trayectoria) < 2:
            return None

        trayectoria = self._interpolate_trajectory()
        orig_w = self.pixmap_original.width()
        orig_h = self.pixmap_original.height()
        scale = min(1.0, 600.0 / orig_w)
        w = int(orig_w * scale)
        h = int(orig_h * scale)

        heat = np.zeros((h, w), dtype=np.float64)
        radio = max(20, int(50 * scale))

        for px_original, py_original, dt in trayectoria:
            px = px_original * scale
            py = py_original * scale

            cx, cy = int(px), int(py)
            x0 = max(0, cx - radio)
            x1 = min(w, cx + radio + 1)
            y0 = max(0, cy - radio)
            y1 = min(h, cy + radio + 1)

            for yy in range(y0, y1):
                for xx in range(x0, x1):
                    d2 = (xx - cx)**2 + (yy - cy)**2
                    if d2 <= radio * radio:
                        val = dt * math.exp(-d2 / (2.0 * (radio / 2.0)**2))
                        heat[yy, xx] += val

        max_val = heat.max()
        if max_val <= 0:
            return None

        heat /= max_val

        from PIL import Image
        img_bg = self.pixmap_original.scaled(
            w, h,
            Qt.AspectRatioMode.IgnoreAspectRatio,
            Qt.TransformationMode.SmoothTransformation
        )
        buf = img_bg.toImage()
        buf = buf.convertToFormat(buf.Format.Format_RGBA8888)
        ptr = buf.bits()
        ptr.setsize(buf.sizeInBytes())
        bg_arr = np.frombuffer(ptr, dtype=np.uint8).reshape((h, w, 4)).copy()

        overlay = np.zeros((h, w, 4), dtype=np.uint8)
        for yy in range(h):
            for xx in range(w):
                v = heat[yy, xx]
                if v < 0.005:
                    continue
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

        bg_pil = Image.fromarray(bg_arr, 'RGBA')
        ov_pil = Image.fromarray(overlay, 'RGBA')
        result = Image.alpha_composite(bg_pil, ov_pil)

        fd, path = tempfile.mkstemp(suffix='.png', prefix='heatmap_')
        os.close(fd)
        result.save(path)
        return path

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
        if self.fase == self.FASE_FIN:
            ox, oy = t["obj_x"], t["obj_y"]
            ow, oh = t["obj_w"], t["obj_h"]
            rw = QRect(
                int(ox * self.escala + off.x()), int(oy * self.escala + off.y()),
                int(ow * self.escala), int(oh * self.escala),
            )
            col_obj = QColor(C['objetivo'])
            p.setPen(QPen(col_obj, 2))
            p.setBrush(QColor(col_obj.red(), col_obj.green(), col_obj.blue(), 50))
            p.drawRect(rw)

        if len(self.trayectoria) >= 2:
            color_tray = QColor(C['tray_inicio'])
            for i in range(1, len(self.trayectoria)):
                p0 = self.trayectoria[i - 1]
                p1 = self.trayectoria[i]
                color_tray.setAlpha(int(80 + 170 * i / len(self.trayectoria)))
                p.setPen(QPen(color_tray, 2))
                p.drawLine(
                    self._a_widget(p0.x(), p0.y()),
                    self._a_widget(p1.x(), p1.y()),
                )

        if self.fase == self.FASE_ESPERA:
            self._instruccion(p, "Presiona  ▶ Iniciar Tarea  para comenzar")
        elif self.fase == self.FASE_MOVER:
            self._instruccion(p, "② ¡Mueve al OBJETIVO y haz clic lo más rápido posible!")
        elif self.fase == self.FASE_FIN and self.resultado:
            msg = (
                f"Tarea completada — MT Real: {self.resultado['mt_real']:.0f} ms  |  "
                f"MT Teórico: {self.resultado['mt_teorico']:.0f} ms"
            )
            self._instruccion(p, msg, C['texto'])

        if self.fase == self.FASE_MOVER:
            mw = self.mouse_w
            p.setPen(QPen(QColor(C['amarillo']), 1))
            p.drawLine(mw.x() - 10, mw.y(), mw.x() + 10, mw.y())
            p.drawLine(mw.x(), mw.y() - 10, mw.x(), mw.y() + 10)

    def _instruccion(self, p, texto, color=None):
        p.setBrush(QColor(C['card']))
        p.setPen(QPen(QColor(C['borde']), 1))
        p.drawRoundedRect(10, self.height() - 44, self.width() - 20, 34, 6, 6)
        p.setPen(QColor(color or C['texto']))
        p.setFont(QFont("Inter", 11, QFont.Weight.Bold))
        p.drawText(QRect(10, self.height() - 44, self.width() - 20, 34),
                   Qt.AlignmentFlag.AlignCenter, texto)


# ─────────────────────────────────────────────────────────────
#  TARJETA DE MÉTRICA
# ─────────────────────────────────────────────────────────────
class Metrica(QFrame):
    def __init__(self, titulo, unidad, color, parent=None):
        super().__init__(parent)
        self.setStyleSheet(
            f"QFrame{{background:{C['card']};border:none;border-radius:10px;}}"
        )
        lay = QVBoxLayout(self)
        lay.setSpacing(2)
        lay.setContentsMargins(14, 10, 12, 10)
        t = QLabel(titulo.upper())
        t.setStyleSheet(f"color:{C['texto_sec']};font-size:9px;font-weight:700;letter-spacing:1.2px;border:none;background:transparent;")
        self.val = QLabel("—")
        self.val.setStyleSheet(f"color:{color};font-size:18px;font-weight:700;border:none;background:transparent;")
        u = QLabel(unidad)
        u.setStyleSheet(f"color:{C['texto_sec']};font-size:10px;border:none;background:transparent;")
        lay.addWidget(t)
        lay.addWidget(self.val)
        lay.addWidget(u)

    def set(self, v, color=None):
        self.val.setText(str(v))
        if color:
            self.val.setStyleSheet(f"color:{color};font-size:18px;font-weight:700;border:none;background:transparent;")



# ─────────────────────────────────────────────────────────────
#  VISTA PRINCIPAL USUARIO (Widget puro)
# ─────────────────────────────────────────────────────────────
class FittsUsuarioView(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setStyleSheet(ESTILO)
        self._build_ui()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        barra = QWidget()
        barra.setObjectName("barra_usuario")
        barra.setFixedHeight(70)
        barra.setStyleSheet(
            f"QWidget#barra_usuario{{background:{C['card']};border-bottom:none;}}"
        )
        bl = QHBoxLayout(barra)
        bl.setContentsMargins(20, 0, 20, 0)
        ico = QLabel()
        ico.setPixmap(icono_fitts().pixmap(38, 38))
        tit = QLabel("Módulo Usuario")
        tit.setStyleSheet(f"font-size:17px;font-weight:700;color:{C['texto']};")

        self.btn_volver = QPushButton(" Volver al inicio")
        self.btn_volver.setObjectName("gris")
        self.btn_volver.setIcon(icono_volver("#111827"))
        self.btn_volver.setIconSize(QSize(22, 22))
        self.btn_volver.setFixedHeight(50)

        self.btn_cargar = QPushButton("📂  Cargar JSON de tareas")
        self.btn_cargar.setObjectName("azul")
        self.btn_cargar.setVisible(False)
        self.btn_csv = QPushButton("📊  Generar reporte CSV")
        self.btn_csv.setObjectName("azul")
        self.btn_csv.setEnabled(False)
        self.btn_csv.setVisible(False)
        self.btn_pdf = QPushButton("📄  Generar reporte PDF")
        self.btn_pdf.setObjectName("azul")
        self.btn_pdf.setEnabled(False)
        self.btn_pdf.setVisible(False)
        self.btn_toggle_tareas = QPushButton("📋  Ocultar tareas")
        self.btn_toggle_tareas.setObjectName("gris")
        self.btn_toggle_tareas.setVisible(False)
        self.btn_mongo_u = QPushButton("☁  Cargar desde MongoDB")
        self.btn_mongo_u.setObjectName("azul")
        self.btn_mongo_u.setVisible(False)
        self.lbl_usuario_u = QLabel("")
        self.lbl_usuario_u.setVisible(False)
        self.btn_cerrar = QPushButton("✖  Cerrar y Guardar")
        self.btn_cerrar.setObjectName("rojo")
        self.btn_cerrar.setVisible(False)

        bl.addWidget(ico)
        bl.addSpacing(8)
        bl.addWidget(tit)
        bl.addStretch()
        bl.addWidget(self.btn_csv)
        bl.addWidget(self.btn_pdf)
        bl.addWidget(self.btn_volver)
        root.addWidget(barra)

        area = QWidget()
        area.setMinimumWidth(500)
        area_lay = QVBoxLayout(area)
        area_lay.setContentsMargins(16, 16, 8, 16)
        area_lay.setSpacing(10)

        self.m_A = Metrica("Distancia A", "px", C['inicio'])
        self.m_W = Metrica("Ancho W", "px", C['objetivo'])
        self.m_ID = Metrica("Índice ID", "bits", C['amarillo'])
        self.m_mtt = Metrica("MT Teórico", "ms", C['azul'])
        self.m_mtr = Metrica("MT Real", "ms", C['verde'])
        self.m_dif = Metrica("Δ (real−teór)", "ms", C['amarillo'])
        for metrica in [self.m_A, self.m_W, self.m_ID, self.m_mtt, self.m_mtr, self.m_dif]:
            metrica.setVisible(False)

        self.canvas = CanvasPrueba()
        area_lay.addWidget(self.canvas, 1)

        fila_ctrl = QHBoxLayout()
        fila_ctrl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.btn_iniciar = QPushButton("Iniciar tarea")
        self.btn_iniciar.setObjectName("verde")
        self.btn_iniciar.setEnabled(False)
        self.btn_repetir = QPushButton("Repetir")
        self.btn_repetir.setObjectName("gris")
        self.btn_repetir.setEnabled(False)
        self.btn_siguiente = QPushButton("Siguiente")
        self.btn_siguiente.setObjectName("azul")
        self.btn_siguiente.setIcon(icono_avanzar("#111827"))
        self.btn_siguiente.setIconSize(QSize(20, 20))
        self.btn_siguiente.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        self.btn_siguiente.setEnabled(False)
        fila_ctrl.addWidget(self.btn_iniciar)
        fila_ctrl.addWidget(self.btn_repetir)
        fila_ctrl.addWidget(self.btn_siguiente)
        area_lay.addLayout(fila_ctrl)
        root.addWidget(area)

        self.panel_tareas = QWidget()
        self.lista_tareas = QListWidget()


# ─────────────────────────────────────────────────────────────
#  CONTENEDOR/DELEGADO PARA COMPATIBILIDAD CON TESTS
# ─────────────────────────────────────────────────────────────
from viewmodel.fitts_usuario_vm import FittsUsuarioViewModel


class UsuarioWindow(QMainWindow):
    """
    Ventana envoltorio que integra FittsUsuarioView y FittsUsuarioViewModel.
    """
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Módulo Usuario")
        self.setWindowIcon(icono_fitts())
        self.setMinimumSize(960, 600)

        # 1. Instanciar Vista
        self.vista = FittsUsuarioView(self)
        self.setCentralWidget(self.vista)

        # 2. Instanciar ViewModel
        self.vm = FittsUsuarioViewModel(self.vista)

    # Delegación de propiedades de Vista
    @property
    def canvas(self): return self.vista.canvas
    @property
    def btn_cargar(self): return self.vista.btn_cargar
    @property
    def btn_csv(self): return self.vista.btn_csv
    @property
    def btn_pdf(self): return self.vista.btn_pdf
    @property
    def btn_toggle_tareas(self): return self.vista.btn_toggle_tareas
    @property
    def btn_mongo_u(self): return self.vista.btn_mongo_u
    @property
    def lbl_usuario_u(self): return self.vista.lbl_usuario_u
    @property
    def btn_iniciar(self): return self.vista.btn_iniciar
    @property
    def btn_repetir(self): return self.vista.btn_repetir
    @property
    def btn_siguiente(self): return self.vista.btn_siguiente
    @property
    def lista_tareas(self): return self.vista.lista_tareas
    @property
    def panel_tareas(self): return self.vista.panel_tareas
    @property
    def m_A(self): return self.vista.m_A
    @property
    def m_W(self): return self.vista.m_W
    @property
    def m_ID(self): return self.vista.m_ID
    @property
    def m_mtt(self): return self.vista.m_mtt
    @property
    def m_mtr(self): return self.vista.m_mtr
    @property
    def m_dif(self): return self.vista.m_dif

    # Delegación de estado del ViewModel
    @property
    def tareas(self): return self.vm.tareas
    @tareas.setter
    def tareas(self, v): self.vm.tareas = v

    @property
    def pixmaps(self): return self.vm.pixmaps
    @pixmaps.setter
    def pixmaps(self, v): self.vm.pixmaps = v

    @property
    def idx_actual(self): return self.vm.idx_actual
    @idx_actual.setter
    def idx_actual(self, v): self.vm.idx_actual = v

    @property
    def resultados(self): return self.vm.resultados
    @resultados.setter
    def resultados(self, v): self.vm.resultados = v

    @property
    def tareas_completadas(self): return self.vm.tareas_completadas
    @tareas_completadas.setter
    def tareas_completadas(self, v): self.vm.tareas_completadas = v

    @property
    def dir_json(self): return self.vm.dir_json
    @dir_json.setter
    def dir_json(self, v): self.vm.dir_json = v

    @property
    def usuario_actual(self): return self.vm.usuario_actual
    @usuario_actual.setter
    def usuario_actual(self, v): self.vm.usuario_actual = v

    @property
    def mongo_activo(self): return self.vm.mongo_activo
    @mongo_activo.setter
    def mongo_activo(self, v): self.vm.mongo_activo = v

    @property
    def conjunto_actual_id(self): return self.vm.conjunto_actual_id
    @conjunto_actual_id.setter
    def conjunto_actual_id(self, v): self.vm.conjunto_actual_id = v

    @property
    def conjunto_actual_nom(self): return self.vm.conjunto_actual_nom
    @conjunto_actual_nom.setter
    def conjunto_actual_nom(self, v): self.vm.conjunto_actual_nom = v

    @property
    def _salida_intencional(self): return self.vm._salida_intencional
    @_salida_intencional.setter
    def _salida_intencional(self, v): self.vm._salida_intencional = v

    @property
    def btn_cerrar(self): return self.vista.btn_cerrar

    # Métodos delegados al ViewModel
    def arrancar(self): return self.vm.arrancar()
    def _cargar_json(self): return self.vm._cargar_json()
    def _cargar_mongodb(self): return self.vm._cargar_mongodb()
    def _seleccionar_tarea(self, idx): return self.vm._seleccionar_tarea(idx)
    def _iniciar_prueba(self): return self.vm._iniciar_prueba()
    def _repetir(self): return self.vm._repetir()
    def _siguiente_tarea(self): return self.vm._siguiente_tarea()
    def _on_resultado(self, res): return self.vm._on_resultado(res)
    def _exportar_csv(self): return self.vm._exportar_csv()
    def _generar_pdf(self): return self.vm._generar_pdf()
    def _iniciar_sesion(self): return self.vm._iniciar_sesion()
    def _toggle_tareas(self): return self.vm._toggle_tareas()
    def _cerrar_y_guardar_sesion(self): return self.vm._cerrar_y_guardar_sesion()
    def _volver_al_inicio(self):
        self.vm._salida_intencional = True
        self.close()

    def closeEvent(self, event):
        if hasattr(self.canvas, "fase") and self.canvas.fase in (1, 2):
            fitts_toast.mostrar_toast(
                self, "DEBE FINALIZAR LA TAREA ACTUAL ANTES DE SALIR", exito=False)
            event.ignore()
            return
        if not getattr(self.vm, "_salida_intencional", False):
            self.vm._cerrar_y_guardar_sesion()
        event.accept()
