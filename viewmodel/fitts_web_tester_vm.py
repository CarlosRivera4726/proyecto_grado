"""
viewmodel/fitts_web_tester_vm.py — ViewModel para el Módulo Tester Web
=====================================================================
Orquesta la lógica del Tester en el navegador:
- Inyección de scripts de inspección DOM en QWebEngineView.
- Puente bidireccional Python <-> JS con QWebChannel y runJavaScript.
- Cálculo en tiempo real de los parámetros de la Ley de Fitts.
- Persistencia de conjuntos de tareas web en MongoDB Atlas y exportación JSON.
"""

from PyQt6.QtCore import QTimer
import json
import os
from PyQt6.QtCore import QObject, pyqtSignal, pyqtSlot, QUrl
from PyQt6.QtWidgets import QFileDialog, QInputDialog, QMessageBox
from PyQt6.QtWebChannel import QWebChannel

from model.fitts_model import dist, w_menor, calc_ID, calc_MT, FittsModel
from model.fitts_web_scripts import QWEBCHANNEL_JS, JS_TESTER_INSPECTOR
import view.fitts_toast as fitts_toast

try:
    import db.fitts_db as fitts_db
    import view.fitts_login_view as fitts_login_view
    MONGO_OK = True
except ImportError:
    MONGO_OK = False


class FittsWebBridge(QObject):
    """Objeto puente registrado en QWebChannel para recibir eventos de JS."""
    elemento_seleccionado = pyqtSignal(dict)
    punto_inicio_seleccionado = pyqtSignal(dict)

    @pyqtSlot(str)
    def onElementSelected(self, json_str: str):
        try:
            datos = json.loads(json_str)
            self.elemento_seleccionado.emit(datos)
        except Exception as e:
            print("[FittsWebBridge] Error parseando elemento:", e)

    @pyqtSlot(str)
    def onStartPointSelected(self, json_str: str):
        try:
            datos = json.loads(json_str)
            self.punto_inicio_seleccionado.emit(datos)
        except Exception as e:
            print("[FittsWebBridge] Error parseando inicio:", e)


