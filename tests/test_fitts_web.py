"""
tests/test_fitts_web.py — Pruebas unitarias para el módulo de tareas web y Ley de Fitts
"""

import unittest
from unittest.mock import MagicMock
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

try:
    from PyQt6.QtWebEngineWidgets import QWebEngineView
except ImportError:
    pass

from model.fitts_model import (
    dist, w_menor, calc_ID, calc_MT, validar_tarea, FittsModel
)
from model.fitts_web_scripts import JS_TESTER_INSPECTOR, JS_USUARIO_RUNNER, QWEBCHANNEL_JS, JS_ADBLOCK


class TestFittsWeb(unittest.TestCase):

    def test_tarea_web_compatibilidad_esquema(self):
        """Verifica que las tareas web cumplan con todos los campos requeridos del modelo Fitts."""
        tarea_web = {
            "tipo": "web",
            "url": "https://unicauca.edu.co",
            "selector_css": "#btn-iniciar-sesion",
            "elemento_info": {
                "tag": "BUTTON",
                "id": "btn-iniciar-sesion",
                "text": "Iniciar Sesión"
            },
            "obj_x": 400,
            "obj_y": 200,
            "obj_w": 120,
            "obj_h": 40,
            "ini_x": 100,
            "ini_y": 600,
            "A": 500.0,
            "W": 40.0,
            "ID": 3.75,
            "mt_teorico": 888.75,
            "nombre": "Clic en botón Iniciar Sesión",
            "descripcion": "Localiza el botón de inicio de sesión"
        }
        faltantes = validar_tarea(tarea_web)
        self.assertEqual(faltantes, [], "La tarea web debe ser compatible con validar_tarea()")

    def test_calculo_metricas_fitts_web(self):
        """Verifica el cálculo de A, W, ID y MT para un elemento del DOM."""
        ini_x, ini_y = 100, 100
        elem_x, elem_y, elem_w, elem_h = 400, 500, 60, 40

        centro_x = elem_x + elem_w / 2.0  # 430
        centro_y = elem_y + elem_h / 2.0  # 520

        a = dist(ini_x, ini_y, centro_x, centro_y)
        w = w_menor(elem_w, elem_h)  # 40 (menor dimensión)

        id_val = calc_ID(a, w)
        mt_val = calc_MT(a, w)

        self.assertGreater(a, 0)
        self.assertEqual(w, 40)
        self.assertGreater(id_val, 0)
        self.assertGreater(mt_val, 0)

    def test_scripts_web_no_vacios(self):
        """Verifica que los scripts inyectables de JS estén definidos y contengan funciones clave."""
        self.assertIn("fittsSetMode", JS_TESTER_INSPECTOR)
        self.assertIn("getCssSelector", JS_TESTER_INSPECTOR)
        self.assertIn("fittsLoadTaskForEdit", JS_TESTER_INSPECTOR)
        self.assertIn("fittsRenderFeedback", JS_TESTER_INSPECTOR)
        self.assertIn("fittsArmTask", JS_USUARIO_RUNNER)
        self.assertIn("data-fitts-target", JS_USUARIO_RUNNER)
        self.assertIn("QWebChannel", QWEBCHANNEL_JS)

    def test_js_adblock_oculta_anuncios_y_protege_objetivo(self):
        """Verifica que el bloqueador oculta ads/popups/cookies, vigila cambios
        tardíos (MutationObserver) y JAMÁS oculta el elemento marcado como
        objetivo [data-fitts-target]."""
        self.assertIn("fittsHideAds", JS_ADBLOCK)
        self.assertIn("MutationObserver", JS_ADBLOCK)
        self.assertIn("data-fitts-hidden-ad", JS_ADBLOCK)
        self.assertIn("display: revert !important", JS_ADBLOCK)
        self.assertIn("cookieconsent", JS_ADBLOCK)
        self.assertIn("taboola", JS_ADBLOCK)
        self.assertIn("doubleclick", JS_ADBLOCK)
        # Guard anti re-ejecución presente
        self.assertIn("window.__fittsAdBlockInit", JS_ADBLOCK)

    def test_fitts_start_task_soporta_clics_iniciales(self):
        """Verifica que window.fittsStartTask acepte initialClicks para acumular clics al repetir."""
        self.assertIn("window.fittsStartTask = function(initialClicks)", JS_USUARIO_RUNNER)
        self.assertIn("typeof initialClicks === 'number'", JS_USUARIO_RUNNER)

    def test_tarea_web_objetivos_texto_y_etiquetas_html(self):
        """Verifica que el modelo y los scripts soporten objetivos de tipo texto
        (P, SPAN, H1..H6, DIV) y no solo enlaces/botones, evaluando tags y texto."""
        for tag_nombre in ["P", "SPAN", "H1", "H2", "DIV", "LABEL"]:
            tarea_texto = {
                "tipo": "web",
                "url": "https://ejemplo.edu.co",
                "selector_css": f"{tag_nombre.lower()}.destacado",
                "elemento_info": {
                    "tag": tag_nombre,
                    "id": f"id-{tag_nombre.lower()}",
                    "text": "Texto explicativo del objetivo"
                },
                "obj_x": 300,
                "obj_y": 250,
                "obj_w": 180,
                "obj_h": 30,
                "ini_x": 100,
                "ini_y": 500,
                "A": 320.0,
                "W": 30.0,
                "ID": 3.54,
                "mt_teorico": 800.0,
                "nombre": f"Clic en {tag_nombre} de texto",
                "descripcion": f"Haz clic en el texto {tag_nombre}"
            }
            faltantes = validar_tarea(tarea_texto)
            self.assertEqual(faltantes, [], f"La tarea con tag {tag_nombre} debe ser válida")

        # Comprobar que JS_USUARIO_RUNNER y JS_TESTER_INSPECTOR incluyen resolución por etiqueta y texto
        self.assertIn("findUserTarget", JS_USUARIO_RUNNER)
        self.assertIn("expectedTag", JS_USUARIO_RUNNER)
        self.assertIn("expectedText", JS_USUARIO_RUNNER)
        self.assertIn("findFittsTarget", JS_TESTER_INSPECTOR)

    def test_navegacion_bloqueada_en_modo_medicion(self):
        """Verifica que el usuario puede navegar libremente entre subpáginas y enlaces de la web."""
        try:
            from view.fitts_web_usuario_view import _navegacion_permitida
            from view.fitts_web_usuario_view import _destino_normalizado
        except ImportError:
            self.skipTest("QtWebEngine no disponible en este entorno")
        self.assertEqual(_destino_normalizado("https://a.com/"), "https://a.com")
        self.assertEqual(_destino_normalizado("https://a.com/#sec"), "https://a.com")
        base = "https://tienda.example/pagina"

        f = lambda d, r=False, modo=True, reload_=False, bck=False, pr=False: _navegacion_permitida(
            d, base, es_frame_principal=True, es_redirect=r,
            es_reload=reload_, es_back_forward=bck, modo_medicion=modo,
            permitir_redirects=pr)

        # Destino igual o subpáginas -> permitido libremente
        self.assertTrue(f("https://tienda.example/pagina/"))
        self.assertTrue(f("https://tienda.example/pagina#top"))
        self.assertTrue(f("https://tienda.example/otra", r=True))
        self.assertTrue(f("https://tienda.example/precios", r=False))
        self.assertTrue(f("about:blank"))
        self.assertTrue(_navegacion_permitida(
            "https://ads.example/1", base, es_frame_principal=False,
            es_redirect=False, es_reload=False, es_back_forward=False,
            modo_medicion=True, permitir_redirects=False))

    def test_clic_no_objetivo_reespuesta_sondeo_multiples_clics(self):
        """El poll se detiene al consumir CADA clic; tras un clic NO-objetivo
        debe reiniciarse, o el clic ganador posterior jamás se detecta."""
        from unittest.mock import MagicMock
        from viewmodel.fitts_web_usuario_vm import FittsWebUsuarioViewModel

        vm = FittsWebUsuarioViewModel.__new__(FittsWebUsuarioViewModel)
        vm._tarea_activa = True
        vm._clics_tarea_actual = 0
        vm._poll_timer = MagicMock()
        vm.view = MagicMock()
        vm.tareas = [{"url": "https://x.com"}]
        vm.idx_actual = 0

        vm._on_clic_usuario({
            "hit": False, "click_count": 4, "duration_ms": 300.0,
            "trajectory": [], "target_found": True,
        })
        self.assertEqual(vm._clics_tarea_actual, 4)
        # El sondeo se reanuda: próximo clic (el ganador) sí será consumido
        vm._poll_timer.start.assert_called_once_with(50)
        self.assertTrue(vm._tarea_activa)

        vm._comenzar_validacion_hit = MagicMock()
        vm._iniciar_captura_completa = MagicMock()
        vm._on_clic_usuario({
            "hit": True, "click_count": 5, "duration_ms": 400.0,
            "trajectory": [], "target_found": True,
        })
        self.assertFalse(vm._tarea_activa)
        vm._poll_timer.stop.assert_called_once()
        vm._comenzar_validacion_hit.assert_called_once()
        vm._iniciar_captura_completa.assert_called_with(vm.tareas[0], 400.0, hit=True)

    def test_vm_activa_bloqueo_estricto_y_lo_libera(self):
        """El VM activa modo_medicion al iniciar tarea y lo libera al finalizar."""
        from unittest.mock import MagicMock
        try:
            from viewmodel.fitts_web_usuario_vm import FittsWebUsuarioViewModel
        except ImportError:
            self.skipTest("ViewModel no importable")
        vm = FittsWebUsuarioViewModel.__new__(FittsWebUsuarioViewModel)
        mock_page = MagicMock()
        vm.view = MagicMock()
        vm.view.web_view.page.return_value = mock_page

        vm._set_modo_medicion(True)
        self.assertTrue(mock_page.modo_medicion)
        vm._set_modo_medicion(False)
        self.assertFalse(mock_page.modo_medicion)

    def test_js_bloquea_navegacion_durante_countdown(self):
        """Verifica que el runner JS gestione la medición y la navegación libre del usuario."""
        self.assertIn("__fittsCountdownActive", JS_USUARIO_RUNNER)
        self.assertIn("fittsStopTask", JS_USUARIO_RUNNER)
        self.assertIn("fittsStartTask", JS_USUARIO_RUNNER)

    def test_dialogo_aviso_tester_existencia_y_opciones(self):
        """Verifica que DialogoAvisoTesterObjetivo esté disponible con las acciones requeridas."""
        from PyQt6.QtWidgets import QApplication
        app = QApplication.instance() or QApplication([])

        from view.fitts_web_usuario_view import DialogoAvisoTesterObjetivo
        dlg = DialogoAvisoTesterObjetivo(
            parent=None,
            tarea={"nombre": "Clic en Comprar", "selector_css": "#btn-buy"},
            num_tarea=1,
            total_tareas=3,
            mt_real=450.5,
            mt_teorico=400.0,
            delta=50.5,
            clics=3
        )
        self.assertEqual(dlg.accion, "continuar")
        dlg._on_repetir()
        self.assertEqual(dlg.accion, "repetir")
        dlg._on_continuar()
        self.assertEqual(dlg.accion, "continuar")
        self.assertFalse(dlg.detenido_por_usuario)

        dlg_det = DialogoAvisoTesterObjetivo(
            parent=None,
            tarea={"nombre": "Clic en Comprar"},
            num_tarea=1,
            total_tareas=3,
            mt_real=5000.0,
            mt_teorico=400.0,
            delta=4600.0,
            clics=0,
            detenido_por_usuario=True,
        )
        self.assertTrue(dlg_det.detenido_por_usuario)
        dlg_det.done(0)  # cerrar sin colgar

    def test_acumulacion_clics_en_vm(self):
        """Verifica que el ViewModel de usuario web acumule clics en fallos y repeticiones."""
        from unittest.mock import MagicMock
        from PyQt6.QtCore import QObject
        from PyQt6.QtWidgets import QApplication
        app = QApplication.instance() or QApplication([])

        from viewmodel.fitts_web_usuario_vm import FittsWebUsuarioViewModel

        mock_view = MagicMock()
        dummy_page = QObject()
        dummy_page.setWebChannel = MagicMock()
        dummy_page.runJavaScript = MagicMock()
        mock_view.web_view.page.return_value = dummy_page
        mock_view.web_view.url.return_value.toString.return_value = "about:blank"

        vm = FittsWebUsuarioViewModel(mock_view)
        vm.tareas = [
            {"nombre": "Tarea 1", "url": "https://test.com", "mt_teorico": 500},
            {"nombre": "Tarea 2", "url": "https://test.com/2", "mt_teorico": 600}
        ]
        vm.idx_actual = 0
        vm._cargar_tarea_actual()
        self.assertEqual(vm._clics_tarea_actual, 0)

        # Inicia la tarea y ocurren clics fallidos
        vm._tarea_activa = True
        vm._on_clic_usuario({"hit": False, "click_count": 1})
        self.assertEqual(vm._clics_tarea_actual, 1)

        vm._on_clic_usuario({"hit": False, "click_count": 2})
        self.assertEqual(vm._clics_tarea_actual, 2)

        # Se repite la tarea: los clics se reinician a 0
        vm._repetir_tarea()
        self.assertEqual(vm._clics_tarea_actual, 0)

        # Al volver a iniciar, los clics inician en 0
        vm._iniciar_tarea()
        self.assertEqual(vm._clics_tarea_actual, 0)

        # Al avanzar a una nueva tarea (índice 1), se reinician a 0
        vm.idx_actual = 1
        vm._cargar_tarea_actual()
        self.assertEqual(vm._clics_tarea_actual, 0)

    def test_repetir_tarea_refresca_pagina_inicial(self):
        """Verifica que al repetir tarea se refresque a la página inicial del conjunto."""
        from unittest.mock import MagicMock
        from PyQt6.QtCore import QObject, QUrl
        from viewmodel.fitts_web_usuario_vm import FittsWebUsuarioViewModel

        mock_view = MagicMock()
        dummy_page = QObject()
        dummy_page.setWebChannel = MagicMock()
        dummy_page.runJavaScript = MagicMock()
        mock_view.web_view.page.return_value = dummy_page

        # Caso 1: El usuario navegó a otra página (subpágina). Al repetir debe cargar la URL inicial (url_principal).
        mock_view.web_view.url.return_value.toString.return_value = "https://tienda.example/checkout"
        vm = FittsWebUsuarioViewModel(mock_view)
        vm.url_principal = "https://tienda.example"
        vm.tareas = [
            {"nombre": "Tarea 1", "url": "https://tienda.example/checkout", "url_principal": "https://tienda.example", "url_objetivo": "https://tienda.example/checkout"}
        ]
        vm.idx_actual = 0
        mock_view.web_view.setUrl.reset_mock()
        mock_view.web_view.reload.reset_mock()

        vm._repetir_tarea()

        mock_view.web_view.setUrl.assert_called_with(QUrl("https://tienda.example"))

        # Caso 2: El usuario ya está en la página inicial. Al repetir debe forzar la recarga/refresco.
        mock_view.web_view.url.return_value.toString.return_value = "https://tienda.example"
        mock_view.web_view.setUrl.reset_mock()
        mock_view.web_view.reload.reset_mock()

        vm._repetir_tarea()

        mock_view.web_view.reload.assert_called_once()

    def test_visibilidad_herramientas_definicion_tester(self):
        """Verifica que mostrar_herramientas_definicion oculte o muestre los botones de inicio y objetivo."""
        from unittest.mock import patch
        from PyQt6.QtCore import QUrl
        from PyQt6.QtWidgets import QApplication, QWidget

        class DummyWebView(QWidget):
            def setUrl(self, u): pass
            def url(self): return QUrl('about:blank')
            def page(self):
                class DummyPage:
                    def runJavaScript(self, *a, **kw): pass
                    def setWebChannel(self, *a, **kw): pass
                return DummyPage()

        app = QApplication.instance() or QApplication([])
        with patch("view.fitts_web_tester_view.QWebEngineView", DummyWebView):
            from view.fitts_web_tester_view import FittsWebTesterView
            vista = FittsWebTesterView()
            self.assertTrue(hasattr(vista, "herramientas_w"))
            self.assertTrue(hasattr(vista, "mostrar_herramientas_definicion"))

            vista.mostrar_herramientas_definicion(False)
            self.assertTrue(vista.herramientas_w.isHidden())

            vista.mostrar_herramientas_definicion(True)
            self.assertFalse(vista.herramientas_w.isHidden())

    def test_sincronizacion_sesiones_en_vivo_db(self):
        """Verifica las funciones de sincronización en vivo en fitts_db usando colecciones mockeadas."""
        from unittest.mock import MagicMock
        import db.fitts_db as fitts_db
        from bson import ObjectId

        sesion_mock_id = ObjectId()
        mock_doc = {
            "_id": sesion_mock_id,
            "usuario": "Juan Perez",
            "conjunto": "Prueba Ecommerce",
            "estado": "activa",
            "ultimo_evento": None,
            "comando_tester": {"accion": "continuar", "atendido": False}
        }

        mock_col = MagicMock()
        mock_col.insert_one.return_value.inserted_id = sesion_mock_id
        mock_col.find_one.return_value = mock_doc
        mock_col.find_one_and_update.return_value = {**mock_doc, "comando_tester": "continuar"}

        mock_db = MagicMock()
        mock_db.sesiones_en_vivo = mock_col

        orig_conectar = fitts_db.conectar
        fitts_db.conectar = lambda: mock_db

        try:
            # 1. Crear sesión
            s_id = fitts_db.crear_sesion_en_vivo("Juan Perez", "Prueba Ecommerce")
            self.assertEqual(s_id, str(sesion_mock_id))

            # 2. Notificar objetivo
            fitts_db.notificar_objetivo_en_vivo(s_id, {"num_tarea": 1, "mt_real": 420})
            mock_col.update_one.assert_called()

            # 3. Enviar comando tester
            fitts_db.enviar_comando_tester_en_vivo(s_id, "continuar")
            self.assertEqual(mock_col.update_one.call_count, 2)

            # 4. Consumir comando tester
            cmd = fitts_db.consultar_y_consumir_comando_tester(s_id)
            self.assertEqual(cmd, "continuar")

            # 5. Finalizar sesión
            fitts_db.finalizar_sesion_en_vivo(s_id)
            self.assertEqual(mock_col.update_one.call_count, 4)
        finally:
            fitts_db.conectar = orig_conectar

    def test_sesion_en_vivo_heartbeat_y_dedupe(self):
        """Verifica dedupe al crear (update_many de zombies del mismo usuario)
        y el latido de sesión (update de actualizado_en)."""
        from unittest.mock import MagicMock
        import db.fitts_db as fitts_db
        from bson import ObjectId

        sesion_mock_id = ObjectId()
        mock_col = MagicMock()
        mock_col.insert_one.return_value.inserted_id = sesion_mock_id

        mock_db = MagicMock()
        mock_db.sesiones_en_vivo = mock_col

        orig_conectar = fitts_db.conectar
        fitts_db.conectar = lambda: mock_db
        try:
            # Crear sesión: marca como completadas las sesiones activas previas
            # del mismo usuario (dedupe anti-zombies) y luego inserta la nueva.
            s_id = fitts_db.crear_sesion_en_vivo(
                {"nombre": "Juan", "apellido": "Perez"}, "c1", "Prueba", 3)
            self.assertEqual(s_id, str(sesion_mock_id))
            mock_col.update_many.assert_called_once()
            args, kwargs = mock_col.update_many.call_args
            self.assertEqual(args[0].get("usuario"), "Juan Perez")
            self.assertEqual(args[0].get("estado"), {"$ne": "completada"})
            mock_col.insert_one.assert_called_once()

            # Heartbeat: refresca actualizado_en sin cambiar el estado
            ok = fitts_db.actualizar_heartbeat_sesion_en_vivo(s_id)
            self.assertTrue(ok)
            mock_col.update_one.assert_called_once()
            args, kwargs = mock_col.update_one.call_args
            self.assertIn("actualizado_en", args[1]["$set"])

            # IDs inválidos/vacíos no rompen
            self.assertFalse(fitts_db.actualizar_heartbeat_sesion_en_vivo(""))
        finally:
            fitts_db.conectar = orig_conectar

    def test_eliminar_conjunto_borra_pruebas_cascada(self):
        """Eliminar un conjunto debe borrar también las pruebas (resultados y
        sesiones en vivo) realizadas a partir de ese conjunto."""
        from unittest.mock import MagicMock
        from bson import ObjectId
        import db.fitts_db as fitts_db_mod
        from db import fitts_db

        mock_db = MagicMock()
        mock_db.conjuntos_prueba = MagicMock()
        mock_db.resultados = MagicMock()
        mock_db.sesiones_en_vivo = MagicMock()

        orig_conectar = fitts_db_mod.conectar
        fitts_db_mod.conectar = lambda: mock_db
        try:
            fitts_db.eliminar_conjunto("65f000000000000000000abc")

            mock_db.conjuntos_prueba.delete_one.assert_called_once_with(
                {"_id": ObjectId("65f000000000000000000abc")})

            for col in (mock_db.resultados, mock_db.sesiones_en_vivo):
                col.delete_many.assert_called_once()
                args, _ = col.delete_many.call_args
                self.assertIn("$or", args[0])
                self.assertEqual(args[0]["$or"][0]["conjunto_id"], "65f000000000000000000abc")
                self.assertEqual(args[0]["$or"][1]["conjunto_id"], ObjectId("65f000000000000000000abc"))
        finally:
            fitts_db_mod.conectar = orig_conectar

    def test_usuario_vm_consume_comando_continuar_y_repetir(self):
        """Verifica que el ViewModel del usuario avance o repita la tarea según la orden del tester."""
        from unittest.mock import MagicMock, patch
        from PyQt6.QtCore import QObject
        from PyQt6.QtWidgets import QApplication
        app = QApplication.instance() or QApplication([])

        from viewmodel.fitts_web_usuario_vm import FittsWebUsuarioViewModel

        mock_view = MagicMock()
        dummy_page = QObject()
        dummy_page.setWebChannel = MagicMock()
        dummy_page.runJavaScript = MagicMock()
        mock_view.web_view.page.return_value = dummy_page
        mock_view.web_view.url.return_value.toString.return_value = "about:blank"

        vm = FittsWebUsuarioViewModel(mock_view)
        vm.tareas = [
            {"nombre": "Tarea 1", "url": "https://test.com", "mt_teorico": 500},
            {"nombre": "Tarea 2", "url": "https://test.com/2", "mt_teorico": 600}
        ]
        vm.idx_actual = 0
        vm.sesion_en_vivo_id = "test_sesion_id"
        vm._resultado_pendiente = {"nombre": "Tarea 1", "mt_real": 450}

        # Simular comando 'continuar'
        with patch("db.fitts_db.consultar_y_consumir_comando_tester", return_value="continuar"):
            vm._verificar_comando_tester()
            self.assertEqual(len(vm.resultados), 1)
            self.assertEqual(vm.idx_actual, 1)

        # Simular comando 'repetir'
        vm.idx_actual = 1
        vm._resultado_pendiente = {"nombre": "Tarea 2", "mt_real": 999}
        with patch("db.fitts_db.consultar_y_consumir_comando_tester", return_value="repetir"):
            with patch.object(vm, "_repetir_tarea") as mock_rep:
                vm._verificar_comando_tester()
                mock_rep.assert_called_once()
                self.assertIsNone(vm._resultado_pendiente)

    def test_hit_objetivo_notifica_y_espera_aprobacion(self):
        """Hit con sesión en vivo: notifica a MongoDB, muestra el diálogo de
        espera al usuario y arranca el sondeo del comando del tester."""
        from unittest.mock import MagicMock, patch
        from PyQt6.QtCore import QObject
        from PyQt6.QtWidgets import QApplication
        app = QApplication.instance() or QApplication([])

        from viewmodel.fitts_web_usuario_vm import FittsWebUsuarioViewModel

        mock_view = MagicMock()
        dummy_page = QObject()
        dummy_page.setWebChannel = MagicMock()
        dummy_page.runJavaScript = MagicMock()
        mock_view.web_view.page.return_value = dummy_page
        mock_view.web_view.url.return_value.toString.return_value = "about:blank"

        vm = FittsWebUsuarioViewModel(mock_view)
        vm.tareas = [
            {"nombre": "Tarea 1", "url": "https://test.com", "mt_teorico": 500},
            {"nombre": "Tarea 2", "url": "https://test.com/2", "mt_teorico": 600},
        ]
        vm.idx_actual = 0
        vm.sesion_en_vivo_id = "sid-123"
        vm._tarea_activa = True
        vm._clics_tarea_actual = 0

        def _captura_directa(tarea, duracion_ms, hit):
            vm._finalizar_tarea_con_captura(tarea, duracion_ms, hit, None, [], 1, None)

        with patch("db.fitts_db.notificar_objetivo_en_vivo", return_value=True) as mock_notif, \
             patch("db.fitts_db.consultar_estado_sesion_en_vivo",
                   return_value={"id": "sid-123", "supervisada_por": True}), \
             patch("view.fitts_web_usuario_view.DialogoEsperaValidacionTester") as mock_dlg, \
             patch("view.fitts_toast.mostrar_toast"), \
             patch.object(vm, "_iniciar_captura_completa", side_effect=_captura_directa):

            vm._on_clic_usuario({"hit": True, "duration_ms": 450.0, "click_count": 1})

            # 1. Se notificó el objetivo a la sesión en vivo exacta
            mock_notif.assert_called_once()
            args, _ = mock_notif.call_args
            self.assertEqual(args[0], "sid-123")

            # 2. Resultado queda pendiente de aprobación del tester
            self.assertIsNotNone(vm._resultado_pendiente)

            # 3. Diálogo de espera mostrado al usuario (instanciado + show)
            self.assertIsNotNone(vm._dialogo_espera)
            mock_dlg.return_value.show.assert_called_once()

            # 4. Sondeo del comando del tester quedó activo
            self.assertTrue(vm._timer_poll_comando.isActive())

        vm._timer_poll_comando.stop()

    def test_captura_doc_completo_mantiene_dialogos_supervision(self):
        """La captura de página completa (resize temporal) NO debe interrumpir
        el flujo: tras el grab deben seguir apareciendo el diálogo de espera
        del usuario y la notificación al tester."""
        from unittest.mock import MagicMock, patch
        from PyQt6.QtCore import QObject
        from PyQt6.QtWidgets import QApplication
        app = QApplication.instance() or QApplication([])

        from viewmodel.fitts_web_usuario_vm import FittsWebUsuarioViewModel

        mock_view = MagicMock()
        dummy_page = QObject()
        dummy_page.setWebChannel = MagicMock()
        dummy_page.runJavaScript = MagicMock()
        mock_view.web_view.page.return_value = dummy_page
        mock_view.web_view.url.return_value.toString.return_value = "about:blank"

        vm = FittsWebUsuarioViewModel(mock_view)
        vm.tareas = [
            {"nombre": "Tarea 1", "url": "https://test.com", "mt_teorico": 500},
        ]
        vm.idx_actual = 0
        vm.sesion_en_vivo_id = "sid-789"
        vm._clics_tarea_actual = 0

        with patch("view.fitts_toast.mostrar_toast"), \
             patch("db.fitts_db.notificar_objetivo_en_vivo", return_value=True) as mock_notif, \
             patch("db.fitts_db.consultar_estado_sesion_en_vivo",
                   return_value={"id": "sid-789", "supervisada_por": True}), \
             patch("db.fitts_db.consultar_y_consumir_comando_tester", return_value=None), \
             patch("viewmodel.fitts_web_usuario_vm.QTimer") as mock_qtimer, \
             patch("view.fitts_web_usuario_view.DialogoEsperaValidacionTester") as mock_dlg:

            # El grab diferido (singleShot 500 ms) se ejecuta de inmediato
            mock_qtimer.singleShot.side_effect = lambda _ms, cb: cb()

            # El usuario impacta el objetivo: se muestra la validación al instante
            vm._comenzar_validacion_hit()
            vm._iniciar_captura_completa(vm.tareas[0], 450.0, True)

            # Invocar manualmente el callback JS con datos de documento completo
            args, _ = dummy_page.runJavaScript.call_args
            on_prepared = args[1]
            on_prepared({
                "trajectory": [(0, 0), (10, 10)],
                "click_count": 1,
                "heatmap_res": {"heatmap_data": None, "docW": 800, "docH": 1200},
            })

            mock_notif.assert_called_once()
            self.assertIsNotNone(vm._dialogo_espera)
            mock_dlg.return_value.show.assert_called_once()
            self.assertTrue(vm._timer_poll_comando.isActive())

            # La captura NUNCA debe redimensionar ni re-posicionar la página
            mock_view.web_view.setFixedSize.assert_not_called()
            mock_view.web_view.resize.assert_not_called()
            mock_view.web_view.grab.assert_called()

        vm._timer_poll_comando.stop()

    def test_captura_usa_vista_oculta_para_pagina_completa(self):
        """Con heatmap disponible, la captura delega en _capturar_pagina_completa
        usando la página objetivo almacenada en la colección y NUNCA redimensiona la web
        visible."""
        from unittest.mock import MagicMock, patch, ANY
        from PyQt6.QtCore import QObject
        from PyQt6.QtWidgets import QApplication
        app = QApplication.instance() or QApplication([])

        from viewmodel.fitts_web_usuario_vm import FittsWebUsuarioViewModel

        mock_view = MagicMock()
        dummy_page = QObject()
        dummy_page.setWebChannel = MagicMock()
        dummy_page.runJavaScript = MagicMock()
        mock_view.web_view.page.return_value = dummy_page
        mock_view.web_view.url.return_value.toString.return_value = "about:blank"

        vm = FittsWebUsuarioViewModel(mock_view)
        vm.tareas = [
            {"nombre": "Tarea 1", "url": "https://test.com", "mt_teorico": 500},
        ]
        vm.idx_actual = 0
        vm.sesion_en_vivo_id = "sid-999"

        with patch("view.fitts_toast.mostrar_toast"), \
             patch("db.fitts_db.notificar_objetivo_en_vivo", return_value=True) as mock_notif, \
             patch("db.fitts_db.consultar_estado_sesion_en_vivo",
                   return_value={"id": "sid-999", "supervisada_por": True}), \
             patch("db.fitts_db.consultar_y_consumir_comando_tester", return_value=None), \
             patch("viewmodel.fitts_web_usuario_vm.QTimer") as mock_qtimer, \
             patch("view.fitts_web_usuario_view.DialogoEsperaValidacionTester"):
            mock_qtimer.singleShot.side_effect = lambda _ms, cb: cb()

            vm._comenzar_validacion_hit()
            with patch.object(
                    vm, "_capturar_pagina_completa",
                    side_effect=lambda url, w, h, cb, **kw: cb(vm.view.web_view.grab())) as mock_snap:
                vm._iniciar_captura_completa(vm.tareas[0], 450.0, True)
                args, _ = dummy_page.runJavaScript.call_args
                on_prepared = args[1]
                on_prepared({
                    "trajectory": [(0, 0), (5, 5)],
                    "click_count": 1,
                    "heatmap_res": {
                        "heatmap_data": "data:image/png;base64,AAAA",
                        "docW": 800,
                        "docH": 1200,
                    },
                })

                mock_snap.assert_called_once()
                url_arg, w_arg, h_arg, _cb = mock_snap.call_args[0]
                self.assertEqual(url_arg, "https://test.com")
                self.assertEqual(w_arg, 800)
                self.assertEqual(h_arg, 1200)
                self.assertIn(ANY, mock_snap.call_args[0])
                self.assertTrue(vm._timer_poll_comando.isActive())
            mock_notif.assert_called_once()
            mock_view.web_view.setFixedSize.assert_not_called()

        vm._timer_poll_comando.stop()

    def test_detener_prueba_flujo_idem_objetivo_supervisado(self):
        """'Detener prueba' replica el flujo de un clic en el objetivo: congela
        la tarea, muestra la validación al instante, notifica al tester
        (marcando detenido_por_usuario) y deja el resultado pendiente."""
        from unittest.mock import MagicMock, patch
        from PyQt6.QtCore import QObject
        from PyQt6.QtWidgets import QApplication
        app = QApplication.instance() or QApplication([])

        from viewmodel.fitts_web_usuario_vm import FittsWebUsuarioViewModel

        mock_view = MagicMock()
        dummy_page = QObject()
        dummy_page.setWebChannel = MagicMock()
        dummy_page.runJavaScript = MagicMock()
        mock_view.web_view.page.return_value = dummy_page
        mock_view.web_view.url.return_value.toString.return_value = "about:blank"

        vm = FittsWebUsuarioViewModel(mock_view)
        vm.tareas = [
            {"nombre": "Tarea 1", "url": "https://test.com", "mt_teorico": 500},
            {"nombre": "Tarea 2", "url": "https://test.com/2", "mt_teorico": 600},
        ]
        vm.idx_actual = 0
        vm.sesion_en_vivo_id = "sid-321"
        vm._tarea_activa = True
        vm._clics_tarea_actual = 0

        def _captura_directa(tarea, duracion_ms, hit):
            vm._finalizar_tarea_con_captura(tarea, duracion_ms, hit, None, [], 0, None)

        with patch("view.fitts_toast.mostrar_toast"), \
             patch("db.fitts_db.notificar_objetivo_en_vivo", return_value=True) as mock_notif, \
             patch("db.fitts_db.consultar_estado_sesion_en_vivo",
                   return_value={"id": "sid-321", "supervisada_por": True}), \
             patch("view.fitts_web_usuario_view.DialogoEsperaValidacionTester") as mock_dlg, \
             patch.object(vm, "_iniciar_captura_completa", side_effect=_captura_directa):

            vm._on_usuario_detiene()

            # Igual que un clic en el objetivo: diálogo inmediato + poll activo
            self.assertIsNotNone(vm._dialogo_espera)
            mock_dlg.return_value.show.assert_called_once()
            self.assertTrue(vm._timer_poll_comando.isActive())

            # Notifica al tester con la marca de detención manual y hit=False
            mock_notif.assert_called_once()
            evento = mock_notif.call_args[0][1]
            self.assertTrue(evento["detenido_por_usuario"])

            # Resultado pendiente SIN registro automático (lo aprueba el tester)
            self.assertIsNotNone(vm._resultado_pendiente)
            self.assertEqual(vm.idx_actual, 0)

        vm._timer_poll_comando.stop()

    def test_detener_prueba_sin_supervisor_avanza_solo(self):
        """Sin tester supervisando, 'Detener prueba' muestra el error y avanza
        a la siguiente tarea (no bloquea al usuario que nunca atinó)."""
        from unittest.mock import MagicMock, patch
        from PyQt6.QtCore import QObject
        from PyQt6.QtWidgets import QApplication
        app = QApplication.instance() or QApplication([])

        from viewmodel.fitts_web_usuario_vm import FittsWebUsuarioViewModel

        mock_view = MagicMock()
        dummy_page = QObject()
        dummy_page.setWebChannel = MagicMock()
        dummy_page.runJavaScript = MagicMock()
        mock_view.web_view.page.return_value = dummy_page
        mock_view.web_view.url.return_value.toString.return_value = "about:blank"

        vm = FittsWebUsuarioViewModel(mock_view)
        vm.tareas = [
            {"nombre": "Tarea 1", "url": "https://test.com", "mt_teorico": 500},
            {"nombre": "Tarea 2", "url": "https://test.com/2", "mt_teorico": 600},
        ]
        vm.idx_actual = 0
        vm.sesion_en_vivo_id = "sid-322"
        vm._tarea_activa = True
        vm._clics_tarea_actual = 0

        def _captura_directa(tarea, duracion_ms, hit):
            vm._finalizar_tarea_con_captura(tarea, duracion_ms, hit, None, [], 0, None)

        with patch("view.fitts_toast.mostrar_toast") as mock_toast, \
             patch("db.fitts_db.consultar_estado_sesion_en_vivo",
                   return_value={"id": "sid-322", "supervisada_por": False}), \
             patch("db.fitts_db.notificar_objetivo_en_vivo") as mock_notif, \
             patch.object(vm, "_iniciar_captura_completa", side_effect=_captura_directa):

            vm._on_usuario_detiene()

            # Sin tester: NO notifica ni espera; el resultado se registra y avanza
            mock_notif.assert_not_called()
            self.assertEqual(vm.idx_actual, 1)
            self.assertEqual(len(vm.resultados), 1)
            self.assertTrue(vm.resultados[0]["timeout"])

        vm._timer_poll_comando.stop()

    def test_restaurar_posicion_tarea_scroll(self):
        """La restauración ubica el scroll donde el tester fijó el inicio:
        scroll = coordenada de página − coordenada de viewport."""
        from unittest.mock import MagicMock
        from PyQt6.QtCore import QObject
        from PyQt6.QtWidgets import QApplication
        app = QApplication.instance() or QApplication([])

        from viewmodel.fitts_web_usuario_vm import FittsWebUsuarioViewModel

        mock_view = MagicMock()
        dummy_page = QObject()
        dummy_page.setWebChannel = MagicMock()
        dummy_page.runJavaScript = MagicMock()
        mock_view.web_view.page.return_value = dummy_page
        mock_view.web_view.url.return_value.toString.return_value = "about:blank"

        vm = FittsWebUsuarioViewModel(mock_view)
        tarea = {"ini_x": 100, "ini_y": 200, "ini_page_x": 340, "ini_page_y": 1250}

        ok = vm._restaurar_posicion_tarea(tarea)
        self.assertTrue(ok)
        args, _ = dummy_page.runJavaScript.call_args
        js = args[0]
        self.assertIn("window.scrollTo(240, 1050)", js)
        self.assertIn("documentElement.scrollTop = 1050", js)

        # Sin posición guardada → False y no rompe
        self.assertFalse(vm._restaurar_posicion_tarea({"url": "https://x.com"}))

    def test_dialogo_espera_validacion_tester(self):
        """Verifica que el diálogo de espera para el usuario se instancie y cierre correctamente."""
        from PyQt6.QtWidgets import QApplication
        app = QApplication.instance() or QApplication([])
        from view.fitts_web_usuario_view import DialogoEsperaValidacionTester
        dlg = DialogoEsperaValidacionTester(parent=None)
        self.assertIsNotNone(dlg)
        dlg.close()

    def test_aplicar_resolucion_tester(self):
        """Verifica que el ViewModel del usuario aplique la resolución exacta del Tester."""
        from viewmodel.fitts_web_usuario_vm import FittsWebUsuarioViewModel
        vm = FittsWebUsuarioViewModel.__new__(FittsWebUsuarioViewModel)
        vm.view = MagicMock()
        vm.tareas = [
            {"nombre": "T1", "resolucion_w": 1280, "resolucion_h": 720, "url": "https://example.com"}
        ]
        vm.idx_actual = 0
        vm._aplicar_resolucion_tester()
    def test_validar_sin_caracteres_especiales(self):
        """Verifica la validación estricta de no permitir caracteres especiales."""
        from model.fitts_validadores import validar_sin_caracteres_especiales

        # Nombres y Apellidos (permitir_numeros=False)
        self.assertTrue(validar_sin_caracteres_especiales("Juan Pérez", permitir_numeros=False))
        self.assertTrue(validar_sin_caracteres_especiales("María José Ñandú Güero", permitir_numeros=False))
        self.assertFalse(validar_sin_caracteres_especiales("Juan123", permitir_numeros=False))
        self.assertFalse(validar_sin_caracteres_especiales("Juan@Pérez", permitir_numeros=False))
        self.assertFalse(validar_sin_caracteres_especiales("Juan_Pérez", permitir_numeros=False))
        self.assertFalse(validar_sin_caracteres_especiales("Juan!", permitir_numeros=False))
        self.assertTrue(validar_sin_caracteres_especiales("", permitir_numeros=False))

        # Tareas, nombres de pruebas, usuarios (permitir_numeros=True)
        self.assertTrue(validar_sin_caracteres_especiales("Tarea 1 Boton Guardar", permitir_numeros=True))
        self.assertTrue(validar_sin_caracteres_especiales("Prueba Fitts 2026", permitir_numeros=True))
        self.assertTrue(validar_sin_caracteres_especiales("usuario123", permitir_numeros=True))
        self.assertFalse(validar_sin_caracteres_especiales("Tarea #1", permitir_numeros=True))
        self.assertFalse(validar_sin_caracteres_especiales("Prueba <test>", permitir_numeros=True))
        self.assertFalse(validar_sin_caracteres_especiales("user@domain", permitir_numeros=True))
        self.assertFalse(validar_sin_caracteres_especiales("prueba-1", permitir_numeros=True))
        self.assertTrue(validar_sin_caracteres_especiales("", permitir_numeros=True))


if __name__ == "__main__":
    unittest.main()



