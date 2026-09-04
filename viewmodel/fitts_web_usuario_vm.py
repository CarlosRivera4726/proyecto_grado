"""
viewmodel/fitts_web_usuario_vm.py — ViewModel para el Módulo Usuario Web
=======================================================================
Controla el flujo de ejecución de pruebas en el navegador web:
- Inyección de scripts y marcadores invisibles en el DOM.
- Conteo regresivo de 5 segundos y posicionamiento automático del mouse.
- Registro de tiempos reales (MT_real), cálculo de desviaciones (delta) y éxito.
- Persistencia de resultados en MongoDB Atlas y exportación de reportes (PDF / CSV).
"""

from PyQt6.QtWidgets import QVBoxLayout
from PyQt6.QtWidgets import QLabel
from PyQt6.QtWidgets import QPushButton
from PyQt6.QtWidgets import QHBoxLayout
import json
import os
import csv
import subprocess
import sys
from datetime import datetime

from PyQt6.QtCore import QObject, pyqtSignal, pyqtSlot, QTimer, QPoint, QUrl
from PyQt6.QtWidgets import QDialog, QFileDialog, QMessageBox
from PyQt6.QtGui import QCursor
from PyQt6.QtWebChannel import QWebChannel

from model.fitts_model import FittsModel
from model.fitts_web_scripts import QWEBCHANNEL_JS, JS_USUARIO_RUNNER
import view.fitts_toast as fitts_toast

try:
    import db.fitts_db as fitts_db
    import view.fitts_login_view as fitts_login_view
    MONGO_OK = True
except ImportError:
    MONGO_OK = False


class FittsWebUserBridge(QObject):
    """Puente QWebChannel para recibir clics de interacción desde el navegador."""
    clic_recibido = pyqtSignal(dict)

    @pyqtSlot(str)
    def onTargetClicked(self, json_str: str):
        try:
            datos = json.loads(json_str)
            self.clic_recibido.emit(datos)
        except Exception as e:
            print("[FittsWebUserBridge] Error parseando clic:", e)


