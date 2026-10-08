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
import threading
from datetime import datetime
from PyQt6.QtCore import QObject, pyqtSignal, pyqtSlot, QUrl, Qt
from PyQt6.QtWidgets import QApplication, QFileDialog, QInputDialog, QDialog
from PyQt6.QtWebChannel import QWebChannel
import qtawesome as qta

from config.theme import TEXTO
from model.fitts_model import dist, w_menor, calc_ID, calc_MT, FittsModel
from model.fitts_validadores import primer_termino, validar_url, mensaje_error_url, quitar_barra_final, validar_sin_caracteres_especiales, mensaje_error_caracteres_especiales
from model.fitts_web_scripts import QWEBCHANNEL_JS, JS_TESTER_INSPECTOR, JS_ADBLOCK
import view.fitts_toast as fitts_toast

try:
    import db.fitts_db as fitts_db
    import view.fitts_login_view as fitts_login_view
    from view.fitts_super_tester_view import DialogoPanelSuperTester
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
    # Resultado de la consulta de sesiones en MongoDB (lista o Exception)
    _sesiones_descargadas = pyqtSignal(object)

    def __init__(self, view, model=None):
        super().__init__()
        self.view = view
        self.model = model or FittsModel()
        self._sesiones_descargadas.connect(self._mostrar_historial_resultados)

        # Estado del Tester Web
        self.tareas = []
        self.datos_tester = {}
        self.usuario_actual = "Tester"
        self.nombre_conjunto = ""
        self.elemento_activo = None
        self.punto_inicio = None
        self.metricas_actuales = {"A": 0.0, "W": 0.0, "ID": 0.0, "mt_teorico": 0.0}
        self._editando_idx = None

        # Configuración del canal WebEngine y sondeo periódico de respaldo
        self._poll_timer = QTimer(self)
        self._poll_timer.setInterval(100)
        self._poll_timer.timeout.connect(self._poll_inspeccion)

        # Supervisión remota en vivo de sesiones de usuarios
        self._sesion_supervisada_id = None
        self._alerta_tester_abierta = False
        # Marca del último evento de objetivo ya atendido (evita reabrir el
        # diálogo mientras el usuario aún no consume el comando enviado)
        self._ultimo_evento_atendido = None
        # Fallos consecutivos de lectura (red/Mongo): solo detener al 3°
        self._fallos_poll_supervision = 0
        self._timer_supervision = QTimer(self)
        self._timer_supervision.setInterval(400)
        self._timer_supervision.timeout.connect(self._poll_supervision_en_vivo)

        self.channel = QWebChannel(self.view.web_view.page())
        self.bridge = FittsWebBridge(self)
        self.channel.registerObject("fittsBridge", self.bridge)
        self.view.web_view.page().setWebChannel(self.channel)

        self._conectar_eventos()

    def arrancar(self, usuario="Tester", datos_tester=None):
        if isinstance(usuario, dict) and datos_tester is None:
            datos_tester = usuario
            usuario = datos_tester.get("usuario", "Tester")

        self.datos_tester = datos_tester or {"usuario": usuario, "rol": "tester"}
        self.usuario_actual = self.datos_tester.get("usuario", usuario or "Tester")

        if hasattr(self.view, "configurar_sesion_tester"):
            self.view.configurar_sesion_tester(self.datos_tester)

        # Los botones de definir objetivo y posición inicial permanecen siempre visibles
        if hasattr(self.view, "mostrar_herramientas_definicion"):
            self.view.mostrar_herramientas_definicion(True)

        # El menú de inicio (registrar/importar) ya no es obligatorio al entrar.
        # Si no hay URL cargada, se navega por defecto a Google para que el navegador esté listo.
        url_actual = self.view.web_view.url().toString()
        if not url_actual or url_actual == "about:blank":
            self._navegar_a_url("https://www.google.com")

        if hasattr(self.view, "actualizar_url_principal"):
            self.view.actualizar_url_principal(getattr(self, "url_principal", "") or "")

    def _mostrar_dialogo_inicio(self, forzar_salida_al_cerrar=False):
        if not hasattr(fitts_login_view, "DialogInicioTester"):
            url_inicial = "https://www.google.com"
            self._navegar_a_url(url_inicial)
            return

        while True:
            dlg = fitts_login_view.DialogInicioTester(self.view)
            resultado = dlg.exec()
            if resultado == QDialog.DialogCode.Rejected or dlg.eleccion is None:
                if forzar_salida_al_cerrar:
                    self._volver_al_inicio()
                return
            if dlg.eleccion == "importar":
                if self._cargar_conjunto_inicio():
                    break
                continue
            if dlg.eleccion == "importar_mongo":
                if self._cargar_conjunto_mongo():
                    break
                continue
            if not self._flujo_registrar_prueba():
                continue
            break

    def _cargar_conjunto_inicio(self):
        ruta, _ = QFileDialog.getOpenFileName(self.view, "Cargar Conjunto Web desde JSON", "", "JSON (*.json)")
        if not ruta:
            return False
        try:
            with open(ruta, "r", encoding="utf-8") as f:
                doc = json.load(f)
            tareas_cargadas = doc.get("tareas", [])
            if not tareas_cargadas:
                fitts_toast.mostrar_toast(self.view, "EL ARCHIVO NO CONTIENE TAREAS VÁLIDAS", exito=False)
                return False

            nombre = doc.get("nombre", os.path.splitext(os.path.basename(ruta))[0])
            url_principal = doc.get("url_principal")
            self._aplicar_conjunto_cargado(tareas_cargadas, nombre, url_principal=url_principal)
            return True
        except Exception as exc:
            fitts_toast.mostrar_toast(self.view, f"ERROR AL CARGAR JSON: {exc}", exito=False)
            return False

    def _cargar_conjunto_mongo(self):
        """Permite al tester recuperar un conjunto de pruebas guardado antes en
        MongoDB, usando el mismo selector que el módulo usuario."""
        if not MONGO_OK:
            fitts_toast.mostrar_toast(self.view, "MONGODB NO ESTÁ DISPONIBLE", exito=False)
            return False
        try:
            conjuntos = fitts_db.listar_conjuntos()
        except Exception as exc:
            fitts_toast.mostrar_toast(self.view, f"NO SE PUDO CONECTAR A MONGODB:\n{exc}", exito=False)
            return False

        if not conjuntos:
            fitts_toast.mostrar_toast(self.view, "NO HAY CONJUNTOS DE PRUEBA EN MONGODB", exito=False)
            return False

        dlg = fitts_login_view.SelectorConjuntoDialog(conjuntos, self.view)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return False

        sel_id = dlg.conjunto_id_seleccionado
        if not sel_id:
            return False

        try:
            conjunto = fitts_db.obtener_conjunto(sel_id)
        except Exception as exc:
            fitts_toast.mostrar_toast(self.view, f"ERROR AL OBTENER EL CONJUNTO:\n{exc}", exito=False)
            return False

        tareas_cargadas = conjunto.get("tareas", [])
        if not tareas_cargadas:
            fitts_toast.mostrar_toast(self.view, "EL CONJUNTO SELECCIONADO NO TIENE TAREAS", exito=False)
            return False

        url_principal = conjunto.get("url_principal")
        self._aplicar_conjunto_cargado(
            tareas_cargadas,
            conjunto.get("nombre", "Conjunto MongoDB"),
            url_principal=url_principal
        )
        return True

    def _aplicar_conjunto_cargado(self, tareas_cargadas, nombre, url_principal=None):
        """Deja el conjunto cargado en el estado del tester y abre su página
        principal (o la primera tarea si no tiene). Compartido por la importación
        desde JSON y desde MongoDB."""
        self.tareas = tareas_cargadas
        self.nombre_conjunto = nombre
        self.url_principal = (
            url_principal
            or (self.tareas[0].get("url_principal") if self.tareas else None)
            or (self.tareas[0].get("url") if self.tareas else None)
        )
        self.view.refrescar_lista_tareas(self.tareas)

        url_destino = self.url_principal or (self.tareas[0].get("url") if self.tareas else None)
        if url_destino:
            self._navegar_a_url(url_destino)

        if hasattr(self.view, "actualizar_url_principal"):
            self.view.actualizar_url_principal(self.url_principal)

        if hasattr(self.view, "mostrar_herramientas_definicion"):
            self.view.mostrar_herramientas_definicion(True)

        fitts_toast.mostrar_toast(self.view, f"CONJUNTO '{self.nombre_conjunto}' CARGADO ({len(self.tareas)} tareas)")

    def _url_actual_registrable(self) -> str:
        """URL de la página abierta en el navegador, para ofrecerse al diálogo
        de registro. Se acepta cualquier página web real (http, https, con
        puerto, IP o intranet): el diálogo es quien valida al confirmar. Solo
        se descarta lo que no es una página navegable (about:, file:// y las
        páginas de error de Chromium)."""
        try:
            url_actual = self.view.web_view.url().toString().strip()
        except Exception:
            return ""
        if not url_actual.lower().startswith(("http://", "https://")):
            return ""
        return quitar_barra_final(url_actual)

    def _flujo_registrar_prueba(self, precargar_url=False):
        """precargar_url solo lo activa el flujo de exportación: cuando el
        tester ya está midiendo sobre una página y descubre que faltaba
        registrarla. En el menú de inicio el campo arranca vacío para que la
        URL se elija a propósito."""
        url_predefinida = self._url_actual_registrable() if precargar_url else ""
        dlg = fitts_login_view.DialogoRegistrarPrueba(
            es_web=True, parent=self.view, url_predefinida=url_predefinida)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return False
        self.nombre_conjunto = dlg.nombre
        if not self.datos_tester or not self.datos_tester.get("usuario"):
            self.usuario_actual = dlg.nombre
        url = dlg.url.strip() or "https://www.google.com"
        self.url_principal = url
        # Sincronizar tareas creadas previamente con la nueva URL principal si no tenían una asignada
        for t in self.tareas:
            if not t.get("url_principal") or t.get("url_principal") == t.get("url_objetivo"):
                t["url_principal"] = self.url_principal
        if hasattr(self.view, "actualizar_url_principal"):
            self.view.actualizar_url_principal(self.url_principal)
        # Si la URL confirmada es la que ya está abierta, no se renavega:
        # la página visible no se recarga ni pierde el estado de la prueba.
        if url != self.view.web_view.url().toString().strip():
            self._navegar_a_url(url)
        if hasattr(self.view, "mostrar_herramientas_definicion"):
            self.view.mostrar_herramientas_definicion(True)
        fitts_toast.mostrar_toast(
            self.view,
            "SIGA LOS PASOS DE LA PARTE SUPERIOR,\n"
            "PARA PODER GUARDAR LAS MÉTRICAS DE CADA TAREA")
        return True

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
        self.view.solicitar_editar_tarea.connect(self._editar_tarea)
        self.view.solicitar_exportar_y_guardar.connect(self._exportar_y_guardar)
        if hasattr(self.view, "solicitar_cambio_url_principal"):
            self.view.solicitar_cambio_url_principal.connect(self._on_url_principal_modificada)
        if hasattr(self.view, "solicitar_navegar_url_principal"):
            self.view.solicitar_navegar_url_principal.connect(self._on_solicitar_navegar_url_principal)
        if hasattr(self.view, "solicitar_ver_resultados"):
            self.view.solicitar_ver_resultados.connect(self._abrir_historial_resultados)
        if hasattr(self.view, "solicitar_panel_super_tester"):
            self.view.solicitar_panel_super_tester.connect(self._abrir_panel_super_tester)
        if hasattr(self.view, "solicitar_menu_inicio"):
            self.view.solicitar_menu_inicio.connect(lambda: self._mostrar_dialogo_inicio(forzar_salida_al_cerrar=False))
        if hasattr(self.view, "solicitar_supervisar_en_vivo"):
            self.view.solicitar_supervisar_en_vivo.connect(self._toggle_supervision_en_vivo)
        if hasattr(self.view, "solicitar_recargar_pagina"):
            self.view.solicitar_recargar_pagina.connect(self._recargar_pagina)
        self.view.solicitar_volver.connect(self._volver_al_inicio)

    def _on_url_principal_modificada(self, nueva_url: str):
        url_limpia = (nueva_url or "").strip()
        self.url_principal = url_limpia
        if url_limpia:
            for t in self.tareas:
                t["url_principal"] = url_limpia

    def _on_solicitar_navegar_url_principal(self):
        url = (getattr(self, "url_principal", "") or "").strip()
        if not url and hasattr(self.view, "inp_url_principal"):
            url = self.view.inp_url_principal.text().strip()
        if not url:
            fitts_toast.mostrar_toast(self.view, "INGRESE UNA URL PRINCIPAL PARA NAVEGAR", exito=False)
            return
        self._navegar_a_url(url)
        fitts_toast.mostrar_toast(self.view, "NAVEGANDO A LA URL PRINCIPAL")

    def _recargar_pagina(self):
        """Recarga la vista actual del navegador del tester sin tocar tareas,
        objetivos registrados ni configuración guardada."""
        self.view.web_view.reload()
        fitts_toast.mostrar_toast(self.view, "PÁGINA RECARGADA")

    def _navegar_a_url(self, url: str):
        if not url:
            return
        url = url.strip()
        if url == "about:blank" or url.startswith("file://"):
            self.view.web_view.setUrl(QUrl(url))
            return
        # Solo se valida el texto sin esquema que el tester escribió a mano:
        # una vez que ya trae http(s):// se respeta tal cual (puede ser una
        # intranet o localhost). Evita que 'hola mundo' navegue a basura.
        prefijado = not (url.startswith("http://") or url.startswith("https://"))
        if prefijado:
            url = "https://" + url
            if not validar_url(url):
                fitts_toast.mostrar_toast(self.view, mensaje_error_url(), exito=False)
                return
        self.view.web_view.setUrl(QUrl(quitar_barra_final(url)))

    def _on_url_cambiada(self, qurl: QUrl):
        nueva_url = qurl.toString()
        if hasattr(self.view, 'inp_url'):
            self.view.inp_url.setText(quitar_barra_final(nueva_url))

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

        # 3. Ocultar anuncios, popups y avisos de cookies (desactivado por solicitud)
        # self.view.web_view.page().runJavaScript(JS_ADBLOCK)

        # 4. Si había una tarea pendiente de edición tras navegar a una nueva página:
        if getattr(self, "_tarea_pendiente_edicion", None):
            t_edit = self._tarea_pendiente_edicion
            self._tarea_pendiente_edicion = None
            task_json = json.dumps(t_edit)
            js_call = f"if (window.fittsLoadTaskForEdit) {{ window.fittsLoadTaskForEdit({task_json}); }}"
            self.view.web_view.page().runJavaScript(js_call, self._on_task_loaded_for_edit)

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
        self.punto_inicio_pagina = None
        self.metricas_actuales = {"A": 0.0, "W": 0.0, "ID": 0.0, "mt_teorico": 0.0}
        self.view.limpiar_formulario_tarea()
        if self._editando_idx is not None:
            self._editando_idx = None
            self._restaurar_boton_anadir()
        self.view.web_view.page().runJavaScript(
            "if (window.fittsClearHighlights) window.fittsClearHighlights();"
            "if (window.fittsSetMode) window.fittsSetMode('none');"
        )

    def _on_elemento_seleccionado(self, datos: dict):
        self.elemento_activo = datos

        # Sugerir nombre y descripción por defecto basados en el elemento.
        # El texto visible solo muestra "Clic en <nombreDeEtiqueta>"; la
        # metadata técnica (selector, id, clases) se conserva aparte.
        tag = (datos.get("tag") or "elemento").lower()
        nombre_sug = f"Clic en {tag}"
        desc_sug = f"Haz clic sobre el {tag} resaltado"

        if not self.view.inp_tarea_nom.text().strip():
            self.view.inp_tarea_nom.setText(nombre_sug)

        if hasattr(self.view, "inp_tarea_url_obj") and not self.view.inp_tarea_url_obj.text().strip():
            u_act = self._url_actual_registrable() or self.view.web_view.url().toString()
            if u_act and u_act != "about:blank":
                self.view.inp_tarea_url_obj.setText(quitar_barra_final(u_act))

        self._calcular_metricas()
        fitts_toast.mostrar_toast(self.view, f"ELEMENTO SELECCIONADO: <{datos.get('tag')}>")

    def _on_punto_inicio_seleccionado(self, datos: dict):
        x = datos.get("x", 0)
        y = datos.get("y", 0)
        self.punto_inicio = (x, y)
        # Coordenadas de página (para overlays que deben seguir al documento)
        self.punto_inicio_pagina = (datos.get("page_x", x), datos.get("page_y", y))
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

        # Enviar coordenadas de PÁGINA: así los overlays viajan con el documento
        ini_px, ini_py = getattr(self, "punto_inicio_pagina", self.punto_inicio)
        elem_px = self.elemento_activo.get("page_x", elem_x)
        elem_py = self.elemento_activo.get("page_y", elem_y)

        js_call = (
            f"if (window.fittsRenderFeedback) window.fittsRenderFeedback("
            f"{ini_px}, {ini_py}, {elem_px}, {elem_py}, {elem_w}, {elem_h}, {a_dist}, {w_val});"
        )
        self.view.web_view.page().runJavaScript(js_call)

    def _anadir_tarea(self):
        if not self.elemento_activo:
            fitts_toast.mostrar_toast(self.view, "DEBES SELECCIONAR UN ELEMENTO OBJETIVO (DOM)", exito=False)
            return

        if not self.punto_inicio:
            fitts_toast.mostrar_toast(self.view, "DEBES FIJAR LA POSICIÓN INICIAL DE LA PRUEBA", exito=False)
            return

        nombre_manual = self.view.inp_tarea_nom.text().strip()
        if len(nombre_manual) > 255:
            fitts_toast.mostrar_toast(self.view, "EL NOMBRE DE LA TAREA NO DEBE SUPERAR LOS 255 CARACTERES", exito=False)
            return
        if nombre_manual and not validar_sin_caracteres_especiales(nombre_manual, permitir_numeros=True):
            fitts_toast.mostrar_toast(self.view, mensaje_error_caracteres_especiales("EL NOMBRE DE LA TAREA"), exito=False)
            return
        nombre = nombre_manual or f"Tarea Web {len(self.tareas) + 1}"

        url_objetivo = ""
        if hasattr(self.view, "inp_tarea_url_obj"):
            url_objetivo = self.view.inp_tarea_url_obj.text().strip()
        if not url_objetivo or url_objetivo == "about:blank":
            url_objetivo = self._url_actual_registrable() or self.view.web_view.url().toString()
        if url_objetivo:
            url_objetivo = quitar_barra_final(url_objetivo)
        if url_objetivo and url_objetivo != "about:blank" and not validar_url(url_objetivo):
            fitts_toast.mostrar_toast(self.view, mensaje_error_url(), exito=False)
            return

        # Capturar el scroll actual del navegador y guardarlo en la tarea:
        # así el usuario replica EXACTAMENTE la posición inicial de la prueba.
        self.view.web_view.page().runJavaScript(
            "(function(){ return { x: window.scrollX || window.pageXOffset || 0, "
            "y: window.scrollY || window.pageYOffset || 0 }; })()",
            lambda res: self._guardar_tarea_con_scroll(nombre, url_objetivo, res)
        )

    def _guardar_tarea_con_scroll(self, nombre: str, url_objetivo: str, scroll):
        try:
            if isinstance(scroll, dict):
                scroll_x = int(scroll.get("x", 0) or 0)
                scroll_y = int(scroll.get("y", 0) or 0)
            else:
                scroll_x, scroll_y = 0, 0
        except Exception:
            scroll_x, scroll_y = 0, 0

        view_size = self.view.web_view.size()

        descripcion = ""

        ini_px, ini_py = getattr(self, "punto_inicio_pagina", self.punto_inicio)
        elem_px = self.elemento_activo.get("page_x", self.elemento_activo.get("x", 0))
        elem_py = self.elemento_activo.get("page_y", self.elemento_activo.get("y", 0))
        url_princ = getattr(self, "url_principal", "")
        if hasattr(self.view, "inp_url_principal") and self.view.inp_url_principal.text().strip():
            url_princ = self.view.inp_url_principal.text().strip()
            self.url_principal = url_princ
        if not url_princ and self.tareas:
            url_princ = self.tareas[0].get("url_principal", "")
        if not url_princ:
            url_princ = url_objetivo
            self.url_principal = url_princ
        if hasattr(self.view, "actualizar_url_principal"):
            self.view.actualizar_url_principal(self.url_principal)

        tarea = {
            "tipo": "web",
            "url": url_objetivo,
            "url_objetivo": url_objetivo,
            "url_principal": url_princ,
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
            "obj_page_x": elem_px,
            "obj_page_y": elem_py,
            "ini_x": self.punto_inicio[0],
            "ini_y": self.punto_inicio[1],
            "ini_page_x": ini_px,
            "ini_page_y": ini_py,
            "scroll_x": scroll_x,
            "scroll_y": scroll_y,
            "resolucion_w": view_size.width(),
            "resolucion_h": view_size.height(),
            "A": round(self.metricas_actuales["A"], 2),
            "W": round(self.metricas_actuales["W"], 2),
            "ID": round(self.metricas_actuales["ID"], 4),
            "mt_teorico": round(self.metricas_actuales["mt_teorico"], 2),
            "nombre": nombre,
            "descripcion": descripcion
        }

        if self._editando_idx is not None and 0 <= self._editando_idx < len(self.tareas):
            self.tareas[self._editando_idx] = tarea
            self._editando_idx = None
            self._restaurar_boton_anadir()
        else:
            self.tareas.append(tarea)
            
        self.view.refrescar_lista_tareas(self.tareas)
        self._limpiar_seleccion()

        # Guardar en la colección 'paginas_objetivo' de MongoDB si no existe previamente (página limpia)
        if MONGO_OK:
            try:
                # Comprobar si ya existe en la colección para evitar duplicar
                if not fitts_db.existe_pagina_objetivo(url_princ, url_objetivo):
                    pm = self.view.web_view.grab()
                    if pm and not pm.isNull():
                        from PyQt6.QtCore import QBuffer, QIODevice
                        import base64
                        buf = QBuffer()
                        buf.open(QIODevice.OpenModeFlag.WriteOnly)
                        pm.save(buf, "JPEG", 85)
                        b64_img = base64.b64encode(buf.data().data()).decode("ascii")
                        w_img, h_img = pm.width(), pm.height()
                        usr_tester = self.usuario_actual
                        threading.Thread(
                            target=fitts_db.guardar_pagina_objetivo,
                            args=(url_princ, url_objetivo, b64_img, w_img, h_img, usr_tester),
                            daemon=True
                        ).start()
            except Exception as exc_db:
                print("[FittsWebTester] Error gestionando página objetivo en colección:", exc_db)

        fitts_toast.mostrar_toast(self.view, f"TAREA '{nombre}' GUARDADA CON ÉXITO")

    def _eliminar_tarea(self, idx: int):
        if 0 <= idx < len(self.tareas):
            eliminada = self.tareas.pop(idx)
            if self._editando_idx == idx:
                self._limpiar_seleccion()
            self.view.refrescar_lista_tareas(self.tareas)
            fitts_toast.mostrar_toast(self.view, f"TAREA '{eliminada.get('nombre')}' ELIMINADA")

    def _editar_tarea(self, idx: int):
        if hasattr(self.view, "mostrar_herramientas_definicion"):
            self.view.mostrar_herramientas_definicion(True)

        if 0 <= idx < len(self.tareas):
            t = self.tareas[idx]
            self.view.inp_tarea_nom.setText(t.get("nombre", ""))
            if hasattr(self.view, "inp_tarea_url_obj"):
                self.view.inp_tarea_url_obj.setText(t.get("url_objetivo") or t.get("url", ""))
            
            self.metricas_actuales = {
                "A": t.get("A", 0),
                "W": t.get("W", 0),
                "ID": t.get("ID", 0),
                "mt_teorico": t.get("mt_teorico", 0)
            }
            self.view.actualizar_metricas_fitts(t.get("A", 0), t.get("W", 0), t.get("ID", 0), t.get("mt_teorico", 0))
            
            self._editando_idx = idx
            self.view.btn_anadir_tarea.setText(" Guardar Cambios")
            self.view.btn_anadir_tarea.setIcon(qta.icon("fa5s.save", color=TEXTO))
            
            # Restaurar punto de inicio (página y viewport)
            ini_px = t.get("ini_page_x", t.get("ini_x", 0))
            ini_py = t.get("ini_page_y", t.get("ini_y", 0))
            self.punto_inicio_pagina = (ini_px, ini_py)
            self.punto_inicio = (t.get("ini_x", ini_px), t.get("ini_y", ini_py))
            
            # Restaurar elemento activo
            obj_px = t.get("obj_page_x", t.get("obj_x", 0))
            obj_py = t.get("obj_page_y", t.get("obj_y", 0))
            self.elemento_activo = {
                "tag": t.get("elemento_info", {}).get("tag", ""),
                "id": t.get("elemento_info", {}).get("id", ""),
                "classes": t.get("elemento_info", {}).get("classes", ""),
                "text": t.get("elemento_info", {}).get("text", ""),
                "selector": t.get("selector_css", ""),
                "x": t.get("obj_x", obj_px),
                "y": t.get("obj_y", obj_py),
                "page_x": obj_px,
                "page_y": obj_py,
                "width": t.get("obj_w", 1),
                "height": t.get("obj_h", 1)
            }

            # Navegar a la URL de la tarea solo si es genuinamente diferente
            tarea_url = t.get("url")
            url_actual = self.view.web_view.url().toString()
            
            def _urls_equivalentes(u1: str, u2: str) -> bool:
                if not u1 or not u2:
                    return False
                s1 = str(u1).strip().lower()
                s2 = str(u2).strip().lower()
                if s1 == s2:
                    return True
                def limpiar(s):
                    if s.startswith("https://"):
                        s = s[8:]
                    elif s.startswith("http://"):
                        s = s[7:]
                    if s.startswith("www."):
                        s = s[4:]
                    return s.rstrip("/")
                return limpiar(s1) == limpiar(s2)

            cambia_url = bool(tarea_url and tarea_url != "about:blank" and not _urls_equivalentes(tarea_url, url_actual))

            if cambia_url:
                self._tarea_pendiente_edicion = t
                self._navegar_a_url(tarea_url)
            else:
                self._tarea_pendiente_edicion = None
                # Inyectar inspector y cargar tarea en la página actual sin recargar
                self.view.web_view.page().runJavaScript(JS_TESTER_INSPECTOR)
                task_json = json.dumps(t)
                js_call = f"if (window.fittsLoadTaskForEdit) {{ window.fittsLoadTaskForEdit({task_json}); }}"
                self.view.web_view.page().runJavaScript(js_call, self._on_task_loaded_for_edit)
            
            fitts_toast.mostrar_toast(self.view, f"EDITANDO TAREA '{t.get('nombre')}'")

    def _on_task_loaded_for_edit(self, res):
        if not res or not isinstance(res, dict):
            return
        if self.elemento_activo and res.get("found"):
            self.elemento_activo["page_x"] = res.get("targetX", self.elemento_activo.get("page_x"))
            self.elemento_activo["page_y"] = res.get("targetY", self.elemento_activo.get("page_y"))
            self.elemento_activo["width"] = res.get("targetW", self.elemento_activo.get("width"))
            self.elemento_activo["height"] = res.get("targetH", self.elemento_activo.get("height"))

    def _exportar_y_guardar(self):
        # Exigir registro de la prueba antes de exportar
        if not self.nombre_conjunto:
            fitts_toast.mostrar_toast(
                self.view, "DEBES REGISTRAR LA PRUEBA ANTES DE EXPORTAR", exito=False)
            if not self._flujo_registrar_prueba(precargar_url=True):
                return

        if not self.tareas:
            fitts_toast.mostrar_toast(self.view, "EL CONJUNTO NO TIENE TAREAS PARA GUARDAR", exito=False)
            return

        view_size = self.view.web_view.size()
        resolucion_w = view_size.width()
        resolucion_h = view_size.height()

        # 1. Exportar JSON
        sug_nom = (self.nombre_conjunto or "conjunto_fitts_web").lower().replace(" ", "_") + ".json"
        ruta, _ = QFileDialog.getSaveFileName(self.view, "Exportar Conjunto a JSON", sug_nom, "JSON (*.json)")
        if not ruta:
            return

        if hasattr(self.view, "inp_url_principal") and self.view.inp_url_principal.text().strip():
            self.url_principal = self.view.inp_url_principal.text().strip()

        url_princ = getattr(self, "url_principal", "") or (self.tareas[0].get("url_principal", "") if self.tareas else "")
        self.url_principal = url_princ
        for t in self.tareas:
            t["url_principal"] = url_princ

        try:
            doc = {
                "tipo": "conjunto_web_fitts",
                "nombre": self.nombre_conjunto or "Conjunto Web",
                "url_principal": url_princ,
                "creado_por": self.usuario_actual,
                "resolucion_w": resolucion_w,
                "resolucion_h": resolucion_h,
                "tareas": self.tareas
            }
            with open(ruta, "w", encoding="utf-8") as f:
                json.dump(doc, f, indent=2, ensure_ascii=False)
            fitts_toast.mostrar_toast(self.view, f"CONJUNTO EXPORTADO A:\n{os.path.basename(ruta)}")
        except Exception as exc:
            fitts_toast.mostrar_toast(self.view, f"ERROR AL EXPORTAR JSON: {exc}", exito=False)
            return

        # 2. Guardar MongoDB
        if not MONGO_OK:
            fitts_toast.mostrar_toast(self.view, "NO HAY CONEXIÓN A MONGODB PARA GUARDAR EN LA NUBE", exito=False)
            return

        nombre_bd = self.nombre_conjunto or "Conjunto Web Fitts"
        try:
            cid = fitts_db.guardar_conjunto(
                nombre_bd.strip(),
                self.tareas,
                self.usuario_actual,
                resolucion_w=resolucion_w,
                resolucion_h=resolucion_h,
                url_principal=url_princ
            )
            self.nombre_conjunto = nombre_bd.strip()
            fitts_toast.mostrar_toast(self.view, f"CONJUNTO '{nombre_bd.strip()}' GUARDADO EN MONGODB (ID: {cid[:8]}...)")
        except Exception as exc:
            fitts_toast.mostrar_toast(self.view, f"ERROR AL GUARDAR EN MONGODB: {exc}", exito=False)

    def _restaurar_boton_anadir(self):
        """Restaura el botón 'Añadir Tarea' a su texto e icono originales."""
        self.view.btn_anadir_tarea.setText(" Añadir Tarea al Conjunto")
        self.view.btn_anadir_tarea.setIcon(qta.icon("fa5s.plus", color=TEXTO))

    def _limpiar_datos(self):
        self.tareas = []
        self.nombre_conjunto = ""
        self._editando_idx = None
        self._limpiar_seleccion()
        self.view.refrescar_lista_tareas(self.tareas)
        self.view.inp_tarea_nom.clear()
        if hasattr(self.view, 'inp_url'):
            self.view.inp_url.clear()
        self._restaurar_boton_anadir()
        self.view.actualizar_metricas_fitts(0, 0, 0, 0)
        if hasattr(self.view, "mostrar_herramientas_definicion"):
            self.view.mostrar_herramientas_definicion(True)
        self._navegar_a_url("about:blank")

    def _abrir_historial_resultados(self):
        if not MONGO_OK:
            fitts_toast.mostrar_toast(
                self.view, "MONGODB NO ESTÁ DISPONIBLE EN ESTE ENTORNO", exito=False)
            return

        # Consulta en hilo de fondo para no congelar la UI
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)

        def _work():
            try:
                datos = fitts_db.listar_sesiones_resultados()
            except Exception as ex:
                datos = ex
            # Se emite desde el hilo worker; Qt lo entrega en el hilo principal
            self._sesiones_descargadas.emit(datos)

        threading.Thread(target=_work, daemon=True).start()

    def _mostrar_historial_resultados(self, datos):
        # Restaurar el cursor ANTES de abrir el diálogo, no después
        QApplication.restoreOverrideCursor()
        if isinstance(datos, Exception):
            fitts_toast.mostrar_toast(
                self.view, f"ERROR AL CONSULTAR HISTORIAL EN MONGODB:\n{datos}", exito=False)
            return
        if not datos:
            fitts_toast.mostrar_toast(
                self.view, "NO SE ENCONTRARON PRUEBAS DE USUARIOS EN MONGODB")
            return
        dlg = fitts_login_view.DialogoHistorialPruebasTester(datos, parent=self.view)
        dlg.exec()

    def _abrir_panel_super_tester(self):
        if not self.datos_tester or self.datos_tester.get("rol") != "super_tester":
            fitts_toast.mostrar_toast(self.view, "ACCESO EXCLUSIVO A SUPER TESTER", exito=False)
            return

        try:
            dlg = DialogoPanelSuperTester(self.datos_tester, parent=self.view)
            dlg.exec()
            if hasattr(self.view, "configurar_sesion_tester"):
                self.view.configurar_sesion_tester(self.datos_tester)
        except Exception as exc:
            fitts_toast.mostrar_toast(self.view, f"ERROR AL ABRIR PANEL SUPER TESTER:\n{exc}", exito=False)

    def _detener_supervision_en_vivo(self, silencioso=False):
        if self._sesion_supervisada_id and MONGO_OK:
            try:
                fitts_db.marcar_supervision_tester(self._sesion_supervisada_id, activo=False)
            except Exception:
                pass
        self._timer_supervision.stop()
        self._sesion_supervisada_id = None
        self._alerta_tester_abierta = False
        self._ultimo_evento_atendido = None
        self._fallos_poll_supervision = 0
        if hasattr(self.view, "btn_supervisar"):
            self.view.btn_supervisar.setText(" Supervisar en Vivo")
            self.view.btn_supervisar.setIcon(qta.icon("fa5s.satellite-dish", color=TEXTO))
        if not silencioso:
            fitts_toast.mostrar_toast(self.view, "SUPERVISIÓN EN VIVO DETENIDA")

    def _toggle_supervision_en_vivo(self):
        if not MONGO_OK:
            fitts_toast.mostrar_toast(self.view, "MONGODB NO ESTÁ DISPONIBLE EN ESTE ENTORNO", exito=False)
            return

        if self._sesion_supervisada_id:
            self._detener_supervision_en_vivo()
            return

        try:
            activas = fitts_db.listar_sesiones_en_vivo_activas()
        except Exception as e:
            fitts_toast.mostrar_toast(self.view, f"ERROR AL CONSULTAR SESIONES EN VIVO:\n{e}", exito=False)
            return

        if not activas:
            fitts_toast.mostrar_toast(self.view, "NO HAY SESIONES EN VIVO ACTIVAS DE USUARIOS", exito=False)
            return

        # Diálogo en su propia ventana: lista los usuarios con prueba en vivo
        # (nombre completo, conjunto y estado) para elegir a quién supervisar.
        try:
            from view.fitts_web_tester_view import DialogoSeleccionSupervisionEnVivo
            dlg = DialogoSeleccionSupervisionEnVivo(activas, parent=self.view)
        except Exception as e:
            fitts_toast.mostrar_toast(self.view, f"ERROR AL MOSTRAR LISTADO EN VIVO:\n{e}", exito=False)
            return
        if dlg.exec() != QDialog.DialogCode.Accepted or not dlg.sesion_seleccionada:
            return

        sesion_elegida = None
        for s in activas:
            if str(s.get("sesion_id") or s.get("_id", "")) == dlg.sesion_seleccionada:
                sesion_elegida = s
                break
        if sesion_elegida is None:
            return

        self._sesion_supervisada_id = str(sesion_elegida.get("sesion_id") or sesion_elegida.get("_id"))
        self._ultimo_evento_atendido = None
        self._fallos_poll_supervision = 0
        if MONGO_OK:
            try:
                fitts_db.marcar_supervision_tester(self._sesion_supervisada_id, activo=True)
            except Exception:
                pass
        usuario_nom = sesion_elegida.get("usuario", "Usuario")
        if hasattr(self.view, "btn_supervisar"):
            self.view.btn_supervisar.setText(f" Supervisando: {usuario_nom}")
            self.view.btn_supervisar.setIcon(qta.icon("fa5s.stop", color="#e74c3c"))

        self._timer_supervision.start()
        fitts_toast.mostrar_toast(self.view, f"SUPERVISANDO A: {usuario_nom.upper()}")

    def _poll_supervision_en_vivo(self):
        if not self._sesion_supervisada_id or self._alerta_tester_abierta:
            return

        try:
            doc = fitts_db.consultar_estado_sesion_en_vivo(self._sesion_supervisada_id)
        except Exception as e:
            print("[Supervisión] Error consultando estado:", e)
            return

        # Documento ausente o red caída: NO detener al primer fallo (un corte
        # transitorio de Atlas no debe matar la supervisión). Detener solo tras
        # 3 lecturas fallidas consecutivas (~1.2 s sin respuesta).
        if doc is None:
            self._fallos_poll_supervision += 1
            if self._fallos_poll_supervision >= 3:
                self._detener_supervision_en_vivo()
            return
        self._fallos_poll_supervision = 0

        # La sesión terminó si el estado ya no es en_curso/esperando_aprobacion
        # (p.ej. "completada" al cerrar o finalizar el usuario). Auto-detener
        # como el stop manual.
        estado = doc.get("estado")
        if estado not in ("en_curso", "esperando_aprobacion"):
            self._detener_supervision_en_vivo()
            return

        # Sesión abandonada: sigue "en_curso" pero el latido supera 60 s
        # (el usuario cerró a la fuerza o la app murió).
        actualizado = doc.get("actualizado_en")
        if isinstance(actualizado, datetime):
            from datetime import timezone
            if actualizado.tzinfo is None:
                actualizado = actualizado.replace(tzinfo=timezone.utc)
            if (datetime.now(timezone.utc) - actualizado).total_seconds() > 60:
                self._detener_supervision_en_vivo()
                return

        if estado == "esperando_aprobacion":
            evento = doc.get("ultimo_evento") or {}
            # Evita reabrir el diálogo mientras el usuario aún no consume el
            # comando ya enviado para ESTE evento (carrera 350 ms vs 400 ms).
            marca = evento.get("timestamp") or str(actualizado)
            if marca and marca == self._ultimo_evento_atendido:
                return
            self._ultimo_evento_atendido = marca

            print(f"[Supervisión] Objetivo detectado en sesión {self._sesion_supervisada_id}: abriendo diálogo de aprobación")
            self._alerta_tester_abierta = True
            try:
                from view.fitts_web_usuario_view import DialogoAvisoTesterObjetivo
                dlg = DialogoAvisoTesterObjetivo(parent=self.view, **evento)
                dlg.exec()
                if getattr(dlg, "accion", "") == "repetir":
                    fitts_db.enviar_comando_tester_en_vivo(self._sesion_supervisada_id, "repetir")
                    fitts_toast.mostrar_toast(self.view, "ORDEN ENVIADA: REPETIR TAREA")
                else:
                    fitts_db.enviar_comando_tester_en_vivo(self._sesion_supervisada_id, "continuar")
                    fitts_toast.mostrar_toast(self.view, "ORDEN ENVIADA: APROBAR Y CONTINUAR")
            except Exception as ex:
                print("[Supervisión] Error mostrando aviso modal:", ex)
                self._ultimo_evento_atendido = None  # permitir reintento
            finally:
                self._alerta_tester_abierta = False

    def _volver_al_inicio(self):
        if self._sesion_supervisada_id:
            self._detener_supervision_en_vivo()
        if self.tareas:
            dlg = fitts_login_view.DialogoConfirmarSalir(parent=self.view)
            if dlg.exec() != QDialog.DialogCode.Accepted:
                return
        self._limpiar_datos()
        self.volver_a_inicio.emit()
