"""
viewmodel/fitts_usuario_vm.py — ViewModel para el Módulo Usuario
================================================================
Controla el flujo de ejecución de pruebas de la Ley de Fitts:
sesión de usuario, carga de tareas (JSON / MongoDB), navegación
de tareas, cronometraje, registro de resultados, mapa de calor,
y generación de reportes (CSV / PDF).
"""

import sys
import os
import json
import base64
import subprocess
from datetime import datetime

from PyQt6.QtCore import QObject, pyqtSignal, Qt
from PyQt6.QtWidgets import QFileDialog, QDialog
from PyQt6.QtGui import QPixmap, QColor

from model.fitts_model import calc_ID, calc_MT

try:
    import db.fitts_db as fitts_db
    import view.fitts_login_view as fitts_login_view
    import view.fitts_toast as fitts_toast
    MONGO_OK = True
except ImportError:
    try:
        import db as fitts_db
        import view.fitts_login_view as fitts_login_view
        import view.fitts_toast as fitts_toast
        MONGO_OK = True
    except ImportError:
        MONGO_OK = False


class FittsUsuarioViewModel(QObject):
    """
    ViewModel del módulo Usuario.
    Maneja el estado y la lógica de pruebas de Fitts.
    """
    volver_a_inicio = pyqtSignal()

    def __init__(self, view, model=None):
        super().__init__()
        self.view = view
        self.model = model

        # Estado del módulo
        self.tareas = []
        self.pixmaps = {}    # key -> QPixmap
        self.idx_actual = -1
        self.resultados = []
        self.tareas_completadas = set()
        self.dir_json = ""
        self.usuario_actual = None
        self.datos_usuario = {}
        self.mongo_activo = False
        self.conjunto_actual_id = None
        self.conjunto_actual_nom = ""
        self._salida_intencional = False

        self._conectar_vista()

    def _conectar_vista(self):
        if not self.view:
            return

        # Barra superior
        if hasattr(self.view, "btn_cargar"):
            self.view.btn_cargar.clicked.connect(self._cargar_json)
        if hasattr(self.view, "btn_mongo_u"):
            self.view.btn_mongo_u.clicked.connect(self._cargar_mongodb)
        if hasattr(self.view, "btn_cerrar"):
            self.view.btn_cerrar.clicked.connect(self._cerrar_y_guardar_sesion)
        if hasattr(self.view, "btn_csv"):
            self.view.btn_csv.clicked.connect(self._exportar_csv)
        if hasattr(self.view, "btn_pdf"):
            self.view.btn_pdf.clicked.connect(self._generar_pdf)
        if hasattr(self.view, "btn_toggle_tareas"):
            self.view.btn_toggle_tareas.clicked.connect(self._toggle_tareas)
        if hasattr(self.view, "btn_volver"):
            self.view.btn_volver.clicked.connect(self._cerrar_y_guardar_sesion)

        # Controles de prueba
        if hasattr(self.view, "btn_iniciar"):
            self.view.btn_iniciar.clicked.connect(self._iniciar_prueba)
        if hasattr(self.view, "btn_repetir"):
            self.view.btn_repetir.clicked.connect(self._repetir)
        if hasattr(self.view, "btn_siguiente"):
            self.view.btn_siguiente.clicked.connect(self._siguiente_tarea)

        # Canvas y lista
        if hasattr(self.view, "canvas"):
            self.view.canvas.prueba_completada.connect(self._on_resultado)
            self.view.canvas.tiempo_agotado.connect(self._mostrar_tiempo_agotado)
        if hasattr(self.view, "lista_tareas"):
            self.view.lista_tareas.currentRowChanged.connect(self._seleccionar_tarea)

    def arrancar(self):
        self._abrir_carga_datos()

    def _abrir_carga_datos(self):
        dlg = fitts_login_view.DialogoCargarDatos(
            self.view,
            cargar_json=self._cargar_json,
            cargar_mongo=self._cargar_mongodb,
            tiene_tareas=lambda: bool(self.tareas),
        )
        if dlg.exec() != QDialog.DialogCode.Accepted:
            self._volver_al_inicio()
            return

        dlg_registro = fitts_login_view.DialogoRegistroUsuario(self.view)
        if dlg_registro.exec() != QDialog.DialogCode.Accepted:
            self._volver_al_inicio()
            return

        registro = dlg_registro.datos_usuario or {}
        self.datos_usuario = {
            "nombre": registro.get("nombres", registro.get("nombre", "")),
            "apellido": registro.get("apellidos", registro.get("apellido", "")),
            "edad": registro.get("edad"),
            "escolaridad": registro.get("escolaridad", ""),
            "correo": registro.get("correo", ""),
            "sitio_web": registro.get("sitio_web", ""),
            "navegador": registro.get("navegador", ""),
            "fecha_evaluacion": registro.get("fecha_evaluacion", ""),
        }
        self.usuario_actual = (
            f"{self.datos_usuario['nombre']} {self.datos_usuario['apellido']}".strip()
        )
        if hasattr(self.view, "lbl_usuario_u"):
            self.view.lbl_usuario_u.setText(f"👤  {self.usuario_actual}")
        if MONGO_OK:
            try:
                fitts_db.login_usuario(self.datos_usuario)
                self.mongo_activo = True
            except Exception as ex:
                fitts_toast.mostrar_toast(
                    self.view,
                    f"NO SE PUDO CONECTAR A MONGODB:\n{ex} — MODO LOCAL ACTIVADO",
                    exito=False,
                )
        fitts_toast.mostrar_toast(self.view, "REGISTRO ÉXITOSO", exito=True)

        dlg_info = fitts_login_view.DialogoInfoTiempo(self.view)
        if dlg_info.exec() != QDialog.DialogCode.Accepted:
            self._volver_al_inicio()

    def _mostrar_tiempo_agotado(self):
        fitts_login_view.DialogoTiempoAgotado(self.view).exec()

    # ── Sesión y Autenticación ─────────────────────────────────
    def _iniciar_sesion(self):
        if not MONGO_OK:
            return
        dlg = fitts_login_view.LoginDialog(self.view)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            self._volver_al_inicio()
            return
        datos_usuario = dlg.datos_usuario
        self.datos_usuario = datos_usuario or {}
        try:
            fitts_db.login_usuario(datos_usuario)
            self.usuario_actual = f"{datos_usuario.get('nombre', '')} {datos_usuario.get('apellido', '')}".strip()
            self.mongo_activo = True
            if hasattr(self.view, "lbl_usuario_u"):
                self.view.lbl_usuario_u.setText(f"👤  {self.usuario_actual}")
        except Exception as ex:
            fitts_toast.mostrar_toast(
                self.view,
                f"NO SE PUDO CONECTAR A MONGODB:\n{ex} — MODO LOCAL ACTIVADO",
                exito=False)

    # ── Carga de Tareas ───────────────────────────────────────
    def _cargar_json(self):
        ruta, _ = QFileDialog.getOpenFileName(
            self.view, "Abrir JSON de tareas", "", "JSON (*.json)"
        )
        if not ruta:
            return None
        self.dir_json = os.path.dirname(ruta)
        try:
            with open(ruta, encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, json.JSONDecodeError):
            fitts_toast.mostrar_toast(
                self.view, "IMPORTE UN JSON QUE NO ESTÉ VACÍO O CORRUPTO", exito=False
            )
            return False

        self.tareas = data.get("tareas", [])
        self.conjunto_actual_id = None
        self.conjunto_actual_nom = data.get("nombre_conjunto", "")
        if not self.tareas:
            fitts_toast.mostrar_toast(
                self.view, "IMPORTE UN JSON QUE NO ESTÉ VACÍO O CORRUPTO", exito=False
            )
            return False
        self.pixmaps = {}
        self.resultados = []
        self.tareas_completadas = set()
        self.idx_actual = -1
        self.view.lista_tareas.clear()
        self.view.btn_pdf.setEnabled(False)
        self.view.btn_csv.setEnabled(False)

        for t in self.tareas:
            img_path = os.path.join(self.dir_json, t["imagen"])
            px = QPixmap(img_path)
            self.pixmaps[t["imagen"]] = px if not px.isNull() else None
            self.view.lista_tareas.addItem(f"  {t['nombre']}")

        self.view.lista_tareas.setCurrentRow(0)
        return True

    def _cargar_mongodb(self):
        if not MONGO_OK:
            fitts_toast.mostrar_toast(self.view, "MONGODB NO DISPONIBLE", exito=False)
            return False
        try:
            conjuntos = fitts_db.listar_conjuntos()
        except Exception as ex:
            fitts_toast.mostrar_toast(
                self.view, f"NO SE PUDO CONECTAR A MONGODB:\n{ex}", exito=False)
            return False
        if not conjuntos:
            fitts_toast.mostrar_toast(
                self.view, "NO HAY CONJUNTOS DE PRUEBA GUARDADOS EN MONGODB", exito=False)
            return False

        dlg = fitts_login_view.SelectorConjuntoDialog(conjuntos, self.view)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return None
        sel_id = dlg.conjunto_id_seleccionado
        if not sel_id:
            return None
        try:
            conjunto = fitts_db.obtener_conjunto(sel_id)
        except Exception as ex:
            fitts_toast.mostrar_toast(
                self.view, f"NO SE PUDO CARGAR EL CONJUNTO:\n{ex}", exito=False)
            return False

        self.tareas = []
        self.pixmaps = {}
        self.resultados = []
        self.tareas_completadas = set()
        self.idx_actual = -1
        self.conjunto_actual_id = sel_id
        self.conjunto_actual_nom = conjunto.get("nombre", "")
        self.view.lista_tareas.clear()
        self.view.btn_pdf.setEnabled(False)
        self.view.btn_csv.setEnabled(False)

        for t in conjunto.get("tareas", []):
            tc = dict(t)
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
            self.view.lista_tareas.addItem(f"  {tc['nombre']}")

        if self.tareas:
            self.view.lista_tareas.setCurrentRow(0)
        return True

    # ── Navegación y Ejecución de Tareas ──────────────────────
    def _seleccionar_tarea(self, idx):
        if idx < 0 or idx >= len(self.tareas):
            return
        self.idx_actual = idx
        tarea = self.tareas[idx]
        px = self.pixmaps.get(tarea["imagen"])
        if px:
            self.view.canvas.cargar_tarea(tarea, px)
        self.view.btn_iniciar.setEnabled(True)
        self.view.btn_repetir.setEnabled(False)
        self.view.btn_siguiente.setEnabled(False)
        self._actualizar_metricas(tarea)
        self.view.m_mtr.set("—")
        self.view.m_dif.set("—")

    def _actualizar_metricas(self, t):
        self.view.m_A.set(f"{t['A']:.0f}")
        self.view.m_W.set(str(t['W']))
        self.view.m_ID.set(f"{t['ID']:.3f}")
        self.view.m_mtt.set(f"{t['mt_teorico']:.1f}")

    def _toggle_tareas(self):
        visible = self.view.panel_tareas.isVisible()
        self.view.panel_tareas.setVisible(not visible)
        if visible:
            self.view.btn_toggle_tareas.setText("📋  Mostrar Tareas")
        else:
            self.view.btn_toggle_tareas.setText("📋  Ocultar Tareas")

    def _iniciar_prueba(self):
        if self.idx_actual < 0:
            return
        self.view.btn_iniciar.setEnabled(False)
        self.view.btn_repetir.setEnabled(False)
        self.view.btn_siguiente.setEnabled(False)
        if hasattr(self.view, "btn_cerrar"):
            self.view.btn_cerrar.setEnabled(False)

        tarea = self.tareas[self.idx_actual]
        descripcion = tarea.get("descripcion", "")
        nombre = tarea.get("nombre", "")

        try:
            dlg = fitts_login_view.DescripcionCountdownDialog(
                nombre, descripcion, segundos=3, parent=self.view
            )
            if dlg.exec() != QDialog.DialogCode.Accepted:
                self.view.btn_iniciar.setEnabled(True)
                if hasattr(self.view, "btn_cerrar"):
                    self.view.btn_cerrar.setEnabled(True)
                return
        except Exception:
            pass

        self.view.canvas.iniciar_directo()
        self.view.btn_siguiente.setEnabled(True)

    def _repetir(self):
        idx = self.idx_actual
        if idx >= 0:
            self._seleccionar_tarea(idx)
            self._iniciar_prueba()

    def _siguiente_tarea(self):
        if self.view.canvas.fase == self.view.canvas.FASE_MOVER:
            self.view.canvas.finalizar()
        siguiente = self.idx_actual + 1
        if siguiente < len(self.tareas):
            self.view.lista_tareas.setCurrentRow(siguiente)
            return
        dlg = fitts_login_view.DialogoFinalizado(self.view)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self.view.btn_csv.setVisible(True)
            self.view.btn_pdf.setVisible(True)
            self.view.btn_csv.setEnabled(True)
            self.view.btn_pdf.setEnabled(True)

    def _on_resultado(self, res: dict):
        self.resultados.append(res)
        self.tareas_completadas.add(self.idx_actual)
        self._actualizar_botones_reporte()

        self.view.m_mtr.set(f"{res['mt_real']:.0f}")
        diferencia = res["delta"]
        self.view.m_dif.set(
            f"{diferencia:+.0f}",
            "#3FB950" if diferencia <= 0 else "#E3B341",
        )
        self.view.btn_iniciar.setEnabled(True)
        self.view.btn_repetir.setEnabled(True)
        self.view.btn_siguiente.setEnabled(True)

        if self.mongo_activo and self.conjunto_actual_id:
            try:
                resultado_clean = {
                    clave: valor for clave, valor in res.items()
                    if clave not in ("heatmap", "trayectoria", "tiempos_tray")
                }
                fitts_db.guardar_resultado(
                    self.conjunto_actual_id,
                    self.conjunto_actual_nom,
                    self.usuario_actual,
                    resultado_clean,
                )
            except Exception:
                pass

        item_lista = self.view.lista_tareas.item(self.idx_actual)
        if item_lista:
            nombre = self.tareas[self.idx_actual]["nombre"]
            item_lista.setText(f"  ✓ {nombre}")
            item_lista.setForeground(QColor("#3FB950"))

    # ── Reportes ──────────────────────────────────────────────
    def _actualizar_botones_reporte(self):
        completas = bool(self.tareas) and len(self.tareas_completadas) >= len(self.tareas)
        self.view.btn_csv.setEnabled(completas)
        self.view.btn_pdf.setEnabled(completas)

    def _reportes_listos(self):
        if not (self.tareas and len(self.tareas_completadas) >= len(self.tareas)):
            fitts_toast.mostrar_toast(
                self.view,
                "COMPLETA TODAS LAS TAREAS ANTES DE GENERAR EL REPORTE",
                exito=False)
            return False
        return True

    def _exportar_csv(self):
        if not self._reportes_listos():
            return
        ruta, _ = QFileDialog.getSaveFileName(
            self.view, "Guardar Reporte CSV",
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
                writer.writerow(["Prueba", self.conjunto_actual_nom or ""])
                writer.writerow(["Usuario", self.usuario_actual or ""])
                writer.writerow(["Fecha", datetime.now().strftime("%d/%m/%Y %H:%M:%S")])
                writer.writerow([])
                writer.writerow([
                    "Tarea", "Inicio_X", "Inicio_Y", "Obj_X", "Obj_Y",
                    "Obj_W", "Obj_H", "A (px)", "W (px)", "ID (bits)",
                ])
                for tarea in self.tareas:
                    writer.writerow([
                        tarea.get("nombre", ""), tarea.get("ini_x", ""),
                        tarea.get("ini_y", ""), tarea.get("obj_x", ""),
                        tarea.get("obj_y", ""), tarea.get("obj_w", ""),
                        tarea.get("obj_h", ""), tarea.get("A", ""),
                        tarea.get("W", ""), tarea.get("ID", ""),
                    ])
                writer.writerow([])
                writer.writerow([
                    "Tarea", "Tiempo (ms)", "MT Teórico (ms)", "Δ (ms)",
                    "Clics", "Puntos_Trayectoria", "Duración_Trayectoria (s)",
                ])
                for resultado in self.resultados:
                    tiempos = resultado.get("tiempos_tray", [])
                    duracion = tiempos[-1] if tiempos else resultado.get("mt_real", 0) / 1000
                    writer.writerow([
                        resultado.get("nombre", ""),
                        f"{resultado.get('mt_real', 0):.1f}",
                        f"{resultado.get('mt_teorico', 0):.1f}",
                        f"{resultado.get('delta', 0):+.1f}",
                        resultado.get("cantidad_clics", 0),
                        len(resultado.get("trayectoria", [])),
                        f"{duracion:.3f}",
                    ])
            fitts_toast.mostrar_toast(
                self.view, f"REPORTE CSV GUARDADO EN:\n{ruta}")
        except Exception as ex:
            fitts_toast.mostrar_toast(
                self.view, f"NO SE PUDO GENERAR EL CSV:\n{ex}", exito=False)

    def _generar_pdf(self):
        if not self._reportes_listos():
            return

        ruta, _ = QFileDialog.getSaveFileName(
            self.view, "Guardar Reporte PDF",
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

            encabezados = [
                "Tarea", "A (px)", "W (px)", "ID (bits)",
                "MT Teórico (ms)", "MT Real (ms)", "Δ (ms)", "Clics",
            ]
            data = [encabezados]
            for resultado in self.resultados:
                data.append([
                    resultado["nombre"],
                    f"{resultado['A']:.0f}",
                    f"{resultado['W']}",
                    f"{resultado['ID']:.3f}",
                    f"{resultado['mt_teorico']:.1f}",
                    f"{resultado['mt_real']:.0f}",
                    f"{resultado['delta']:+.0f}",
                    str(resultado.get("cantidad_clics", 0)),
                ])

            col_widths = [1.6*inch, 0.7*inch, 0.6*inch, 0.7*inch,
                          1.0*inch, 0.9*inch, 0.8*inch, 0.7*inch]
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

            tabla.setStyle(estilo_tabla)
            elements.append(tabla)
            elements.append(Spacer(1, 18))

            n_total = len(self.resultados)
            tiempo_total = sum(resultado["mt_real"] for resultado in self.resultados)
            resumen_style = ParagraphStyle(
                'Resumen', parent=styles['Normal'],
                fontSize=10, spaceAfter=14,
                textColor=rl_colors.HexColor("#333333")
            )
            elements.append(Paragraph(
                f"<b>Total de pruebas:</b> {n_total}  |  "
                f"<b>Tiempo total:</b> {tiempo_total:.0f} ms",
                resumen_style,
            ))

            detalle_style = ParagraphStyle(
                'DetalleTitle', parent=styles['Heading2'],
                fontSize=14, spaceAfter=8,
                textColor=rl_colors.HexColor("#1F6FEB"),
            )
            elements.append(Paragraph("Detalle por Tarea", detalle_style))
            detalle = [["Tarea", "Puntos Trayectoria", "Duración (s)", "Clics"]]
            for resultado in self.resultados:
                tiempos = resultado.get("tiempos_tray", [])
                duracion = tiempos[-1] if tiempos else 0.0
                detalle.append([
                    resultado["nombre"],
                    str(len(resultado.get("trayectoria", []))),
                    f"{duracion:.3f}",
                    str(resultado.get("cantidad_clics", 0)),
                ])
            tabla_detalle = Table(
                detalle,
                colWidths=[2.5*inch, 1.5*inch, 1.5*inch, 1.0*inch],
                repeatRows=1,
            )
            tabla_detalle.setStyle(estilo_tabla)
            elements.append(tabla_detalle)
            elements.append(Spacer(1, 16))

            # Mapas de calor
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
                    elements.append(Paragraph(
                        f"<b>{r['nombre']}</b> — "
                        f"MT Real: {r['mt_real']:.0f}ms  |  "
                        f"MT Teórico: {r['mt_teorico']:.0f}ms",
                        lbl_style))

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
                self.view, f"REPORTE PDF GUARDADO EN:\n{ruta}")

            if sys.platform == 'win32':
                os.startfile(ruta)
            elif sys.platform == 'darwin':
                subprocess.Popen(['open', ruta])
            else:
                subprocess.Popen(['xdg-open', ruta])

        except ImportError:
            fitts_toast.mostrar_toast(
                self.view,
                "SE REQUIERE LA LIBRERIA 'REPORTLAB' PARA GENERAR PDFs\n"
                "Instálala con: pip install reportlab",
                exito=False)
        except Exception as ex:
            fitts_toast.mostrar_toast(
                self.view, f"NO SE PUDO GENERAR EL PDF:\n{ex}", exito=False)

    def _cerrar_y_guardar_sesion(self):
        # Validar si el canvas está en fase de ejecución activa (inició movimiento)
        if hasattr(self.view, "canvas") and hasattr(self.view.canvas, "fase"):
            if self.view.canvas.fase in (1, 2):  # FASE_INICIO o FASE_MOVER
                fitts_toast.mostrar_toast(
                    self.view, "DEBE FINALIZAR LA TAREA ACTUAL ANTES DE CERRAR LA SESIÓN", exito=False)
                return

        # Si hay resultados acumulados, guardar la sesión en MongoDB
        if self.resultados:
            try:
                if not self.mongo_activo and MONGO_OK:
                    fitts_db.conectar()
                    self.mongo_activo = True

                if self.mongo_activo:
                    conjunto_nom = self.conjunto_actual_nom or (
                        os.path.basename(self.dir_json) if self.dir_json else "Conjunto Local"
                    )
                    fitts_db.guardar_sesion_usuario(
                        self.datos_usuario,
                        self.conjunto_actual_id,
                        conjunto_nom,
                        self.resultados
                    )
                    fitts_toast.mostrar_toast(
                        self.view,
                        f"SESIÓN Y {len(self.resultados)} RESULTADOS GUARDADOS EN MONGODB\nUsuario: {self.usuario_actual}")
            except Exception as ex:
                fitts_toast.mostrar_toast(
                    self.view, f"ERROR AL GUARDAR SESIÓN EN MONGODB:\n{ex}", exito=False)

        self._volver_al_inicio()

    def _volver_al_inicio(self):
        self._salida_intencional = True
        self.volver_a_inicio.emit()