class FittsWebUsuarioViewModel(QObject):
    """
    ViewModel del módulo Usuario Web.
    """
    volver_a_inicio = pyqtSignal()

    def __init__(self, view, model=None):
        super().__init__()
        self.view = view
        self.model = model or FittsModel()

        # Estado de la prueba
        self.tareas = []
        self.idx_actual = 0
        self.resultados = []
        self.datos_usuario = {}
        self.conjunto_id = None
        self.conjunto_nombre = ""

        # Control de tiempos y cuenta regresiva
        self._conteo_segundos = 5
        self._timer_conteo = QTimer(self)
        self._timer_conteo.setInterval(1000)
        self._timer_conteo.timeout.connect(self._tick_conteo)

        self._tarea_activa = False

        # Sondeo periódico de respaldo para capturar el clic del usuario
        self._poll_timer = QTimer(self)
        self._poll_timer.setInterval(50)
        self._poll_timer.timeout.connect(self._poll_click_usuario)

        # Configuración del canal WebEngine
        self.channel = QWebChannel(self.view.web_view.page())
        self.bridge = FittsWebUserBridge(self)
        self.channel.registerObject("fittsUserBridge", self.bridge)
        self.view.web_view.page().setWebChannel(self.channel)

        self._conectar_eventos()

    def arrancar(self, tareas=None, datos_usuario=None, conjunto_id=None, conjunto_nombre=""):
        self.datos_usuario = datos_usuario or {"nombre": "Usuario Web"}
        self.conjunto_id = conjunto_id
        self.conjunto_nombre = conjunto_nombre or "Prueba Web Fitts"
        self.resultados = []
        self.idx_actual = 0

        if tareas:
            self.tareas = tareas
            self._cargar_tarea_actual()
        else:
            # Solicitar carga de tareas si no fueron inyectadas
            self._abrir_selector_tareas()

    def _abrir_selector_tareas(self):
        ruta, _ = QFileDialog.getOpenFileName(
            self.view, "Cargar Conjunto de Tareas Web", "", "JSON (*.json)"
        )
        if not ruta:
            self._volver_al_inicio()
            return
        try:
            with open(ruta, "r", encoding="utf-8") as f:
                doc = json.load(f)
            self.tareas = doc.get("tareas", [])
            self.conjunto_nombre = doc.get("nombre", os.path.splitext(os.path.basename(ruta))[0])
            if not self.tareas:
                fitts_toast.mostrar_toast(self.view, "EL ARCHIVO NO CONTIENE TAREAS", exito=False)
                self._volver_al_inicio()
                return
            self._cargar_tarea_actual()
        except Exception as exc:
            fitts_toast.mostrar_toast(self.view, f"ERROR AL CARGAR TAREAS: {exc}", exito=False)
            self._volver_al_inicio()

    def _conectar_eventos(self):
        # Eventos WebEngine
        self.view.web_view.loadFinished.connect(self._on_pagina_cargada)

        # Eventos del puente JS -> Python
        self.bridge.clic_recibido.connect(self._on_clic_usuario)

        # Eventos de la vista
        self.view.solicitar_iniciar_tarea.connect(self._iniciar_tarea)
        self.view.solicitar_repetir_tarea.connect(self._repetir_tarea)
        self.view.solicitar_siguiente_tarea.connect(self._siguiente_tarea)
        self.view.solicitar_volver.connect(self._volver_al_inicio)

    def _cargar_tarea_actual(self):
        if not self.tareas or self.idx_actual >= len(self.tareas):
            self._finalizar_sesion()
            return

        tarea = self.tareas[self.idx_actual]
        url = tarea.get("url", "about:blank")

        # Actualizar textos de la barra de control
        self.view.set_info_tarea(
            self.idx_actual,
            len(self.tareas),
            tarea.get("nombre", f"Tarea {self.idx_actual + 1}"),
            tarea.get("descripcion", "Interactúa con el elemento objetivo")
        )
        self.view.reset_botones_nueva_tarea()
        self._tarea_activa = False

        # Si ya estamos en la URL deseada, simplemente armar el marcador invisible
        url_actual = self.view.web_view.url().toString()
        if url_actual == url:
            self._armar_marcador_invisible()
        else:
            self.view.web_view.setUrl(QUrl(url))

    def _on_pagina_cargada(self, ok: bool):
        if not ok:
            fitts_toast.mostrar_toast(self.view, "ERROR AL CARGAR LA PÁGINA DE LA TAREA", exito=False)
            return

        # 1. Inyectar qwebchannel.js y conectar canal
        script_init_channel = f"""
        {QWEBCHANNEL_JS}
        if (typeof qt !== 'undefined' && qt.webChannelTransport) {{
            new QWebChannel(qt.webChannelTransport, function(ch) {{
                window.fittsUserBridge = ch.objects.fittsUserBridge;
            }});
        }}
        """
        self.view.web_view.page().runJavaScript(script_init_channel)

        # 2. Inyectar script de ejecución invisible
        self.view.web_view.page().runJavaScript(JS_USUARIO_RUNNER)

        # 3. Armar el marcador invisible en el elemento objetivo
        self._armar_marcador_invisible()

    def _armar_marcador_invisible(self):
        if not self.tareas or self.idx_actual >= len(self.tareas):
            return

        tarea = self.tareas[self.idx_actual]
        selector = tarea.get("selector_css", "").replace('"', r'\"')
        target_id = f"tarea_{self.idx_actual + 1}"

        # Este llamado inserta el marcador en el elemento SIN NINGÚN EFECTO VISUAL
        js_arm = f"""
        if (window.fittsArmTask) {{
            window.fittsArmTask("{selector}", "{target_id}");
        }}
        """
        self.view.web_view.page().runJavaScript(js_arm)

    def _iniciar_tarea(self):
        if self._tarea_activa:
            return

        self._conteo_segundos = 5
        self.view.set_estado_conteo(self._conteo_segundos)
        self._timer_conteo.start()

    def _tick_conteo(self):
        self._conteo_segundos -= 1
        if self._conteo_segundos > 0:
            self.view.set_estado_conteo(self._conteo_segundos)
        else:
            self._timer_conteo.stop()
            self._activar_medicion()

    def _activar_medicion(self):
        if not self.tareas or self.idx_actual >= len(self.tareas):
            return

        tarea = self.tareas[self.idx_actual]
        ini_x = tarea.get("ini_x", 100)
        ini_y = tarea.get("ini_y", 100)

        # 1. Posicionar el cursor automáticamente en las coordenadas de inicio
        pos_global = self.view.web_view.mapToGlobal(QPoint(int(ini_x), int(ini_y)))
        QCursor.setPos(pos_global)

        # 2. Iniciar cronómetro invisible en JavaScript
        self.view.web_view.page().runJavaScript("if (window.fittsStartTask) window.fittsStartTask();")

        self._tarea_activa = True
        self._poll_timer.start(50)
        self.view.set_estado_activo()
        fitts_toast.mostrar_toast(self.view, "¡MUÉVETE Y HAZ CLIC EN EL OBJETIVO!")

    def _poll_click_usuario(self):
        if not self._tarea_activa:
            self._poll_timer.stop()
            return
        script_poll = """(function() {
            if (window.__lastUserClick) {
                var c = window.__lastUserClick;
                window.__lastUserClick = null;
                return c;
            }
            return null;
        })()"""
        self.view.web_view.page().runJavaScript(script_poll, self._on_poll_click_resultado)

    def _on_poll_click_resultado(self, res):
        if res and isinstance(res, dict) and self._tarea_activa:
            self._poll_timer.stop()
            self._on_clic_usuario(res)

    def _on_clic_usuario(self, datos: dict):
        if not self._tarea_activa:
            return

        self._poll_timer.stop()
        self._tarea_activa = False
        hit = datos.get("hit", False)
        duracion_ms = float(datos.get("duration_ms", 0.0))

        tarea = self.tareas[self.idx_actual]
        mt_teorico = float(tarea.get("mt_teorico", 0.0))
        delta = duracion_ms - mt_teorico

        # Registrar resultado de la tarea
        resultado = {
            "nombre": tarea.get("nombre", f"Tarea {self.idx_actual + 1}"),
            "tipo": "web",
            "url": tarea.get("url", ""),
            "selector_css": tarea.get("selector_css", ""),
            "exito": hit,
            "A": tarea.get("A", 0.0),
            "W": tarea.get("W", 0.0),
            "ID": tarea.get("ID", 0.0),
            "mt_teorico": mt_teorico,
            "mt_real": round(duracion_ms, 2),
            "delta": round(delta, 2),
            "clics": 1,
            "timeout": False
        }
        self.resultados.append(resultado)

        self.view.set_estado_completado(hit, duracion_ms, mt_teorico)

        if hit:
            fitts_toast.mostrar_toast(self.view, f"¡OBJETIVO ALCANZADO! MT Real: {duracion_ms:.0f} ms")
        else:
            fitts_toast.mostrar_toast(self.view, "CLIC FUERA DEL OBJETIVO", exito=False)

    def _repetir_tarea(self):
        # Si ya se había registrado resultado para esta tarea, quitarlo
        if self.resultados and len(self.resultados) > self.idx_actual:
            self.resultados.pop()

        self._tarea_activa = False
        self.view.reset_botones_nueva_tarea()
        self._armar_marcador_invisible()
        fitts_toast.mostrar_toast(self.view, "TAREA REINICIADA: PRESIONA 'INICIAR TAREA' CUANDO ESTÉS LISTO")

    def _siguiente_tarea(self):
        self.idx_actual += 1
        if self.idx_actual < len(self.tareas):
            self._cargar_tarea_actual()
        else:
            self._finalizar_sesion()

    def _finalizar_sesion(self):
        if not self.resultados:
            fitts_toast.mostrar_toast(self.view, "NO SE REGISTRARON RESULTADOS", exito=False)
            self._volver_al_inicio()
            return

        # 1. Guardar en MongoDB si hay conexión
        sesion_id = None
        if MONGO_OK:
            try:
                sesion_id = fitts_db.guardar_sesion_usuario(
                    self.datos_usuario,
                    conjunto_id=self.conjunto_id,
                    conjunto_nombre=self.conjunto_nombre,
                    resultados=self.resultados
                )
            except Exception as e:
                print("[FittsWebUsuario] Error guardando sesión en MongoDB:", e)

        # 2. Mostrar Diálogo Resumen de Resultados
        self._mostrar_dialogo_resumen(sesion_id)

    def _mostrar_dialogo_resumen(self, sesion_id=None):
        dlg = QDialog(self.view)
        dlg.setWindowTitle("Fitts Lab — Resumen de Evaluación Web")
        dlg.setFixedSize(620, 480)
        lay = QVBoxLayout(dlg)
        lay.setContentsMargins(20, 20, 20, 20)
        lay.setSpacing(12)

        lbl_tit = QLabel("¡Evaluación Web Finalizada!")
        lbl_tit.setStyleSheet("font-size: 18px; font-weight: 800; color: #111827;")
        lay.addWidget(lbl_tit)

        # Cálculo de promedios
        total = len(self.resultados)
        exitos = sum(1 for r in self.resultados if r.get("exito"))
        mt_real_prom = sum(r.get("mt_real", 0) for r in self.resultados) / max(1, total)
        mt_teorico_prom = sum(r.get("mt_teorico", 0) for r in self.resultados) / max(1, total)
        tasa_exito = (exitos / total) * 100 if total > 0 else 0.0

        lbl_res = QLabel(
            f"Usuario: <b>{self.datos_usuario.get('nombre', 'Anónimo')}</b><br>"
            f"Conjunto: <b>{self.conjunto_nombre}</b><br>"
            f"Tareas evaluadas: <b>{total}</b> | Éxitos: <b>{exitos} ({tasa_exito:.1f}%)</b><br>"
            f"MT Real promedio: <b>{mt_real_prom:.1f} ms</b> | MT Teórico promedio: <b>{mt_teorico_prom:.1f} ms</b>"
        )
        lbl_res.setStyleSheet("font-size: 13px; color: #4B5563; line-height: 1.4;")
        lay.addWidget(lbl_res)

        # Botones de exportación de reporte
        fila_btn = QHBoxLayout()
        btn_pdf = QPushButton("📄 Generar Reporte PDF")
        btn_pdf.setStyleSheet("background-color: #0A66C2; color: #FFFFFF; font-weight: bold; border-radius: 6px; padding: 8px 14px;")
        btn_pdf.clicked.connect(lambda: self._generar_pdf(dlg))
        fila_btn.addWidget(btn_pdf)

        btn_csv = QPushButton("📊 Exportar CSV")
        btn_csv.setStyleSheet("background-color: #FFFFFF; border: 1px solid #E5E7EB; border-radius: 6px; padding: 8px 14px;")
        btn_csv.clicked.connect(lambda: self._exportar_csv(dlg))
        fila_btn.addWidget(btn_csv)

        btn_cerrar = QPushButton("Volver al Inicio")
        btn_cerrar.setStyleSheet("background-color: #F3F4F6; border-radius: 6px; padding: 8px 14px;")
        btn_cerrar.clicked.connect(lambda: (dlg.accept(), self._volver_al_inicio()))
        fila_btn.addWidget(btn_cerrar)

        lay.addLayout(fila_btn)
        dlg.exec()

    def _generar_pdf(self, parent_dlg):
        nombre_usr = str(self.datos_usuario.get("nombre", "usuario")).replace(" ", "_")
        fecha_str = datetime.now().strftime("%Y%m%d_%H%M%S")
        sug_nom = f"Reporte_Web_Fitts_{nombre_usr}_{fecha_str}.pdf"
        ruta, _ = QFileDialog.getSaveFileName(parent_dlg, "Guardar Reporte PDF", sug_nom, "PDF (*.pdf)")
        if not ruta:
            return

        try:
            from reportlab.lib import colors as rl_colors
            from reportlab.lib.pagesizes import LETTER
            from reportlab.lib.styles import getSampleStyleSheet
            from reportlab.lib.units import inch
            from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

            estilos = getSampleStyleSheet()
            elementos = [
                Paragraph("Fitts Lab — Reporte de Evaluación de Usabilidad Web", estilos["Title"]),
                Paragraph(
                    f"Usuario: <b>{self.datos_usuario.get('nombre', '')}</b> | "
                    f"Conjunto Web: <b>{self.conjunto_nombre}</b>",
                    estilos["Normal"],
                ),
                Spacer(1, 14),
            ]
            datos = [["Tarea", "Resultado", "A (px)", "W (px)", "ID (bits)", "MT Teórico (ms)", "MT Real (ms)", "Δ (ms)"]]
            for r in self.resultados:
                res_str = "Éxito" if r.get("exito") else "Fallo"
                datos.append([
                    r.get("nombre", ""),
                    res_str,
                    f"{r.get('A', 0):.1f}",
                    f"{r.get('W', 0):.1f}",
                    f"{r.get('ID', 0):.2f}",
                    f"{r.get('mt_teorico', 0):.1f}",
                    f"{r.get('mt_real', 0):.1f}",
                    f"{r.get('delta', 0):.1f}"
                ])

            tabla = Table(datos, repeatRows=1)
            tabla.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), rl_colors.HexColor("#0A66C2")),
                ("TEXTCOLOR", (0, 0), (-1, 0), rl_colors.white),
                ("GRID", (0, 0), (-1, -1), 0.5, rl_colors.HexColor("#E5E7EB")),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("ALIGN", (1, 0), (-1, -1), "CENTER"),
            ]))
            elementos.append(tabla)
            SimpleDocTemplate(ruta, pagesize=LETTER, topMargin=0.6 * inch, bottomMargin=0.6 * inch,
                              leftMargin=0.6 * inch, rightMargin=0.6 * inch).build(elementos)

            fitts_toast.mostrar_toast(parent_dlg, f"PDF GENERADO:\n{os.path.basename(ruta)}")
            if sys.platform == "win32":
                os.startfile(ruta)
        except Exception as exc:
            fitts_toast.mostrar_toast(parent_dlg, f"ERROR GENERANDO PDF: {exc}", exito=False)

    def _exportar_csv(self, parent_dlg):
        nombre_usr = str(self.datos_usuario.get("nombre", "usuario")).replace(" ", "_")
        sug_nom = f"Reporte_Web_{nombre_usr}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        ruta, _ = QFileDialog.getSaveFileName(parent_dlg, "Exportar Reporte CSV", sug_nom, "CSV (*.csv)")
        if not ruta:
            return

        try:
            with open(ruta, "w", encoding="utf-8-sig", newline="") as archivo:
                writer = csv.writer(archivo)
                writer.writerow(["FITTS LAB - REPORTE DE EVALUACIÓN WEB"])
                writer.writerow(["Usuario", self.datos_usuario.get("nombre", "")])
                writer.writerow(["Conjunto", self.conjunto_nombre])
                writer.writerow([])
                writer.writerow(["Tarea", "Resultado", "URL", "Selector", "A", "W", "ID", "MT Teórico", "MT Real", "Delta"])
                for r in self.resultados:
                    writer.writerow([
                        r.get("nombre", ""),
                        "Éxito" if r.get("exito") else "Fallo",
                        r.get("url", ""),
                        r.get("selector_css", ""),
                        r.get("A", ""),
                        r.get("W", ""),
                        r.get("ID", ""),
                        r.get("mt_teorico", ""),
                        r.get("mt_real", ""),
                        r.get("delta", "")
                    ])
            fitts_toast.mostrar_toast(parent_dlg, f"CSV EXPORTADO:\n{os.path.basename(ruta)}")
        except Exception as exc:
            fitts_toast.mostrar_toast(parent_dlg, f"ERROR EXPORTANDO CSV: {exc}", exito=False)

    def _volver_al_inicio(self):
        self._timer_conteo.stop()
        self._tarea_activa = False
        self.volver_a_inicio.emit()