class FittsWebTesterViewModel(QObject):
    """
    ViewModel para FittsWebTesterView.
    """
    volver_a_inicio = pyqtSignal()

    def __init__(self, view, model=None):
        super().__init__()
        self.view = view
        self.model = model or FittsModel()

        # Estado del Tester Web
        self.tareas = []
        self.usuario_actual = "Tester"
        self.nombre_conjunto = ""
        self.elemento_activo = None
        self.punto_inicio = None
        self.metricas_actuales = {"A": 0.0, "W": 0.0, "ID": 0.0, "mt_teorico": 0.0}

        # Configuración del canal WebEngine y sondeo periódico de respaldo
        self._poll_timer = QTimer(self)
        self._poll_timer.setInterval(100)
        self._poll_timer.timeout.connect(self._poll_inspeccion)

        self.channel = QWebChannel(self.view.web_view.page())
        self.bridge = FittsWebBridge(self)
        self.channel.registerObject("fittsBridge", self.bridge)
        self.view.web_view.page().setWebChannel(self.channel)

        self._conectar_eventos()

    def arrancar(self, usuario="Tester"):
        self.usuario_actual = usuario or "Tester"
        # Cargar página inicial por defecto
        url_inicial = self.view.inp_url.text().strip() or "https://www.google.com"
        self._navegar_a_url(url_inicial)

    def _conectar_eventos(self):
        # Eventos de WebEngine
        self.view.web_view.loadFinished.connect(self._on_pagina_cargada)
        self.view.web_view.urlChanged.connect(self._on_url_cambiada)

        # Eventos del puente JS -> Python
        self.bridge.elemento_seleccionado.connect(self._on_elemento_seleccionado)
        self.bridge.punto_inicio_seleccionado.connect(self._on_punto_inicio_seleccionado)

        # Eventos de la vista
        self.view.solicitar_navegacion.connect(self._navegar_a_url)
        self.view.solicitar_marcar_objetivo.connect(self._activar_marcar_objetivo)
        self.view.solicitar_marcar_inicio.connect(self._activar_marcar_inicio)
        self.view.solicitar_limpiar.connect(self._limpiar_seleccion)
        self.view.solicitar_anadir_tarea.connect(self._anadir_tarea)
        self.view.solicitar_eliminar_tarea.connect(self._eliminar_tarea)
        self.view.solicitar_guardar_mongo.connect(self._guardar_mongo)
        self.view.solicitar_exportar_json.connect(self._exportar_json)
        self.view.solicitar_cargar_conjunto.connect(self._cargar_conjunto)
        self.view.solicitar_volver.connect(self._volver_al_inicio)

    def _navegar_a_url(self, url: str):
        if not (url.startswith("http://") or url.startswith("https://") or url.startswith("file://")):
            url = "https://" + url
        self.view.web_view.setUrl(QUrl(url))

    def _on_url_cambiada(self, qurl: QUrl):
        nueva_url = qurl.toString()
        self.view.inp_url.setText(nueva_url)

    def _on_pagina_cargada(self, ok: bool):
        if not ok:
            fitts_toast.mostrar_toast(self.view, "ERROR AL CARGAR LA PÁGINA WEB", exito=False)
            return

        # 1. Inyectar qwebchannel.js y conectar canal
        script_init_channel = f"""
        {QWEBCHANNEL_JS}
        if (typeof qt !== 'undefined' && qt.webChannelTransport) {{
            new QWebChannel(qt.webChannelTransport, function(ch) {{
                window.fittsBridge = ch.objects.fittsBridge;
            }});
        }}
        """
        self.view.web_view.page().runJavaScript(script_init_channel)

        # 2. Inyectar inspector de Tester
        self.view.web_view.page().runJavaScript(JS_TESTER_INSPECTOR)

    def _activar_marcar_objetivo(self):
        # Asegurar inyección del script en la página actual activa
        self.view.web_view.page().runJavaScript(JS_TESTER_INSPECTOR)
        self.view.web_view.page().runJavaScript("window.fittsSetMode('inspect_target');")
        self._poll_timer.start(100)
        fitts_toast.mostrar_toast(
            self.view,
            "MODO OBJETIVO: HAZ CLIC SOBRE EL ELEMENTO DESEADO EN LA PÁGINA"
        )

    def _activar_marcar_inicio(self):
        # Asegurar inyección del script en la página actual activa
        self.view.web_view.page().runJavaScript(JS_TESTER_INSPECTOR)
        self.view.web_view.page().runJavaScript("window.fittsSetMode('pick_start');")
        self._poll_timer.start(100)
        fitts_toast.mostrar_toast(
            self.view,
            "MODO INICIO: HAZ CLIC EN EL PUNTO DE LA PÁGINA DONDE COMENZARÁ EL MOUSE"
        )

    def _poll_inspeccion(self):
        """Sondeo periódico de alta fiabilidad para capturar la selección del DOM."""
        script_poll = """(function() {
            if (window.__lastSelectedElement) {
                var el = window.__lastSelectedElement;
                window.__lastSelectedElement = null;
                return { type: 'element', data: el };
            }
            if (window.__lastStartPoint) {
                var pt = window.__lastStartPoint;
                window.__lastStartPoint = null;
                return { type: 'start', data: pt };
            }
            return null;
        })()"""
        self.view.web_view.page().runJavaScript(script_poll, self._on_poll_resultado)

    def _on_poll_resultado(self, res):
        if not res or not isinstance(res, dict):
            return
        tipo = res.get("type")
        datos = res.get("data")
        if tipo == "element" and datos:
            self._poll_timer.stop()
            self._on_elemento_seleccionado(datos)
        elif tipo == "start" and datos:
            self._poll_timer.stop()
            self._on_punto_inicio_seleccionado(datos)

    def _limpiar_seleccion(self):
        self._poll_timer.stop()
        self.elemento_activo = None
        self.punto_inicio = None
        self.metricas_actuales = {"A": 0.0, "W": 0.0, "ID": 0.0, "mt_teorico": 0.0}
        self.view.limpiar_formulario_tarea()
        self.view.web_view.page().runJavaScript(
            "if (window.fittsClearHighlights) window.fittsClearHighlights();"
            "if (window.fittsSetMode) window.fittsSetMode('none');"
        )

    def _on_elemento_seleccionado(self, datos: dict):
        self.elemento_activo = datos
        self.view.actualizar_elemento_seleccionado(datos)

        # Sugerir nombre y descripción por defecto basados en el elemento
        texto_elem = datos.get("text", "").strip()
        tag = datos.get("tag", "").lower()
        if texto_elem:
            nombre_sug = f"Clic en {tag} '{texto_elem[:20]}'"
            desc_sug = f"Localiza y presiona '{texto_elem}'"
        else:
            nombre_sug = f"Clic en {tag} ({datos.get('id') or datos.get('classes') or 'elemento'})"
            desc_sug = f"Haz clic sobre el {tag} resaltado"

        if not self.view.inp_tarea_nom.text().strip():
            self.view.inp_tarea_nom.setText(nombre_sug)
        if not self.view.inp_tarea_desc.text().strip():
            self.view.inp_tarea_desc.setText(desc_sug)

        self._calcular_metricas()
        fitts_toast.mostrar_toast(self.view, f"ELEMENTO SELECCIONADO: <{datos.get('tag')}>")

    def _on_punto_inicio_seleccionado(self, datos: dict):
        x = datos.get("x", 0)
        y = datos.get("y", 0)
        self.punto_inicio = (x, y)
        self.view.actualizar_punto_inicio(x, y)
        self._calcular_metricas()
        fitts_toast.mostrar_toast(self.view, f"PUNTO DE INICIO FIJADO EN ({x}, {y})")

    def _calcular_metricas(self):
        if not self.elemento_activo or not self.punto_inicio:
            return

        ini_x, ini_y = self.punto_inicio
        # Centro del elemento objetivo
        elem_x = self.elemento_activo.get("x", 0)
        elem_y = self.elemento_activo.get("y", 0)
        elem_w = self.elemento_activo.get("width", 10)
        elem_h = self.elemento_activo.get("height", 10)

        centro_x = elem_x + elem_w / 2.0
        centro_y = elem_y + elem_h / 2.0

        # Ley de Fitts:
        # A: Distancia desde punto inicial al centro del objetivo
        a_dist = dist(ini_x, ini_y, centro_x, centro_y)
        # W: Menor dimensión del elemento (SMALLER OF)
        w_val = w_menor(elem_w, elem_h)
        # ID y MT
        id_val = calc_ID(a_dist, w_val)
        mt_teorico = calc_MT(a_dist, w_val)

        self.metricas_actuales = {
            "A": a_dist,
            "W": w_val,
            "ID": id_val,
            "mt_teorico": mt_teorico
        }
        self.view.actualizar_metricas_fitts(a_dist, w_val, id_val, mt_teorico)

    def _anadir_tarea(self):
        if not self.elemento_activo:
            fitts_toast.mostrar_toast(self.view, "DEBES SELECCIONAR UN ELEMENTO OBJETIVO (DOM)", exito=False)
            return

        if not self.punto_inicio:
            # Si no marcó inicio, usar el centro inferior del viewport como punto por defecto
            view_size = self.view.web_view.size()
            self.punto_inicio = (view_size.width() // 2, view_size.height() - 40)
            self.view.actualizar_punto_inicio(self.punto_inicio[0], self.punto_inicio[1])
            self._calcular_metricas()

        nombre = self.view.inp_tarea_nom.text().strip() or f"Tarea Web {len(self.tareas) + 1}"
        descripcion = self.view.inp_tarea_desc.text().strip() or "Interactúa con el elemento objetivo"

        url_actual = self.view.web_view.url().toString()

        tarea = {
            "tipo": "web",
            "url": url_actual,
            "selector_css": self.elemento_activo.get("selector", ""),
            "elemento_info": {
                "tag": self.elemento_activo.get("tag", ""),
                "id": self.elemento_activo.get("id", ""),
                "classes": self.elemento_activo.get("classes", ""),
                "text": self.elemento_activo.get("text", "")
            },
            "obj_x": self.elemento_activo.get("x", 0),
            "obj_y": self.elemento_activo.get("y", 0),
            "obj_w": self.elemento_activo.get("width", 1),
            "obj_h": self.elemento_activo.get("height", 1),
            "ini_x": self.punto_inicio[0],
            "ini_y": self.punto_inicio[1],
            "A": round(self.metricas_actuales["A"], 2),
            "W": round(self.metricas_actuales["W"], 2),
            "ID": round(self.metricas_actuales["ID"], 4),
            "mt_teorico": round(self.metricas_actuales["mt_teorico"], 2),
            "nombre": nombre,
            "descripcion": descripcion
        }

        self.tareas.append(tarea)
        self.view.refrescar_lista_tareas(self.tareas)
        self._limpiar_seleccion()
        fitts_toast.mostrar_toast(self.view, f"TAREA '{nombre}' AÑADIDA CON ÉXITO")

    def _eliminar_tarea(self, idx: int):
        if 0 <= idx < len(self.tareas):
            eliminada = self.tareas.pop(idx)
            self.view.refrescar_lista_tareas(self.tareas)
            fitts_toast.mostrar_toast(self.view, f"TAREA '{eliminada.get('nombre')}' ELIMINADA")

    def _guardar_mongo(self):
        if not self.tareas:
            fitts_toast.mostrar_toast(self.view, "EL CONJUNTO NO TIENE TAREAS PARA GUARDAR", exito=False)
            return

        if not MONGO_OK:
            fitts_toast.mostrar_toast(self.view, "NO HAY CONEXIÓN DISPONIBLE A MONGODB", exito=False)
            return

        sug_nom = self.nombre_conjunto or "Conjunto Web Fitts"
        nombre, ok = QInputDialog.getText(
            self.view, "Guardar Conjunto en MongoDB",
            "Ingresa el nombre para este conjunto de pruebas web:",
            text=sug_nom
        )
        if not ok or not nombre.strip():
            return

        try:
            cid = fitts_db.guardar_conjunto(nombre.strip(), self.tareas, self.usuario_actual)
            self.nombre_conjunto = nombre.strip()
            fitts_toast.mostrar_toast(self.view, f"CONJUNTO '{nombre}' GUARDADO EN MONGODB (ID: {cid[:8]}...)")
        except Exception as exc:
            fitts_toast.mostrar_toast(self.view, f"ERROR AL GUARDAR EN MONGODB: {exc}", exito=False)

    def _exportar_json(self):
        if not self.tareas:
            fitts_toast.mostrar_toast(self.view, "EL CONJUNTO NO TIENE TAREAS PARA EXPORTAR", exito=False)
            return

        sug_nom = (self.nombre_conjunto or "conjunto_fitts_web").lower().replace(" ", "_") + ".json"
        ruta, _ = QFileDialog.getSaveFileName(self.view, "Exportar Conjunto a JSON", sug_nom, "JSON (*.json)")
        if not ruta:
            return

        try:
            doc = {
                "tipo": "conjunto_web_fitts",
                "nombre": self.nombre_conjunto or "Conjunto Web",
                "creado_por": self.usuario_actual,
                "tareas": self.tareas
            }
            with open(ruta, "w", encoding="utf-8") as f:
                json.dump(doc, f, indent=2, ensure_ascii=False)
            fitts_toast.mostrar_toast(self.view, f"CONJUNTO EXPORTADO A:\n{os.path.basename(ruta)}")
        except Exception as exc:
            fitts_toast.mostrar_toast(self.view, f"ERROR AL EXPORTAR JSON: {exc}", exito=False)

    def _cargar_conjunto(self):
        # Diálogo para seleccionar JSON local
        ruta, _ = QFileDialog.getOpenFileName(self.view, "Cargar Conjunto Web desde JSON", "", "JSON (*.json)")
        if not ruta:
            return
        try:
            with open(ruta, "r", encoding="utf-8") as f:
                doc = json.load(f)
            tareas_cargadas = doc.get("tareas", [])
            if not tareas_cargadas:
                fitts_toast.mostrar_toast(self.view, "EL ARCHIVO NO CONTIENE TAREAS VÁLIDAS", exito=False)
                return

            self.tareas = tareas_cargadas
            self.nombre_conjunto = doc.get("nombre", os.path.splitext(os.path.basename(ruta))[0])
            self.view.refrescar_lista_tareas(self.tareas)

            # Si la primera tarea tiene URL, navegar a ella
            primera_url = self.tareas[0].get("url")
            if primera_url:
                self._navegar_a_url(primera_url)

            fitts_toast.mostrar_toast(self.view, f"CONJUNTO '{self.nombre_conjunto}' CARGADO ({len(self.tareas)} tareas)")
        except Exception as exc:
            fitts_toast.mostrar_toast(self.view, f"ERROR AL CARGAR JSON: {exc}", exito=False)

    def _volver_al_inicio(self):
        if self.tareas:
            reply = QMessageBox.question(
                self.view, "Salir del Módulo Tester Web",
                "¿Deseas salir al menú principal? Los cambios no guardados se perderán.",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
            )
            if reply != QMessageBox.StandardButton.Yes:
                return
        self.volver_a_inicio.emit()
