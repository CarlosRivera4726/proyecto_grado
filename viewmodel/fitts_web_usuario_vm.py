"""
viewmodel/fitts_web_usuario_vm.py — ViewModel para el Módulo Usuario Web
=======================================================================
Controla el flujo de ejecución de pruebas en el navegador web:
- Inyección de scripts y marcadores invisibles en el DOM.
- Conteo regresivo de 5 segundos y posicionamiento automático del mouse.
- Registro de tiempos reales (MT_real), cálculo de desviaciones (delta) y éxito.
- Persistencia de resultados en MongoDB Atlas y exportación de reportes (PDF / CSV).
"""

from PyQt6.QtWidgets import QVBoxLayout, QLabel, QPushButton, QHBoxLayout, QFrame
import json
import os
import csv
import subprocess
import sys
import time
from datetime import datetime

from PyQt6.QtCore import QObject, pyqtSignal, pyqtSlot, QTimer, QPoint, QUrl
from PyQt6.QtWidgets import QDialog, QFileDialog, QMessageBox
from PyQt6.QtGui import QCursor
from PyQt6.QtWebChannel import QWebChannel

from model.fitts_model import FittsModel
from model.fitts_web_scripts import QWEBCHANNEL_JS, JS_USUARIO_RUNNER, JS_HEATMAPPER, JS_ADBLOCK
from model.fitts_validadores import validar_url, quitar_barra_final
import view.fitts_toast as fitts_toast

import view.fitts_login_view as fitts_login_view
try:
    import db.fitts_db as fitts_db
    MONGO_OK = True
except ImportError:
    try:
        import db as fitts_db
        MONGO_OK = True
    except ImportError:
        MONGO_OK = False


def _urls_coinciden(u1: str, u2: str) -> bool:
    """Compara si dos URLs corresponden a la misma página Web."""
    if not u1 or not u2:
        return False
    s1 = str(u1).strip().rstrip("/").lower()
    s2 = str(u2).strip().rstrip("/").lower()
    if "#" in s1:
        s1 = s1[:s1.find("#")]
    if "#" in s2:
        s2 = s2[:s2.find("#")]
    s1 = s1.rstrip("/")
    s2 = s2.rstrip("/")
    if s1 == s2:
        return True
    s1_net = s1.replace("http://", "").replace("https://", "").replace("www.", "")
    s2_net = s2.replace("http://", "").replace("https://", "").replace("www.", "")
    return s1_net == s2_net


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
        self.url_principal = None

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

        # Sincronización en tiempo real con Tester remoto vía MongoDB
        self.sesion_en_vivo_id = None
        self._resultado_pendiente = None
        self._dialogo_espera = None
        # True mientras un tester supervisa la prueba y se espera su aprobación
        self._espera_supervision_activa = False
        # True cuando el usuario cerró la tarea con "Detener prueba" (sin atinar)
        self._detener_manual = False
        self._timer_poll_comando = QTimer(self)
        self._timer_poll_comando.setInterval(350)
        self._timer_poll_comando.timeout.connect(self._verificar_comando_tester)

        # Latido de sesión en vivo: mantiene actualizado_en fresco cada 3s para que
        # la sesión esté activa en tiempo real y expire a los pocos segundos si se cierra.
        self._timer_heartbeat = QTimer(self)
        self._timer_heartbeat.setInterval(3000)
        self._timer_heartbeat.timeout.connect(self._enviar_heartbeat)

        # Configuración del canal WebEngine
        self.channel = QWebChannel(self.view.web_view.page())
        self.bridge = FittsWebUserBridge(self)
        self.channel.registerObject("fittsUserBridge", self.bridge)
        self.view.web_view.page().setWebChannel(self.channel)

        self._conectar_eventos()

    def arrancar(self, tareas=None, datos_usuario=None, conjunto_id=None, conjunto_nombre="", url_principal=None):
        self.datos_usuario = datos_usuario or {"nombre": "Usuario Web"}
        self.conjunto_id = conjunto_id
        self.conjunto_nombre = conjunto_nombre or "Prueba Web Fitts"
        self.url_principal = url_principal
        self.resultados = []
        self.idx_actual = 0
        self.sesion_en_vivo_id = None

        if tareas:
            self.tareas = tareas
            self._crear_sesion_en_vivo()
            self._aplicar_resolucion_tester()
            self._cargar_tarea_actual()
        else:
            # Solicitar carga de tareas si no fueron inyectadas
            self._abrir_selector_tareas()

    def _crear_sesion_en_vivo(self):
        """Publica la sesión en vivo en MongoDB SOLO cuando el usuario ya
        terminó el registro. Desde ese momento hasta que finalice del todo la
        prueba, la sesión puede ser supervisada por el tester."""
        if not MONGO_OK:
            return None
        try:
            self.sesion_en_vivo_id = fitts_db.crear_sesion_en_vivo(
                self.datos_usuario,
                conjunto_id=self.conjunto_id,
                conjunto_nombre=self.conjunto_nombre,
                total_tareas=len(self.tareas) if self.tareas else 1
            )
            if self.sesion_en_vivo_id and not self._timer_heartbeat.isActive():
                self._timer_heartbeat.start()
        except Exception as e:
            print("[FittsWebUsuario] Error creando sesión en vivo:", e)
            self.sesion_en_vivo_id = None
        return self.sesion_en_vivo_id

    def _aplicar_resolucion_tester(self):
        if not self.tareas:
            return
        tarea = self.tareas[self.idx_actual] if (0 <= self.idx_actual < len(self.tareas)) else self.tareas[0]
        w = tarea.get("resolucion_w") or getattr(self, "resolucion_w", None)
        h = tarea.get("resolucion_h") or getattr(self, "resolucion_h", None)
        if w and h:
            try:
                self.view.web_view.setFixedSize(int(w), int(h))
            except Exception as e:
                print(f"[FittsWebUsuario] Error ajustando resolución: {e}")

    def _pre_cargar_url_conjunto(self):
        """Precarga la URL principal del conjunto (o primera tarea) en el navegador en segundo plano
        apenas se selecciona el conjunto (JSON o MongoDB), de modo que mientras el
        usuario completa el registro, todos los recursos de la web ya se rendericen."""
        if not self.tareas and not getattr(self, "url_principal", None):
            return
        self._aplicar_resolucion_tester()
        url_t = getattr(self, "url_principal", None)
        if not url_t and self.tareas:
            url_t = self.tareas[0].get("url_principal") or self.tareas[0].get("url", "")
        if url_t:
            url_norm = self._url_efectiva(url_t)
            self._establecer_url_permitida(url_norm)
            self._set_permitir_redirects(True)
            self.view.web_view.setUrl(QUrl(url_norm))

    def _cargar_json(self):
        ruta, _ = QFileDialog.getOpenFileName(
            self.view, "Cargar Conjunto de Tareas Web desde JSON", "", "JSON (*.json)"
        )
        if not ruta:
            return None
        try:
            with open(ruta, "r", encoding="utf-8") as f:
                doc = json.load(f)
            tareas = doc.get("tareas", [])
            if not tareas:
                fitts_toast.mostrar_toast(self.view, "EL ARCHIVO NO CONTIENE TAREAS", exito=False)
                return False
            self.tareas = tareas
            self.conjunto_id = None
            self.conjunto_nombre = doc.get("nombre", os.path.splitext(os.path.basename(ruta))[0])
            self.url_principal = doc.get("url_principal")
            self.resolucion_w = doc.get("resolucion_w")
            self.resolucion_h = doc.get("resolucion_h")
            self._pre_cargar_url_conjunto()
            return True
        except Exception as exc:
            fitts_toast.mostrar_toast(self.view, f"ERROR AL CARGAR JSON: {exc}", exito=False)
            return False

    def _cargar_mongodb(self):
        if not MONGO_OK:
            fitts_toast.mostrar_toast(self.view, "MONGODB NO ESTÁ DISPONIBLE", exito=False)
            return False
        try:
            conjuntos = fitts_db.listar_conjuntos()
        except Exception as ex:
            fitts_toast.mostrar_toast(self.view, f"NO SE PUDO CONECTAR A MONGODB:\n{ex}", exito=False)
            return False

        if not conjuntos:
            fitts_toast.mostrar_toast(self.view, "NO HAY CONJUNTOS DE PRUEBA EN MONGODB", exito=False)
            return False

        dlg = fitts_login_view.SelectorConjuntoDialog(conjuntos, self.view)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return None

        sel_id = dlg.conjunto_id_seleccionado
        if not sel_id:
            return None

        try:
            conjunto = fitts_db.obtener_conjunto(sel_id)
            tareas = conjunto.get("tareas", [])
            if not tareas:
                fitts_toast.mostrar_toast(self.view, "EL CONJUNTO SELECCIONADO NO TIENE TAREAS", exito=False)
                return False
            self.tareas = tareas
            self.conjunto_id = sel_id
            self.conjunto_nombre = conjunto.get("nombre", "Conjunto MongoDB")
            self.url_principal = conjunto.get("url_principal")
            self.resolucion_w = conjunto.get("resolucion_w")
            self.resolucion_h = conjunto.get("resolucion_h")
            self._pre_cargar_url_conjunto()
            return True
        except Exception as ex:
            fitts_toast.mostrar_toast(self.view, f"ERROR AL OBTENER CONJUNTO:\n{ex}", exito=False)
            return False

    def _abrir_selector_tareas(self):
        dlg_cargar = fitts_login_view.DialogoCargarDatos(
            self.view,
            cargar_json=self._cargar_json,
            cargar_mongo=self._cargar_mongodb,
            tiene_tareas=lambda: bool(self.tareas),
        )
        if dlg_cargar.exec() != QDialog.DialogCode.Accepted:
            self._volver_al_inicio()
            return

        url_predefinida = ""
        if self.tareas and "url" in self.tareas[0]:
            url_predefinida = quitar_barra_final(self.tareas[0]["url"])

        dlg_registro = fitts_login_view.DialogoRegistroUsuario(self.view, url_predefinida)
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
        if MONGO_OK:
            try:
                fitts_db.login_usuario(self.datos_usuario)
            except Exception as ex:
                print("Error registrando usuario web en MongoDB:", ex)

        fitts_toast.mostrar_toast(self.view, "REGISTRO ÉXITOSO", exito=True)

        # La prueba queda "en vivo" apenas termina el registro, hasta que se
        # finaliza del todo la evaluación.
        self._crear_sesion_en_vivo()

        # Cargar directamente la primera página del conjunto sin más diálogos
        self._aplicar_resolucion_tester()
        self._cargar_tarea_actual()

    def _conectar_eventos(self):
        # Eventos WebEngine
        self.view.web_view.loadFinished.connect(self._on_pagina_cargada)
        self.view.web_view.urlChanged.connect(self._on_url_cambiada)

        # Eventos del puente JS -> Python
        self.bridge.clic_recibido.connect(self._on_clic_usuario)

        # Eventos de la vista
        self.view.solicitar_recargar_pagina.connect(self._recargar_pagina)
        self.view.solicitar_iniciar_tarea.connect(self._iniciar_tarea)
        self.view.solicitar_detener_prueba.connect(self._on_usuario_detiene)
        self.view.solicitar_repetir_tarea.connect(self._repetir_tarea)
        self.view.solicitar_volver.connect(self._volver_al_inicio)

    def _recargar_pagina(self):
        """Recarga la página web actual y restablece el estado para la tarea."""
        self._timer_conteo.stop()
        self._poll_timer.stop()
        self._bloquear_scroll(False)
        self._tarea_activa = False
        self._detener_manual = False
        self.view.reset_botones_nueva_tarea()
        # La recarga también puede redirigir del servidor: se abre la ventana
        # de redirects y se cierra al completarse la carga.
        self._set_permitir_redirects(True)
        self.view.web_view.reload()
        fitts_toast.mostrar_toast(self.view, "PÁGINA RECARGADA")

    def _url_efectiva(self, url):
        """Devuelve la URL equivalente para navegar (prefija https:// si la URL
        registrada no trae esquema y quita la barra final), sin alterar la URL
        original que se muestra en el formulario tal cual se registró."""
        if not url or url == "about:blank" or url.startswith("file://"):
            return url or "about:blank"
        url = str(url).strip()
        prefijado = not (url.startswith("http://") or url.startswith("https://"))
        if prefijado:
            url = "https://" + url
            if not validar_url(url):
                return "about:blank"
        return quitar_barra_final(url)

    def _establecer_url_permitida(self, url: str):
        """Sincroniza la URL permitida de la página bloqueada del usuario
        ANTES de navegar, para que el acceso a la web de la tarea no se bloquee."""
        pagina = self.view.web_view.page()
        if pagina is not None and hasattr(pagina, "url_permitida"):
            pagina.url_permitida = url

    def _set_modo_medicion(self, activo: bool):
        """Activa/desactiva el modo de medición."""
        pagina = self.view.web_view.page()
        if pagina is not None and hasattr(pagina, "modo_medicion"):
            pagina.modo_medicion = bool(activo)

    def _set_permitir_redirects(self, activo: bool):
        """Abre/cierra la ventana de redirecciones de carga inicial."""
        pagina = self.view.web_view.page()
        if pagina is not None and hasattr(pagina, "permitir_redirects"):
            pagina.permitir_redirects = bool(activo)

    def _cargar_tarea_actual(self):
        if self.idx_actual >= len(self.tareas):
            self._finalizar_sesion()
            return
            
        self._aplicar_resolucion_tester()
        self._clics_tarea_actual = 0
        tarea = self.tareas[self.idx_actual]
        url_inicio = getattr(self, "url_principal", None) or tarea.get("url_principal") or tarea.get("url", "about:blank")
        url = self._url_efectiva(url_inicio)
        self._establecer_url_permitida(url)
        # Ventana de redirects SOLO para este primer load de la tarea.
        self._set_permitir_redirects(True)

        # Actualizar textos de la barra de control
        self.view.set_info_tarea(
            self.idx_actual,
            len(self.tareas),
            tarea.get("nombre", f"Tarea {self.idx_actual + 1}"),
            tarea.get("descripcion", "Interactúa con el elemento objetivo")
        )
        self.view.reset_botones_nueva_tarea()
        self._tarea_activa = False

        # Si ya estamos en la URL de inicio, verificar si coincide con url_objetivo para armar o no
        url_actual = self.view.web_view.url().toString()
        if _urls_coinciden(url_actual, url):
            url_obj = tarea.get("url_objetivo") or tarea.get("url", "")
            if _urls_coinciden(url_actual, url_obj):
                self._armar_marcador_invisible()
            else:
                self.view.web_view.page().runJavaScript("if (window.fittsDisarmTask) window.fittsDisarmTask();")
        else:
            self.view.web_view.setUrl(QUrl(url))

    def _on_url_cambiada(self, qurl: QUrl):
        """Reinicia la trayectoria y mapa de calor dinámicamente al navegar de página.
        Si la nueva URL es la url_objetivo de la tarea, arma el marcador silenciosamente."""
        if not self._tarea_activa or not self.tareas or self.idx_actual >= len(self.tareas):
            return

        nueva_url = qurl.toString()
        if not nueva_url or nueva_url == "about:blank":
            return

        # Reiniciar mapa de calor/trayectoria en la nueva página
        self.view.web_view.page().runJavaScript("if (window.fittsResetTrajectory) window.fittsResetTrajectory();")

        tarea = self.tareas[self.idx_actual]
        url_objetivo = tarea.get("url_objetivo") or tarea.get("url", "")
        if _urls_coinciden(nueva_url, url_objetivo):
            # Llegó a la página objetivo silenciosamente: armar el objetivo
            self._armar_marcador_invisible()
        else:
            # Página intermedia: desarmar objetivo
            self.view.web_view.page().runJavaScript("if (window.fittsDisarmTask) window.fittsDisarmTask();")

    def _on_pagina_cargada(self, ok: bool):
        # La ventana de redirects de la tarea terminó
        self._set_permitir_redirects(False)

        if not ok:
            self._bloquear_scroll(False)
            fitts_toast.mostrar_toast(self.view, "ERROR AL CARGAR LA PÁGINA DE LA TAREA", exito=False)
            return

        # La URL definitiva pasa a ser la permitida
        self._establecer_url_permitida(self.view.web_view.url().toString())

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

        # 3. Comprobar si la página cargada es la url_objetivo o intermedia
        if self._tarea_activa and self.tareas and self.idx_actual < len(self.tareas):
            self.view.web_view.page().runJavaScript("if (window.fittsResetTrajectory) window.fittsResetTrajectory();")
            tarea = self.tareas[self.idx_actual]
            url_actual = self.view.web_view.url().toString()
            url_objetivo = tarea.get("url_objetivo") or tarea.get("url", "")
            if _urls_coinciden(url_actual, url_objetivo):
                self._armar_marcador_invisible()
            else:
                self.view.web_view.page().runJavaScript("if (window.fittsDisarmTask) window.fittsDisarmTask();")

            clics_base = getattr(self, '_clics_tarea_actual', 0)
            elapsed_ms = (time.time() - getattr(self, '_tiempo_inicio_tarea', time.time())) * 1000.0
            js_resume = f"""
            if (window.fittsStartTask) {{
                window.fittsStartTask({clics_base});
                window.__fittsStartTime = performance.now() - {elapsed_ms};
            }}
            """
            self.view.web_view.page().runJavaScript(js_resume)
        else:
            self._rearmar_y_reactivar_medicion()

    def _restaurar_posicion_tarea(self, tarea):
        """Restaura el scroll donde el tester fijó el inicio de la tarea.
        Usa el scroll guardado explícitamente (scroll_x/scroll_y); si la tarea
        es antigua, lo deriva del punto inicial (página − viewport). Devuelve
        False si la tarea no trae posición de inicio guardada."""
        sx = tarea.get("scroll_x")
        sy = tarea.get("scroll_y")
        if sx is None or sy is None:
            ini_x = tarea.get("ini_x")
            ini_y = tarea.get("ini_y")
            ini_px = tarea.get("ini_page_x")
            ini_py = tarea.get("ini_page_y")
            if ini_x is None or ini_y is None or ini_px is None or ini_py is None:
                return False
            sx = max(0, int(ini_px) - int(ini_x))
            sy = max(0, int(ini_py) - int(ini_y))
        else:
            sx = max(0, int(sx) or 0)
            sy = max(0, int(sy) or 0)
        # Restauración robusta: el scroller puede ser html o body según la
        # página (document.scrollingElement cubre ambos) y window.scrollTo es
        # el respaldo universal. Sin esto, en páginas que hacen scroll por
        # <body> el documento se quedaba arriba y solo el ratón se movía.
        self.view.web_view.page().runJavaScript(
            f"window.scrollTo({sx}, {sy});"
            f"var se = document.scrollingElement;"
            f"if (se) se.scrollTop = {sy};"
            f"if (document.documentElement) document.documentElement.scrollTop = {sy};"
            f"if (document.body) document.body.scrollTop = {sy};")
        return True

    def _armar_marcador_invisible(self):
        if not self.tareas or self.idx_actual >= len(self.tareas):
            return

        tarea = self.tareas[self.idx_actual]
        target_id = f"tarea_{self.idx_actual + 1}"

        task_data = {
            "selector": tarea.get("selector_css", ""),
            "selector_css": tarea.get("selector_css", ""),
            "target_id": target_id,
            "tag": tarea.get("elemento_info", {}).get("tag", ""),
            "id": tarea.get("elemento_info", {}).get("id", ""),
            "classes": tarea.get("elemento_info", {}).get("classes", ""),
            "text": tarea.get("elemento_info", {}).get("text", ""),
            "elemento_info": tarea.get("elemento_info", {}),
            "obj_x": tarea.get("obj_x", 0),
            "obj_y": tarea.get("obj_y", 0),
            "obj_w": tarea.get("obj_w", 1),
            "obj_h": tarea.get("obj_h", 1),
            "obj_page_x": tarea.get("obj_page_x", tarea.get("obj_x", 0)),
            "obj_page_y": tarea.get("obj_page_y", tarea.get("obj_y", 0)),
            "page_x": tarea.get("obj_page_x", tarea.get("obj_x", 0)),
            "page_y": tarea.get("obj_page_y", tarea.get("obj_y", 0)),
            "width": tarea.get("obj_w", 1),
            "height": tarea.get("obj_h", 1),
        }
        task_json = json.dumps(task_data)

        # Este llamado inserta el marcador en el elemento SIN NINGÚN EFECTO VISUAL
        js_arm = f"""
        if (window.fittsArmTask) {{
            window.fittsArmTask({task_json}, "{target_id}");
        }}
        """
        self.view.web_view.page().runJavaScript(js_arm)

    def _bloquear_scroll(self, bloquear: bool):
        # El usuario es totalmente libre de hacer scroll y mover el ratón
        pass

    def _rearmar_y_reactivar_medicion(self):
        """Re-etiqueta el marcador invisible del objetivo.
        Se invoca tras cada loadFinished: la página puede haber reemplazado el
        DOM y el runner reinyectado no debe dejar la medición sin objetivo."""
        self._armar_marcador_invisible()

    def _posicionar_cursor_inicio(self, ini_x, ini_y):
        """Método auxiliar de posicionamiento de cursor (no forzado durante la prueba)."""
        pass

    def _iniciar_tarea(self):
        if self._tarea_activa:
            return

        # Bloqueo estricto de navegación desde el countdown: el usuario no
        # debe salir de la web de la tarea por ningún clic/redirección.
        self._set_modo_medicion(True)
        self._conteo_segundos = 5
        # El usuario es libre de desplazarse y mover el ratón libremente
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

        # 0. Comprobar si la página actual coincide con url_objetivo
        tarea = self.tareas[self.idx_actual]
        url_actual = self.view.web_view.url().toString()
        url_obj = tarea.get("url_objetivo") or tarea.get("url", "")
        if _urls_coinciden(url_actual, url_obj):
            self._armar_marcador_invisible()
        else:
            self.view.web_view.page().runJavaScript("if (window.fittsDisarmTask) window.fittsDisarmTask();")

        # 1. Iniciar cronómetro invisible en JavaScript con los clics ya acumulados
        clics_base = getattr(self, '_clics_tarea_actual', 0)
        self.view.web_view.page().runJavaScript(f"if (window.fittsStartTask) window.fittsStartTask({clics_base});")

        self._tarea_activa = True
        self._tiempo_inicio_tarea = time.time()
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

        hit = datos.get("hit", False)
        duracion_ms = float(datos.get("duration_ms", 0.0))
        clics = datos.get("click_count", self._clics_tarea_actual + 1)
        tray = datos.get("trajectory", [])
        
        self._clics_tarea_actual = clics

        if hit:
            # Congelar el tiempo y detener la tarea inmediatamente
            self._tarea_activa = False
            self._poll_timer.stop()
            self.view.web_view.page().runJavaScript("if (window.fittsStopTask) window.fittsStopTask();")

            # Inmediatamente: si hay tester supervisando se muestra el diálogo
            # "Validando Información"; si no, error claro al usuario.
            self._comenzar_validacion_hit()

            tarea = self.tareas[self.idx_actual]
            self._iniciar_captura_completa(tarea, duracion_ms, hit=True)
        else:
            # Clic fuera del objetivo: acumular contador en silencio sin avisos
            # que distraigan al usuario. IMPORTANTE: _on_poll_click_resultado
            # detuvo el poll al consumir el clic; hay que REINICIARLO o tras
            # el primer clic no-objetivo ya no se detectaría el clic ganador.
            self._poll_timer.start(50)
            print(f"[FittsWebUsuario] Clic NO objetivo registrado (clics={clics}, t={duracion_ms:.0f}ms)")

    def _on_usuario_detiene(self):
        """'Detener prueba': el usuario nunca alcanzó el objetivo y decide
        terminar la tarea. Provoca el MISMO flujo que un clic en el objetivo
        (diálogos idénticos en el tester y en el usuario): congela la tarea,
        muestra la validación al instante y notifica con la captura."""
        if not self._tarea_activa:
            return

        self._tarea_activa = False
        self._poll_timer.stop()
        self.view.web_view.page().runJavaScript("if (window.fittsStopTask) window.fittsStopTask();")

        self._detener_manual = True
        self._comenzar_validacion_hit()

        tarea = self.tareas[self.idx_actual]
        duracion_ms = (time.time() - getattr(self, '_tiempo_inicio_tarea', time.time())) * 1000.0
        self._iniciar_captura_completa(tarea, duracion_ms, hit=False)

    def _hay_tester_supervisando(self) -> bool:
        """Consulta si un tester está supervisando la sesión en vivo del usuario."""
        if not (MONGO_OK and self.sesion_en_vivo_id):
            return False
        try:
            doc = fitts_db.consultar_estado_sesion_en_vivo(self.sesion_en_vivo_id)
        except Exception:
            return False
        return bool(doc and doc.get("supervisada_por"))

    def _comenzar_validacion_hit(self):
        """Al impactar el objetivo, decide el flujo de validación:
        - con tester supervisando: evitar bloqueos, mostrar al instante el
          diálogo "Validando Información" mientras el tester aprueba.
        - sin tester: toast de error para no dejar esperando al usuario."""
        self._espera_supervision_activa = False
        if not (MONGO_OK and self.sesion_en_vivo_id):
            fitts_toast.mostrar_toast(
                self.view,
                "MONGODB / SESIÓN EN VIVO NO DISPONIBLE: LA PRUEBA QUEDARÁ SIN SUPERVISIÓN",
                exito=False)
            return

        if not self._hay_tester_supervisando():
            fitts_toast.mostrar_toast(
                self.view,
                "ACTUALMENTE NO HAY UN TESTER SUPERVISANDO LA PRUEBA",
                exito=False)
            return

        self._espera_supervision_activa = True
        if hasattr(self.view, "set_esperando_evaluador"):
            self.view.set_esperando_evaluador()
        from view.fitts_web_usuario_view import DialogoEsperaValidacionTester
        if self._dialogo_espera is None:
            self._dialogo_espera = DialogoEsperaValidacionTester(parent=self.view)
        self._dialogo_espera.show()
        if not self._timer_poll_comando.isActive():
            self._timer_poll_comando.start()

    def _repetir_tarea(self):
        # Si ya se había registrado resultado para esta tarea, quitarlo
        if self.resultados and len(self.resultados) > self.idx_actual:
            self.resultados.pop()

        self._clics_tarea_actual = 0
        self._resultado_pendiente = None
        self._tarea_activa = False
        self._espera_supervision_activa = False
        self._detener_manual = False
        self._poll_timer.stop()
        self._timer_conteo.stop()
        self._bloquear_scroll(False)
        self.view.web_view.page().runJavaScript("if (window.fittsStopTask) window.fittsStopTask(); if (window.fittsStartTask) window.fittsStartTask(0);")
        self.view.reset_botones_nueva_tarea()

        if self.tareas and 0 <= self.idx_actual < len(self.tareas):
            tarea = self.tareas[self.idx_actual]
            url_inicio = getattr(self, "url_principal", None) or tarea.get("url_principal") or tarea.get("url", "about:blank")
            url = self._url_efectiva(url_inicio)
            self._establecer_url_permitida(url)
            self._set_permitir_redirects(True)
            url_actual = self.view.web_view.url().toString()
            if _urls_coinciden(url_actual, url):
                url_obj = tarea.get("url_objetivo") or tarea.get("url", "")
                if _urls_coinciden(url_actual, url_obj):
                    self._armar_marcador_invisible()
                else:
                    self.view.web_view.page().runJavaScript("if (window.fittsDisarmTask) window.fittsDisarmTask();")
            else:
                self.view.web_view.setUrl(QUrl(url))
        else:
            self._armar_marcador_invisible()

        fitts_toast.mostrar_toast(self.view, "TAREA REINICIADA: PRESIONA 'INICIAR TAREA' CUANDO ESTÉS LISTO")

    def _siguiente_tarea(self):
        if self._tarea_activa:
            self._poll_timer.stop()
            self._tarea_activa = False
            self._espera_supervision_activa = False
            self._detener_manual = False
            self.view.web_view.page().runJavaScript("if (window.fittsStopTask) window.fittsStopTask();")
            
            duracion_ms = (time.time() - getattr(self, '_tiempo_inicio_tarea', time.time())) * 1000.0
            tarea = self.tareas[self.idx_actual]
            self._iniciar_captura_completa(tarea, duracion_ms, hit=False)
        else:
            self.idx_actual += 1
            if self.idx_actual < len(self.tareas):
                self._cargar_tarea_actual()
            else:
                self._finalizar_sesion()

    def _iniciar_captura_completa(self, tarea, duracion_ms, hit):
        # La web del usuario JAMÁS cambia de tamaño, resolución ni scroll por
        # la captura. El informe necesita la página COMPLETA + heatmap completo
        # (recorrido del usuario sobre toda la web): por eso la imagen se
        # genera en una VISTA OCULTA aparte (mismo perfil/cookies), dimensionada
        # a las medidas del documento (docW x docH en CSS px, las mismas del
        # canvas del heatmap), mientras la vista visible permanece intacta.
        js_prepare = JS_HEATMAPPER + """
        \n(function(){
            var res = null;
            if (window.fittsGenerateHeatmapper) {
                try { res = window.fittsGenerateHeatmapper(); } catch(e) { console.error(e); }
            }
            return {
                trajectory: window.__fittsTrajectory || [],
                click_count: window.__fittsTotalClicks || 0,
                heatmap_res: res,
                scroll_x: window.scrollX || window.pageXOffset || 0,
                scroll_y: window.scrollY || window.pageYOffset || 0,
                view_w: window.innerWidth || 0,
                view_h: window.innerHeight || 0
            };
        })();
        """

        def on_prepared(res):
            try:
                if not isinstance(res, dict):
                    res = {}
            except Exception:
                res = {}
            tray = res.get('trajectory', [])
            clics = res.get('click_count', getattr(self, '_clics_tarea_actual', 0))
            heatmap_data = None
            doc_w = 0
            doc_h = 0
            hm_res = res.get('heatmap_res')
            if isinstance(hm_res, dict):
                heatmap_data = hm_res.get('heatmap_data')
                ancho_visor = 0
                if hasattr(self.view, "web_view") and hasattr(self.view.web_view, "width"):
                    try:
                        w_val = self.view.web_view.width()
                        if isinstance(w_val, (int, float)) and int(w_val) > 0:
                            ancho_visor = int(w_val)
                    except Exception:
                        pass
                if not ancho_visor:
                    ancho_visor = int(tarea.get("resolucion_w", 0) or 0)
                doc_w = ancho_visor if ancho_visor > 0 else int(hm_res.get('docW', 0) or 0)
                doc_h = int(hm_res.get('docH', 0) or 0)
            elif isinstance(hm_res, str):
                heatmap_data = hm_res

            crop_viewport = (
                int(res.get('scroll_x', 0) or 0),
                int(res.get('scroll_y', 0) or 0),
                int(res.get('view_w', getattr(self.view.web_view, 'width', lambda: 1280)()) or 1280),
                int(res.get('view_h', getattr(self.view.web_view, 'height', lambda: 720)()) or 720)
            )

            def _cerrar(pm, crop_reg=None):
                try:
                    self._finalizar_tarea_con_captura(
                        tarea, duracion_ms, hit, pm, tray, clics, heatmap_data, crop=crop_reg)
                except Exception as exc:
                    print("[FittsWebUsuario] Error en _finalizar_tarea_con_captura:", exc)
                    fitts_toast.mostrar_toast(
                        self.view,
                        f"ERROR TÉCNICO AL CERRAR LA TAREA: {exc}",
                        exito=False)

            if heatmap_data and doc_w > 0 and doc_h > 0:
                # Imagen de página COMPLETA en vista oculta, alineada 1:1 con
                # el canvas del heatmap (mismas coordenadas de documento).
                url_web = self.view.web_view.url().toString() if hasattr(self.view, "web_view") else ""
                url_a_capturar = url_web if (url_web and url_web != "about:blank") else (tarea.get("url_objetivo") or tarea.get("url", ""))
                self._capturar_pagina_completa(
                    url_a_capturar, doc_w, doc_h, _cerrar, crop_fallback=crop_viewport)
            else:
                # Respaldo: captura del viewport visible SIN tocar la página,
                # recortando el heatmap a la región visible para que no se apachurre.
                try:
                    _cerrar(self._grabar_vista_visible(), crop_reg=crop_viewport)
                except Exception as exc:
                    print("[FittsWebUsuario] Error en captura de respaldo:", exc)
                    _cerrar(None)

        self.view.web_view.page().runJavaScript(js_prepare, on_prepared)

    def _grabar_vista_visible(self):
        try:
            pm = self.view.web_view.grab()
        except Exception as exc:
            print("[FittsWebUsuario] Error en grab() de captura de respaldo:", exc)
            fitts_toast.mostrar_toast(
                self.view,
                "AVISO TÉCNICO: FALLÓ LA CAPTURA DE PANTALLA; SE CONTINÚA SIN IMAGEN",
                exito=False)
            return None
        if pm is not None and not pm.isNull():
            return pm
        return None

    def _capturar_pagina_completa(self, url, doc_w, doc_h, on_listo, crop_fallback=None):
        """Captura la web COMPLETA (docW x docH) en una vista de navegador
        EFÍMERA y fuera de pantalla, con el MISMO perfil que la vista visible
        (cookies/sesión compartidas). La vista visible del usuario queda
        intacta: no se redimensiona, no se re-posiciona, no parpadea.
        Al terminar invoca on_listo(QPixmap) con la imagen, o on_listo(None)
        si algo falló (el flujo avanza con captura incompleta/respaldo)."""
        if not url or not on_listo:
            on_listo(None)
            return
        try:
            # Clamping a límites seguros para evitar que páginas con scroll infinito
            # excedan el límite de textura de Chromium (16384px) y provoquen un crash FATAL.
            doc_w = max(1, min(8192, int(doc_w)))
            doc_h = max(1, min(12000, int(doc_h)))
        except (TypeError, ValueError):
            on_listo(None)
            return

        from PyQt6.QtCore import Qt
        from PyQt6.QtWidgets import QApplication
        from PyQt6.QtWebEngineWidgets import QWebEngineView
        from PyQt6.QtWebEngineCore import QWebEnginePage

        estado = {"hecho": False}
        timer_to = None

        def _finalizar(pm, is_fallback=False):
            if estado["hecho"]:
                return
            estado["hecho"] = True
            if timer_to is not None:
                try:
                    timer_to.stop()
                except Exception:
                    pass
            crop_to_pass = crop_fallback if is_fallback else None
            try:
                on_listo(pm, crop_reg=crop_to_pass)
            except TypeError:
                on_listo(pm)

        try:
            snap = QWebEngineView()
        except Exception as ex:
            print("[FittsWebUsuario] No se pudo crear la vista de captura de página completa:", ex)
            _finalizar(self._grabar_vista_visible(), is_fallback=True)
            return

        snap.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        try:
            perfil = self.view.web_view.page().profile()
            snap.setPage(QWebEnginePage(perfil, snap))
            snap.page().setZoomFactor(self.view.web_view.page().zoomFactor())
        except Exception as ex:
            print("[FittsWebUsuario] Error preparando vista de captura:", ex)
            snap.deleteLater()
            _finalizar(self._grabar_vista_visible(), is_fallback=True)
            return
        snap.move(-30000, -30000)
        snap.setFixedSize(doc_w, doc_h)
        snap.show()

        def _hacer_grab():
            pm = None
            try:
                pm = snap.grab()
            except Exception as ex:
                print("[FittsWebUsuario] Error grab moderno en vista oculta:", ex)
                pm = None
            if pm is None or pm.isNull() or pm.height() < 50:
                print("[FittsWebUsuario] Vista oculta de captura dio imagen vacía; respaldo = viewport visible")
                pm = self._grabar_vista_visible()
                _finalizar(pm, is_fallback=True)
            else:
                _finalizar(pm, is_fallback=False)
            try:
                snap.deleteLater()
            except Exception:
                pass

        def _on_cargada(ok):
            if estado["hecho"]:
                return
            # Aunque ok sea False por algún tracker bloqueado en Semana,
            # el contenido visual principal suele estar listo:
            try:
                snap.page().runJavaScript("window.scrollTo(0, 0);")
            except Exception:
                pass
            try:
                QTimer.singleShot(400, _hacer_grab)
            except Exception:
                _hacer_grab()

        snap.loadFinished.connect(_on_cargada)
        snap.load(QUrl(url))

        timer_to = QTimer(snap)
        timer_to.setSingleShot(True)
        timer_to.setInterval(12000)
        timer_to.timeout.connect(lambda: _finalizar(self._grabar_vista_visible(), is_fallback=True))
        timer_to.start()

    def _finalizar_tarea_con_captura(self, tarea, duracion_ms, hit, full_pixmap, tray, clics, heatmap_data=None, crop=None):
        # Fin de la medición: se libera el bloqueo estricto para poder navegar
        # a la siguiente tarea o volver al inicio.
        self._set_modo_medicion(False)

        mt_teorico = float(tarea.get("mt_teorico", 0.0))
        delta = duracion_ms - mt_teorico

        import os
        import tempfile
        from model.fitts_heatmap import generar_mapa_calor, componer_heatmap_png

        ruta_hm = None
        if full_pixmap and not full_pixmap.isNull():
            if heatmap_data:
                # crop = región visible (sx, sy, sw, sh) en CSS px del documento:
                # el heatmap de página completa se recorta a esa zona antes de
                # componer, porque la captura ya NO redimensiona la página.
                ruta_hm = componer_heatmap_png(full_pixmap, heatmap_data, crop=crop)
            if not ruta_hm and tray and len(tray) >= 2:
                if crop:
                    cx = int(crop[0])
                    cy = int(crop[1])
                    tray_ajustada = []
                    for pt in tray:
                        if isinstance(pt, dict):
                            npt = dict(pt)
                            npt["x"] = float(pt.get("page_x", pt.get("x", 0))) - cx
                            npt["y"] = float(pt.get("page_y", pt.get("y", 0))) - cy
                            npt["page_x"] = npt["x"]
                            npt["page_y"] = npt["y"]
                            tray_ajustada.append(npt)
                        else:
                            tray_ajustada.append(pt)
                    tray = tray_ajustada
                ruta_hm = generar_mapa_calor(full_pixmap, tray)
            if not ruta_hm:
                fd, path = tempfile.mkstemp(suffix='.png', prefix='heatmap_web_')
                os.close(fd)
                full_pixmap.save(path, "PNG")
                ruta_hm = path
        else:
            ruta_hm = None
            fitts_toast.mostrar_toast(self.view, "No se pudo capturar la captura de pantalla completa. Se generará reporte sin imagen.", exito=False)

        url_web = self.view.web_view.url().toString() if hasattr(self.view, "web_view") else ""
        url_actual = url_web if (url_web and url_web != "about:blank") else (tarea.get("url_objetivo") or tarea.get("url", ""))
        resultado = {
            "nombre": tarea.get("nombre", f"Tarea {self.idx_actual + 1}"),
            "tipo": "web",
            "url": url_actual,
            "url_objetivo": tarea.get("url_objetivo") or tarea.get("url", ""),
            "url_principal": getattr(self, "url_principal", None) or tarea.get("url_principal", ""),
            "selector_css": tarea.get("selector_css", ""),
            "exito": hit,
            "A": tarea.get("A", 0.0),
            "W": tarea.get("W", 0.0),
            "ID": tarea.get("ID", 0.0),
            "mt_teorico": mt_teorico,
            "mt_real": round(duracion_ms, 2),
            "delta": round(delta, 2),
            "clics": clics,
            "timeout": not hit,
            "heatmap": ruta_hm
        }

        if hit or self._detener_manual:
            self._resultado_pendiente = resultado

            # Ya se mostró el diálogo "Validando Información" al impactar
            # (o al pulsar "Detener prueba") y un tester aprobará la tarea
            # (continuar/repetir llega por comando).
            if self._espera_supervision_activa:
                if MONGO_OK and self.sesion_en_vivo_id:
                    evento = {
                        "tarea": tarea,
                        "num_tarea": self.idx_actual + 1,
                        "total_tareas": len(self.tareas),
                        "mt_real": duracion_ms,
                        "mt_teorico": mt_teorico,
                        "delta": delta,
                        "clics": clics,
                        "detenido_por_usuario": bool(self._detener_manual)
                    }
                    try:
                        fitts_db.notificar_objetivo_en_vivo(self.sesion_en_vivo_id, evento)
                    except Exception as e:
                        print("[FittsWebUsuario] Error notificando objetivo a MongoDB:", e)
                self._detener_manual = False
                return

            # Sin tester supervisando (toast de error ya mostrado al impactar):
            # registrar y continuar solo para no detener la prueba del usuario.
            if MONGO_OK and self.sesion_en_vivo_id:
                self.resultados.append(resultado)
                self._resultado_pendiente = None
                self._detener_manual = False
                self.idx_actual += 1
                if self.idx_actual < len(self.tareas):
                    self._cargar_tarea_actual()
                else:
                    self._finalizar_sesion()
                return

            # Modo sin MongoDB / totalmente offline: respaldo local en el que el
            # propio usuario decide continuar o repetir la tarea.
            from view.fitts_web_usuario_view import DialogoAvisoTesterObjetivo
            dlg = DialogoAvisoTesterObjetivo(
                parent=self.view,
                tarea=tarea,
                num_tarea=self.idx_actual + 1,
                total_tareas=len(self.tareas),
                mt_real=duracion_ms,
                mt_teorico=mt_teorico,
                delta=delta,
                clics=clics,
                detenido_por_usuario=bool(self._detener_manual)
            )
            dlg.exec()

            if getattr(dlg, "accion", "") == "continuar":
                self.resultados.append(resultado)
                self._resultado_pendiente = None
                self._detener_manual = False
                self.idx_actual += 1
                if self.idx_actual < len(self.tareas):
                    self._cargar_tarea_actual()
                    fitts_toast.mostrar_toast(
                        self.view,
                        "TAREA APROBADA: SE HA CARGADO LA SIGUIENTE TAREA. PRESIONA 'INICIAR TAREA' PARA COMENZAR",
                        exito=True
                    )
                else:
                    self._finalizar_sesion()
            else:
                self._resultado_pendiente = None
                self._detener_manual = False
                self._repetir_tarea()
        else:
            self._detener_manual = False
            self.resultados.append(resultado)
            self.idx_actual += 1
            if self.idx_actual < len(self.tareas):
                self._cargar_tarea_actual()
            else:
                self._finalizar_sesion()

    def _cerrar_dialogo_espera(self):
        if self._dialogo_espera is not None:
            try:
                self._dialogo_espera.accept()
            except Exception:
                pass
            self._dialogo_espera = None

    def _enviar_heartbeat(self):
        """Latido de sesión en vivo para que la supervisión del tester no se
        auto-detenga por inactividad mientras el usuario trabaja en una tarea."""
        if not self.sesion_en_vivo_id or not MONGO_OK:
            self._timer_heartbeat.stop()
            return
        try:
            fitts_db.actualizar_heartbeat_sesion_en_vivo(self.sesion_en_vivo_id)
        except Exception as e:
            print("[FittsWebUsuario] Error enviando heartbeat:", e)

    def _verificar_comando_tester(self):
        if not self.sesion_en_vivo_id or not MONGO_OK:
            return

        try:
            comando = fitts_db.consultar_y_consumir_comando_tester(self.sesion_en_vivo_id)
        except Exception as e:
            print("[FittsWebUsuario] Error consultando comando:", e)
            return

        if not comando:
            return

        self._timer_poll_comando.stop()
        self._cerrar_dialogo_espera()
        self._espera_supervision_activa = False

        if comando == "continuar":
            if self._resultado_pendiente:
                self.resultados.append(self._resultado_pendiente)
                self._resultado_pendiente = None
            self.idx_actual += 1
            if self.idx_actual < len(self.tareas):
                self._cargar_tarea_actual()
                fitts_toast.mostrar_toast(
                    self.view,
                    "TAREA APROBADA: SE HA CARGADO LA SIGUIENTE TAREA. PRESIONA 'INICIAR TAREA' PARA COMENZAR",
                    exito=True
                )
            else:
                self._finalizar_sesion()
        elif comando == "repetir":
            self._resultado_pendiente = None
            self._repetir_tarea()

    def _finalizar_sesion(self):
        self._cerrar_dialogo_espera()
        self._set_modo_medicion(False)
        self._espera_supervision_activa = False
        self._detener_manual = False
        self._timer_heartbeat.stop()
        if self.sesion_en_vivo_id:
            self._timer_poll_comando.stop()
            if MONGO_OK:
                try:
                    fitts_db.finalizar_sesion_en_vivo(self.sesion_en_vivo_id)
                except Exception as e:
                    print("[FittsWebUsuario] Error finalizando sesión en vivo:", e)
            self.sesion_en_vivo_id = None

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
        dlg.setWindowTitle("Resumen de Evaluación Web")
        dlg.setFixedSize(500, 360)
        dlg.setStyleSheet("""
            QDialog {
                background-color: #F9FAFB;
            }
            QLabel {
                font-family: 'Inter', 'Segoe UI', sans-serif;
            }
        """)
        
        lay = QVBoxLayout(dlg)
        lay.setContentsMargins(30, 30, 30, 30)
        lay.setSpacing(15)

        lbl_tit = QLabel("¡Evaluación Web Finalizada!")
        lbl_tit.setStyleSheet("font-size: 22px; font-weight: bold; color: #111827; margin-bottom: 10px;")
        lay.addWidget(lbl_tit)

        # Cálculo de promedios
        total = len(self.resultados)
        mt_real_prom = sum(r.get("mt_real", 0) for r in self.resultados) / max(1, total)
        mt_teorico_prom = sum(r.get("mt_teorico", 0) for r in self.resultados) / max(1, total)

        card = QFrame()
        card.setObjectName("MainCard")
        card.setStyleSheet("""
            #MainCard {
                background-color: #FFFFFF;
                border-radius: 12px;
                border: 1px solid #E5E7EB;
            }
        """)
        card_lay = QVBoxLayout(card)
        card_lay.setContentsMargins(20, 20, 20, 20)
        card_lay.setSpacing(10)

        lbl_user = QLabel(f"<span style='color: #6B7280; font-size: 13px;'>Usuario:</span> <br><b style='font-size: 15px; color: #1F2937;'>{self.datos_usuario.get('nombre', 'Anónimo')}</b>")
        lbl_conj = QLabel(f"<span style='color: #6B7280; font-size: 13px;'>Conjunto Web:</span> <br><b style='font-size: 15px; color: #1F2937;'>{self.conjunto_nombre}</b>")
        
        fila_info = QHBoxLayout()
        fila_info.addWidget(lbl_user)
        fila_info.addWidget(lbl_conj)
        card_lay.addLayout(fila_info)

        from PyQt6.QtCore import Qt
        line = QFrame()
        line.setFrameShape(QFrame.Shape.HLine)
        line.setStyleSheet("border: 1px solid #F3F4F6; margin: 5px 0;")
        card_lay.addWidget(line)

        lbl_mt_real = QLabel(f"<span style='color: #6B7280; font-size: 13px;'>MT Real Promedio:</span> <br><b style='font-size: 15px; color: #2563EB;'>{mt_real_prom:.1f} ms</b>")
        lbl_mt_teo = QLabel(f"<span style='color: #6B7280; font-size: 13px;'>MT Teórico Promedio:</span> <br><b style='font-size: 15px; color: #059669;'>{mt_teorico_prom:.1f} ms</b>")

        fila_mt = QHBoxLayout()
        fila_mt.addWidget(lbl_mt_real)
        fila_mt.addWidget(lbl_mt_teo)
        card_lay.addLayout(fila_mt)

        lay.addWidget(card)
        lay.addStretch()

        # Botones de exportación de reporte
        fila_btn = QHBoxLayout()
        fila_btn.setSpacing(10)
        
        btn_pdf = QPushButton("Generar PDF")
        btn_pdf.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_pdf.setStyleSheet("""
            QPushButton {
                background-color: #2563EB; color: #FFFFFF; font-weight: bold; font-size: 14px;
                border-radius: 8px; padding: 10px 0; border: none;
            }
            QPushButton:hover { background-color: #1D4ED8; }
        """)
        btn_pdf.clicked.connect(lambda: self._generar_pdf(dlg))
        fila_btn.addWidget(btn_pdf)

        btn_csv = QPushButton("Exportar CSV")
        btn_csv.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_csv.setStyleSheet("""
            QPushButton {
                background-color: #FFFFFF; color: #374151; font-weight: bold; font-size: 14px;
                border: 1px solid #D1D5DB; border-radius: 8px; padding: 10px 0;
            }
            QPushButton:hover { background-color: #F3F4F6; }
        """)
        btn_csv.clicked.connect(lambda: self._exportar_csv(dlg))
        fila_btn.addWidget(btn_csv)

        btn_cerrar = QPushButton("Volver al inicio")
        btn_cerrar.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_cerrar.setStyleSheet("""
            QPushButton {
                background-color: #EF4444; color: #FFFFFF; font-weight: bold; font-size: 14px;
                border: none; border-radius: 8px; padding: 10px 0;
            }
            QPushButton:hover { background-color: #DC2626; }
        """)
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
            from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
            from reportlab.lib.units import inch
            from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle, Image as RLImage, PageBreak

            estilos = getSampleStyleSheet()
            
            title_style = ParagraphStyle(
                'CustomTitle', parent=estilos['Title'],
                fontSize=22, textColor=rl_colors.HexColor("#111827"),
                spaceAfter=5, fontName="Helvetica-Bold"
            )
            subtitle_style = ParagraphStyle(
                'SubTitle', parent=estilos['Title'], 
                fontSize=14, textColor=rl_colors.HexColor("#4B5563"), 
                spaceAfter=25, fontName="Helvetica"
            )
            h2_style = ParagraphStyle(
                'CustomH2', parent=estilos['Heading2'],
                fontSize=14, textColor=rl_colors.HexColor("#111827"),
                spaceAfter=12, spaceBefore=20, fontName="Helvetica-Bold",
                borderPadding=6, backColor=rl_colors.HexColor("#F7F7F8")
            )

            elementos = []
            
            # Encabezado
            elementos.append(Paragraph("<b>Reporte de Evaluación - Ley de Fitts</b>", title_style))
            elementos.append(Paragraph("Módulo de Evaluación Web", subtitle_style))
            
            # Información General (en una tabla)
            info_data = [
                ["Información del Participante", ""],
                ["Nombre Completo:", f"{self.datos_usuario.get('nombre', '')} {self.datos_usuario.get('apellido', '')}"],
                ["Edad / Escolaridad:", f"{self.datos_usuario.get('edad', 'N/A')} años / {self.datos_usuario.get('escolaridad', 'N/A')}"],
                ["Correo Electrónico:", f"{self.datos_usuario.get('correo', 'N/A')}"],
                ["Información de la Prueba", ""],
                ["Conjunto de Tareas:", f"{self.conjunto_nombre}"],
                ["Navegador Utilizado:", f"{self.datos_usuario.get('navegador', 'N/A')}"],
                ["Fecha de Evaluación:", f"{self.datos_usuario.get('fecha_evaluacion', datetime.now().strftime('%Y-%m-%d'))}"],
            ]
            
            info_table = Table(info_data, colWidths=[2.5*inch, 4.4*inch])
            info_table.setStyle(TableStyle([
                # Secciones headers
                ('SPAN', (0, 0), (1, 0)),
                ('SPAN', (0, 4), (1, 4)),
                ('BACKGROUND', (0, 0), (1, 0), rl_colors.HexColor("#E5E7EB")),
                ('BACKGROUND', (0, 4), (1, 4), rl_colors.HexColor("#E5E7EB")),
                ('TEXTCOLOR', (0, 0), (1, 0), rl_colors.HexColor("#111827")),
                ('TEXTCOLOR', (0, 4), (1, 4), rl_colors.HexColor("#111827")),
                ('FONTNAME', (0, 0), (1, 0), 'Helvetica-Bold'),
                ('FONTNAME', (0, 4), (1, 4), 'Helvetica-Bold'),
                ('ALIGN', (0, 0), (1, 0), 'CENTER'),
                ('ALIGN', (0, 4), (1, 4), 'CENTER'),
                ('BOTTOMPADDING', (0, 0), (1, 0), 6),
                ('BOTTOMPADDING', (0, 4), (1, 4), 6),
                # Datos
                ('FONTNAME', (0, 1), (0, 3), 'Helvetica-Bold'),
                ('FONTNAME', (0, 5), (0, 7), 'Helvetica-Bold'),
                ('TEXTCOLOR', (0, 1), (1, -1), rl_colors.HexColor("#4B5563")),
                ('ALIGN', (0, 1), (0, -1), 'RIGHT'),
                ('ALIGN', (1, 1), (1, -1), 'LEFT'),
                ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
                ('LINEBELOW', (0, 1), (1, 3), 0.5, rl_colors.HexColor("#F7F7F8")),
                ('LINEBELOW', (0, 5), (1, 7), 0.5, rl_colors.HexColor("#F7F7F8")),
                ('BOTTOMPADDING', (0, 1), (-1, -1), 5),
                ('TOPPADDING', (0, 1), (-1, -1), 5),
            ]))
            elementos.append(info_table)
            elementos.append(Spacer(1, 20))

            # Resumen de Resultados
            elementos.append(Paragraph("Resultados por Tarea", h2_style))
            
            datos = [["Tarea", "A (px)", "W (px)", "ID (bits)", "MT Teo.", "MT Real", "Clics"]]
            for r in self.resultados:
                datos.append([
                    r.get("nombre", "")[:15] + ("..." if len(r.get("nombre", "")) > 15 else ""),
                    f"{r.get('A', 0):.1f}",
                    f"{r.get('W', 0):.1f}",
                    f"{r.get('ID', 0):.2f}",
                    f"{r.get('mt_teorico', 0):.0f}ms",
                    f"{r.get('mt_real', 0):.0f}ms",
                    str(r.get("clics", 0))
                ])

            tabla_res = Table(datos, repeatRows=1, colWidths=[1.8*inch, 0.7*inch, 0.7*inch, 0.7*inch, 0.8*inch, 0.8*inch, 0.8*inch])
            tabla_res.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), rl_colors.HexColor("#0A66C2")),
                ("TEXTCOLOR", (0, 0), (-1, 0), rl_colors.white),
                ("FONTNAME", (0, 0), (-1, 0), 'Helvetica-Bold'),
                ("ALIGN", (0, 0), (-1, 0), 'CENTER'),
                ("BOTTOMPADDING", (0, 0), (-1, 0), 8),
                ("TOPPADDING", (0, 0), (-1, 0), 8),
                
                ("GRID", (0, 0), (-1, -1), 0.5, rl_colors.HexColor("#E5E7EB")),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("ALIGN", (1, 0), (-1, -1), "CENTER"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [rl_colors.HexColor("#F7F7F8"), rl_colors.white])
            ]))

            elementos.append(tabla_res)
            elementos.append(PageBreak())

            # Mapas de calor
            _tmp_pdf_slices = []
            for idx, r in enumerate(self.resultados):
                hm = r.get("heatmap")
                if hm and os.path.exists(hm):
                    if idx > 0:
                        elementos.append(PageBreak())
                    
                    elementos.append(Paragraph("Mapa de Calor y Análisis Visual", h2_style))

                    task_title = ParagraphStyle('TaskTitle', parent=estilos['Heading3'], textColor=rl_colors.HexColor("#111827"), spaceBefore=10, spaceAfter=4)
                    elementos.append(Paragraph(f"<b>Tarea {idx+1}:</b> {r.get('nombre', '')}", task_title))
                    
                    meta_style = ParagraphStyle('Meta', parent=estilos['Normal'], fontSize=9, textColor=rl_colors.HexColor("#6B7280"), spaceAfter=6)
                    elementos.append(Paragraph(f"<b>URL:</b> {r.get('url', 'N/A')} &nbsp;&nbsp;|&nbsp;&nbsp; <b>Selector:</b> {r.get('selector_css', 'N/A')}", meta_style))

                    stats = f"<b>MT Real:</b> {r.get('mt_real', 0):.0f} ms &nbsp;&nbsp;|&nbsp;&nbsp; <b>MT Teórico:</b> {r.get('mt_teorico', 0):.0f} ms &nbsp;&nbsp;|&nbsp;&nbsp; <b>Clics:</b> {r.get('clics', 0)}"
                    elementos.append(Paragraph(stats, ParagraphStyle('Stats', parent=estilos['Normal'], fontSize=10, textColor=rl_colors.HexColor("#4B5563"), spaceAfter=8)))

                    img_width = 6.5 * inch
                    import os as _os
                    import math as _math
                    import tempfile as _tempfile
                    from PIL import Image as PILImage
                    try:
                        with PILImage.open(hm) as _pil_img:
                            iw, ih = _pil_img.size
                        aspect = ih / max(1, iw)
                        img_height = img_width * aspect
                        max_parte = 6.9 * inch  # alto visual máximo por página

                        def _tabla_imagen(ruta_img, ancho, alto):
                            tabla = Table([[RLImage(ruta_img, width=ancho, height=alto)]],
                                          colWidths=[ancho + 4])
                            tabla.setStyle(TableStyle([
                                ('BOX', (0,0), (-1,-1), 1, rl_colors.HexColor("#cbd5e1")),
                                ('ALIGN', (0,0), (-1,-1), 'CENTER'),
                                ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
                                ('BOTTOMPADDING', (0,0), (-1,-1), 2),
                                ('TOPPADDING', (0,0), (-1,-1), 2),
                                ('LEFTPADDING', (0,0), (-1,-1), 2),
                                ('RIGHTPADDING', (0,0), (-1,-1), 2),
                            ]))
                            return tabla

                        if img_height > max_parte:
                            # Web completa: se muestra a ancho fijo y se reparte
                            # de forma CONTIGUA en tantas páginas como requiera,
                            # como si fuese la captura de un scroll. Así se ve
                            # el 100% de la página y el heatmap de recorrido.
                            # OJO: ReportLab lee los PNG de forma DIFERIDA (en
                            # doc.build) -> los temporales NO se borran aquí,
                            # solo se acumulan para limpiar después de build().
                            n = max(1, int(_math.ceil(img_height / max_parte)))
                            parte_px = max(1, int(_math.ceil(ih / n)))
                            with PILImage.open(hm) as _pil_img:
                                for k in range(n):
                                    top = k * parte_px
                                    bottom = min(ih, top + parte_px)
                                    _crop = _pil_img.crop((0, top, iw, bottom)).copy()
                                    _fd, _tmp = _tempfile.mkstemp(suffix='.png', prefix='heatmap_pdf_')
                                    _os.close(_fd)
                                    _crop.save(_tmp, "PNG")
                                    _tmp_pdf_slices.append(_tmp)
                                    _h_in = img_width * ((bottom - top) / max(1, iw))
                                    if k > 0:
                                        elementos.append(PageBreak())
                                    elementos.append(_tabla_imagen(_tmp, img_width, _h_in))
                        else:
                            elementos.append(_tabla_imagen(hm, img_width, max(img_height, 0.5 * inch)))

                        elementos.append(Spacer(1, 15))
                    finally:
                        pass

            def add_page_number(canvas_obj, doc):
                canvas_obj.saveState()
                canvas_obj.setFont('Helvetica', 9)
                canvas_obj.setFillColor(rl_colors.HexColor("#94a3b8"))
                page_num = f"Página {doc.page}"
                canvas_obj.drawRightString(7.7*inch, 0.4*inch, page_num)
                canvas_obj.drawString(0.8*inch, 0.4*inch, "Generado por Fitts Web Evaluator")
                canvas_obj.setStrokeColor(rl_colors.HexColor("#e2e8f0"))
                canvas_obj.line(0.8*inch, 0.6*inch, 7.7*inch, 0.6*inch)
                canvas_obj.restoreState()

            doc = SimpleDocTemplate(
                ruta, pagesize=LETTER,
                topMargin=0.8 * inch, bottomMargin=0.9 * inch,
                leftMargin=0.8 * inch, rightMargin=0.8 * inch
            )
            doc.build(elementos, onFirstPage=add_page_number, onLaterPages=add_page_number)

            for _s in _tmp_pdf_slices:
                try:
                    if _os.path.exists(_s):
                        _os.remove(_s)
                except Exception:
                    pass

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
            with open(ruta, mode='w', newline='', encoding='utf-8') as archivo_csv:
                writer = csv.writer(archivo_csv)
                writer.writerow(["Tarea", "Exito", "A_px", "W_px", "ID_bits", "MT_teorico_ms", "MT_real_ms", "Delta_ms", "Clics"])
                for r in self.resultados:
                    writer.writerow([
                        r.get("nombre", ""),
                        "Si" if r.get("exito") else "No",
                        r.get("A", 0),
                        r.get("W", 0),
                        r.get("ID", 0),
                        r.get("mt_teorico", 0),
                        r.get("mt_real", 0),
                        r.get("delta", 0),
                        r.get("clics", 0)
                    ])
            fitts_toast.mostrar_toast(parent_dlg, f"CSV EXPORTADO:\n{os.path.basename(ruta)}")
        except Exception as exc:
            fitts_toast.mostrar_toast(parent_dlg, f"ERROR EXPORTANDO CSV: {exc}", exito=False)

    def _volver_al_inicio(self):
        self._cerrar_dialogo_espera()
        self._espera_supervision_activa = False
        self._detener_manual = False
        self._timer_conteo.stop()
        self._timer_poll_comando.stop()
        self._timer_heartbeat.stop()
        if self.sesion_en_vivo_id and MONGO_OK:
            try:
                fitts_db.finalizar_sesion_en_vivo(self.sesion_en_vivo_id)
            except Exception:
                pass
            self.sesion_en_vivo_id = None
        self._tarea_activa = False
        self.volver_a_inicio.emit()
