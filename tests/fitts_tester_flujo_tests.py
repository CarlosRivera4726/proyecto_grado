"""
tests/fitts_tester_flujo_tests.py — Casos de éxito y error del flujo del Módulo TESTER
======================================================================================
Cubre el flujo completo: cargar imagen → definir objetivo → posición inicial →
guardar tarea → tarjetas → editar/eliminar → exportar/importar JSON → MongoDB
(mockeado) → limpiar. Los diálogos modales se simulan y los avisos (QMessageBox
y toasts) se capturan sin mostrarse (off-screen).

Ejecutar desde la raíz:
    python tests/fitts_tester_flujo_tests.py
"""
import sys, os, json, base64, tempfile, unittest
from unittest.mock import patch
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PyQt6.QtWidgets import QApplication, QDialog, QFrame, QFileDialog
from PyQt6.QtCore import Qt, QPoint, QPointF, QRect, QBuffer, QByteArray, QIODevice
from PyQt6.QtGui import QPixmap

import view.fitts_tester_view as fitts_tester_view
import view.fitts_login_view as fitts_login_view
from view.fitts_tester_view import TesterWindow, ESTILO
from model import calc_ID


def _pixmap_util(w=400, h=300):
    px = QPixmap(w, h)
    px.fill(Qt.GlobalColor.white)
    return px


def _png_b64(px):
    ba  = QByteArray()
    buf = QBuffer(ba)
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    px.save(buf, "PNG")
    buf.close()
    return base64.b64encode(ba.data()).decode()


def _json_conjunto(tareas, nombre="Mi Conjunto", con_b64=True):
    if con_b64:
        px = _pixmap_util()
        b64 = _png_b64(px)
    else:
        b64 = ""
    lista = []
    for i, t in enumerate(tareas):
        tc = dict(t)
        if con_b64:
            tc["imagen_b64"] = b64
        lista.append(tc)
    return {
        "version": "3.0",
        "creado": "2026-08-19T10:00:00",
        "constantes": {"a": 0.0, "b": 1.0},
        "modelo_W": "smaller_of",
        "nombre_conjunto": nombre,
        "tareas": lista,
    }


class TesterFlujoTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setStyleSheet(ESTILO)

    def setUp(self):
        self.w = TesterWindow()
        self.w.show()
        self.w.canvas.setFixedSize(400, 300)
        self.app.processEvents()
        # Los toasts se capturan (nunca se muestran) en todos los tests.
        self.toast_msgs = []
        self._toast_patch = patch.object(
            fitts_tester_view.fitts_toast, "mostrar_toast",
            side_effect=lambda *a, **k:
                self.toast_msgs.append((a[1], k.get("exito", True))))
        self._toast_patch.start()
        self.addCleanup(self._toast_patch.stop)

    def tearDown(self):
        self.w.close()
        self.app.processEvents()

    # ── helpers ──────────────────────────────────────────────

    def _toasts(self):
        """Lista de (mensaje, exito) capturados durante el test."""
        return self.toast_msgs

    def _configurar_flujo(self, nombre="Tarea A", x1=10, y1=10, x2=110, y2=70):
        """Simula el flujo 1-2-3 sobre el canvas y guarda la tarea."""
        px = _pixmap_util()
        self.w._cargar_pixmap(px)
        rect = QRect(10, 10, 100, 60)
        self.w.canvas.rect_objetivo = rect
        self.w.canvas.punto_inicio  = QPoint(10, 10)
        self.w.canvas._emitir_si_lista()
        self.assertIn("A", self.w.config_actual)
        self.assertTrue(self.w.btn_guardar.isEnabled())
        self.w.inp_nombre.setText(nombre)
        self.w._guardar_tarea()
        return px

    def _tarjetas(self):
        lay = self.w.lista_tareas_lay
        return [lay.itemAt(i).widget() for i in range(lay.count())
                if lay.itemAt(i).widget()
                and lay.itemAt(i).widget().objectName() == "tarjeta_tarea"]

    def _json_temp(self, datos):
        d = Path(tempfile.mkdtemp())
        f = d / "conjunto.json"
        f.write_text(json.dumps(datos, ensure_ascii=False), encoding="utf-8")
        return str(f)

    def _confirmar_eliminar(self, aceptar=True):
        return patch.object(
            fitts_login_view.DialogoConfirmarEliminar, "exec",
            return_value=(QDialog.DialogCode.Accepted if aceptar
                          else QDialog.DialogCode.Rejected))

    def _exportar_mongo(self, aceptar=True):
        return patch.object(
            fitts_login_view.DialogoExportarMongo, "exec",
            return_value=(QDialog.DialogCode.Accepted if aceptar
                          else QDialog.DialogCode.Rejected))

    def _registro_exitoso(self, aceptar=True):
        return patch.object(
            fitts_login_view.DialogoRegistroExitoso, "exec",
            return_value=(QDialog.DialogCode.Accepted if aceptar
                          else QDialog.DialogCode.Rejected))


# ══════════════════════════════════════════════════════════════
#  CASOS DE ÉXITO
# ══════════════════════════════════════════════════════════════

class TestExitoFlujoBase(TesterFlujoTests):

    def test_flujo_completo_guardar_tarea(self):
        """Imagen → objetivo → inicio → métricas → guardar → tarea + tarjeta."""
        percent = self.w
        toasts = self._toasts()
        self._configurar_flujo("Botón Guardar")
        self.assertEqual(len(percent.tareas), 1)
        t = percent.tareas[0]
        self.assertEqual(t["nombre"], "Botón Guardar")
        self.assertEqual(t["descripcion"], "")
        self.assertEqual((t["obj_w"], t["obj_h"]), (100, 60))
        self.assertEqual((t["ini_x"], t["ini_y"]), (10, 10))
        self.assertIn("A", t) and self.assertIn("W", t)
        self.assertEqual(t["W"], 60)               # smaller_of(100, 60)
        self.assertEqual(t["ID"], round(calc_ID(t["A"], 60), 4))
        self.assertIn(0, percent._pixmaps)
        self.assertEqual(len(self._tarjetas()), 1)
        self.assertEqual(percent.inp_nombre.text(), "")
        self.assertTrue(percent.btn_guardar.isEnabled())  # siempre clicable
        self.assertEqual(percent.btn_guardar.text(), "＋  Agregar Tarea")
        self.assertTrue(any("GUARDADA CON ÉXITO" in m for m, _ in toasts))

    def test_metricas_se_actualizan_en_panel(self):
        """Métricas se pintan al emitir configuración (antes de guardar)."""
        px = _pixmap_util()
        self.w._cargar_pixmap(px)
        self.w.canvas.rect_objetivo = QRect(10, 10, 100, 60)
        self.w.canvas.punto_inicio  = QPoint(10, 10)
        self.w.canvas._emitir_si_lista()
        self.assertNotEqual(self.w.m_A.lbl_v.text(), "—")
        self.assertNotEqual(self.w.m_Wmen.lbl_v.text(), "—")
        self.assertNotEqual(self.w.m_ID.lbl_v.text(), "—")
        self.assertNotEqual(self.w.m_MT.lbl_v.text(), "—")

    def test_nombre_vacio_no_guarda_y_avisa(self):
        """Validación: sin nombre la tarea no se guarda."""
        toasts = self._toasts()
        self._configurar_flujo("")
        self.assertEqual(self.w.tareas, [])
        self.assertTrue(any("DEFINE EL NOMBRE" in m and exito is False
                            for m, exito in toasts))

    def test_varias_tareas_una_tarjeta_cada_una(self):
        for i in range(3):
            self._configurar_flujo(f"T{i}")
        self.assertEqual(len(self.w.tareas), 3)
        self.assertEqual(len(self._tarjetas()), 3)

    def test_guardar_varias_tareas_preserva_pixmap_por_indice(self):
        px1 = self._configurar_flujo("primera")
        px2 = self._configurar_flujo("segunda")
        self.assertIs(self.w._pixmaps[0], px1)
        self.assertIs(self.w._pixmaps[1], px2)


class TestExitoEditarEliminar(TesterFlujoTests):

    def test_editar_tarea_carga_imagen_y_anotaciones(self):
        self._configurar_flujo("Original")
        self._configurar_flujo("Otra")
        self.w._editar_tarea(0)
        self.assertEqual(self.w._editando_idx, 0)
        self.assertTrue(self.w.banner_edicion.isVisible())
        self.assertIn("Original", self.w.banner_edicion.text())
        self.assertEqual(self.w.inp_nombre.text(), "Original")
        self.assertEqual(self.w.btn_guardar.text(), "💾  Guardar Cambios")
        self.assertTrue(self.w.btn_guardar.isEnabled())
        self.assertEqual(self.w.canvas.rect_objetivo, QRect(10, 10, 100, 60))
        self.assertEqual(self.w.canvas.punto_inicio, QPoint(10, 10))

    def test_editar_saca_tarea_de_lista_y_restaura(self):
        """La tarea en edición sale del listado hasta guardar/restaurar."""
        self._configurar_flujo("A")
        self._configurar_flujo("B")
        self._configurar_flujo("C")
        self.w._editar_tarea(1)
        self.assertEqual([t["nombre"] for t in self.w.tareas], ["A", "C"])
        self.assertEqual(len(self._tarjetas()), 2)
        self.assertEqual(len(self.w._pixmaps), 2)
        self.assertNotIn(1, self.w._pixmaps)
        self.w._restaurar_tarea_editando()
        self.assertEqual([t["nombre"] for t in self.w.tareas],
                         ["A", "B", "C"])
        self.assertEqual(len(self._tarjetas()), 3)
        self.assertIsNone(self.w._editando_idx)

    def test_editar_y_guardar_cambios_mantiene_indices(self):
        self._configurar_flujo("A")
        self._configurar_flujo("B")
        self.w._editar_tarea(0)
        self.w.inp_nombre.setText("A-mod")
        self.w._guardar_tarea()
        self.assertEqual([t["nombre"] for t in self.w.tareas],
                         ["A-mod", "B"])
        self.assertIsNone(self.w._editando_idx)
        self.assertEqual(self.w.btn_guardar.text(), "＋  Agregar Tarea")
        self.assertEqual(len(self._tarjetas()), 2)

    def test_cambiar_imagen_mientras_edita_restaura_primero(self):
        """Si el usuario edita y luego carga otra imagen, la tarea vuelve."""
        self._configurar_flujo("A")
        self.w._editar_tarea(0)
        self.assertIsNone(self.w._tarea_editando) if self.w._tarea_editando is None \
            else None
        self.assertEqual(len(self.w.tareas), 0)     # fuera del listado
        self.w._cargar_pixmap(_pixmap_util())
        self.assertEqual([t["nombre"] for t in self.w.tareas], ["A"])
        self.assertIsNone(self.w._editando_idx)
        self.assertEqual(self.w.btn_guardar.text(), "＋  Agregar Tarea")

    def test_eliminar_con_confirmacion(self):
        self._configurar_flujo("A")
        self._configurar_flujo("B")
        self._configurar_flujo("C")
        toasts = self._toasts()
        with self._confirmar_eliminar(True):
            self.w._eliminar_tarea(1)
        self.assertEqual([t["nombre"] for t in self.w.tareas], ["A", "C"])
        self.assertNotIn(1, self.w._pixmaps)
        self.assertEqual(len(self._tarjetas()), 2)
        self.assertTrue(any("ELIMINADA CON ÉXITO" in m for m, _ in toasts))

    def test_eliminar_reindexa_accesos_pixmaps(self):
        """Tras eliminar, _pixmaps.get(i) sigue alineado con cada tarea actual."""
        self._configurar_flujo("A")
        self._configurar_flujo("B")
        px_c = self._configurar_flujo("C")
        with self._confirmar_eliminar(True):
            self.w._eliminar_tarea(0)
        self.assertEqual([t["nombre"] for t in self.w.tareas], ["B", "C"])
        self.assertNotIn(0, self.w._pixmaps)
        self.assertEqual(self.w._pixmaps[2], px_c)   # C quedó en su índice

    def test_eliminar_tarea_en_edicion_resetea_estado(self):
        self._configurar_flujo("A")
        self._configurar_flujo("B")
        self.w._editar_tarea(0)
        with self._confirmar_eliminar(True):
            self.w._eliminar_tarea(0)
        self.assertIsNone(self.w._editando_idx)
        self.assertFalse(self.w.banner_edicion.isVisible())
        self.assertEqual(self.w.btn_guardar.text(), "＋  Agregar Tarea")


class TestExitoExportarImportar(TesterFlujoTests):

    def test_exportar_json_completo(self):
        self._configurar_flujo("Tarea Única")
        out = Path(tempfile.mkdtemp()) / "salida.json"
        with patch.object(fitts_tester_view.QFileDialog, "getSaveFileName",
                          return_value=(str(out), "JSON (*.json)")):
            ok = self.w._exportar_json()
        self.assertTrue(ok)
        self.assertTrue(out.exists())
        datos = json.loads(out.read_text(encoding="utf-8"))
        self.assertEqual(datos["version"], "3.0")
        self.assertEqual(datos["constantes"]["a"], 0.0)
        self.assertEqual(datos["modelo_W"], "smaller_of")
        self.assertEqual(datos["nombre_conjunto"], "")
        self.assertEqual(len(datos["tareas"]), 1)
        t = datos["tareas"][0]
        self.assertEqual(t["nombre"], "Tarea Única")
        self.assertNotIn("imagen_b64", t)          # no se incluye el b64 local
        self.assertIn("imagen", t)
        self.assertTrue((out.parent / t["imagen"]).exists())  # PNG exportado

    def test_exportar_sin_tareas_no_abre_dialogo(self):
        llamadas = []
        with patch.object(fitts_tester_view.QFileDialog, "getSaveFileName",
                          side_effect=lambda *a, **k: llamadas.append(1)):
            ok = self.w._exportar_json()
        self.assertEqual(llamadas, [])
        self.assertFalse(ok)

    def test_importar_json_ok(self):
        datos = _json_conjunto([{
            "nombre": "Btn", "descripcion": "",
            "obj_x": 5, "obj_y": 5, "obj_w": 80, "obj_h": 40,
            "obj_cx": 45, "obj_cy": 25, "ini_x": 5, "ini_y": 5,
            "A": 56.57, "W": 40, "W_rect": 80, "angulo_deg": 0.0,
            "ID": 1.5, "mt_teorico": 300.0,
        }])
        ruta = self._json_temp(datos)
        with patch.object(fitts_tester_view.QFileDialog, "getOpenFileName",
                          return_value=(ruta, "JSON (*.json)")):
            ok = self.w._importar_json()
        self.assertTrue(ok)
        self.assertEqual(len(self.w.tareas), 1)
        self.assertEqual(self.w.tareas[0]["nombre"], "Btn")
        self.assertEqual(self.w.nombre_prueba, "Mi Conjunto")
        self.assertEqual(self.w.usuario_actual, "Mi Conjunto")
        self.assertIn(0, self.w._pixmaps)           # imagen b64 decodificada
        self.assertFalse(self.w._pixmaps[0].isNull())
        self.assertTrue(self.w.btn_obj.isEnabled())  # 1ª imagen en canvas
        self.assertEqual(len(self._tarjetas()), 1)

    def test_importar_sin_nombre_conjunto_usa_nombre_archivo(self):
        datos = _json_conjunto([{
            "nombre": "T1", "descripcion": "",
            "obj_x": 0, "obj_y": 0, "obj_w": 50, "obj_h": 30,
            "obj_cx": 25, "obj_cy": 15, "ini_x": 0, "ini_y": 0,
            "A": 29.15, "W": 30, "W_rect": 50, "angulo_deg": 0.0,
            "ID": 1.0, "mt_teorico": 200.0,
        }])
        datos.pop("nombre_conjunto")
        ruta = self._json_temp(datos)
        with patch.object(fitts_tester_view.QFileDialog, "getOpenFileName",
                          return_value=(ruta, "JSON (*.json)")):
            ok = self.w._importar_json()
        self.assertTrue(ok)
        self.assertEqual(self.w.nombre_prueba, "conjunto")

    def test_importar_seleccion_cancelada_no_borra_nada(self):
        self._configurar_flujo("Local")
        with patch.object(fitts_tester_view.QFileDialog, "getOpenFileName",
                          return_value=("", "JSON (*.json)")):
            ok = self.w._importar_json()
        self.assertFalse(ok)
        self.assertEqual(len(self.w.tareas), 1)     # intactas


class TestExitoMongoDB(TesterFlujoTests):

    def test_guardar_mongodb_ok_con_imagen_b64(self):
        self._configurar_flujo("T1")
        self.w.mongo_activo = True
        self.w.nombre_prueba = "Prueba Base"
        llamadas = []
        def fake_guardar(nombre, tareas, creado_por, conjunto_id):
            llamadas.append((nombre, tareas, creado_por, conjunto_id))
        with patch("viewmodel.fitts_tester_vm.fitts_db.guardar_conjunto",
                   side_effect=fake_guardar):
            with self._registro_exitoso(True):
                with patch.object(self.w, "_volver_al_inicio") as v_inicio:
                    self.w._guardar_mongodb()
        nombre, tareas, creado_por, cid = llamadas[0]
        self.assertEqual(nombre, "Prueba Base")     # identidad = nombre prueba
        self.assertEqual(creado_por, "Prueba Base")
        self.assertIsNone(cid)
        self.assertIn("imagen_b64", tareas[0])      # imagen embebida
        self.assertNotIn("imagen", tareas[0])
        self.assertEqual(self.w.nombre_prueba, "Prueba Base")
        self.assertEqual(self.w.usuario_actual, "Prueba Base")
        v_inicio.assert_called_once()               # volvió al inicio

    def test_guardar_mongodb_ok_en_modo_conjunto_cargado(self):
        """Con un conjunto cargado (modo nube) se actualiza, no se crea."""
        self._configurar_flujo("T1")
        self.w.mongo_activo = True
        self.w._mongo_modo = True
        self.w.conjunto_cargado_id = "abc123"
        self.w.conjunto_cargado_nom = "Conj Car"
        self.w.nombre_prueba = "Otro Nombre"
        llamadas = []
        with patch("viewmodel.fitts_tester_vm.fitts_db.guardar_conjunto",
                   side_effect=lambda *a, **k: llamadas.append(a)):
            with self._registro_exitoso(True):
                with patch.object(self.w, "_volver_al_inicio"):
                    self.w._guardar_mongodb()
        nombre, tareas, creado_por, cid = llamadas[0]
        self.assertEqual(nombre, "Conj Car")
        self.assertEqual(cid, "abc123")

    def test_iniciar_sesion_conecta_mongo(self):
        self.w.mongo_activo = False
        with patch("viewmodel.fitts_tester_vm.fitts_db.conectar"):
            self.w._iniciar_sesion()
        self.assertTrue(self.w.mongo_activo)


class TestExitoLimpiar(TesterFlujoTests):

    def test_limpiar_datos_resetea_todo(self):
        self._configurar_flujo("A")
        self._configurar_flujo("B")
        self.w._mongo_modo = True
        self.w.conjunto_cargado_nom = "X"
        self.w.banner_conjunto.show()
        self.w._limpiar_datos()
        self.assertEqual(self.w.tareas, [])
        self.assertEqual(self.w._pixmaps, {})
        self.assertFalse(self.w._mongo_modo)
        self.assertEqual(self.w.conjunto_cargado_nom, "")
        self.assertFalse(self.w.banner_conjunto.isVisible())
        self.assertEqual(len(self._tarjetas()), 0)

    def test_limpiar_datos_con_tarea_en_edicion_la_descarta(self):
        """Limpiar borra todo, incluida la tarea que estaba en edición."""
        self._configurar_flujo("A")
        self._configurar_flujo("B")
        self.w._editar_tarea(1)
        self.assertEqual(len(self.w.tareas), 1)
        self.w._limpiar_datos()
        self.assertIsNone(self.w._editando_idx)
        self.assertFalse(self.w.banner_edicion.isVisible())
        self.assertEqual(self.w.tareas, [])
        self.assertEqual(len(self._tarjetas()), 0)

    def test_limpiar_anotaciones_resetea_metricas(self):
        self._configurar_flujo()
        self.w._limpiar_anotaciones()
        self.assertEqual(self.w.config_actual, {})
        self.assertEqual(self.w.m_A.lbl_v.text(), "—")
        self.assertTrue(self.w.btn_guardar.isEnabled())  # clic → toast


# ══════════════════════════════════════════════════════════════
#  CASOS DE ERROR
# ══════════════════════════════════════════════════════════════

class TestErrorGuardar(TesterFlujoTests):

    def test_guardar_sin_config_actual_no_agrega(self):
        """Con nombre pero sin objetivo/posición definidos → toast + no guarda."""
        self._configurar_flujo("Base")
        self.w.config_actual = {}
        self.w.inp_nombre.setText("Nueva")
        self.w._guardar_tarea()
        self.assertEqual(len(self.w.tareas), 1)     # no se agregó nada
        self.assertTrue(any(
            "DEFINE UN OBJETIVO Y POSICIÓN INICIAL PARA GUARDAR" in m and e is False
            for m, e in self.toast_msgs))

    def test_guardar_sin_pixmap_no_agrega(self):
        self._configurar_flujo("Base")
        self.w._pixmap_activo = None
        self.w.inp_nombre.setText("Nueva")
        self.w._guardar_tarea()
        self.assertEqual(len(self.w.tareas), 1)
        self.assertTrue(any(
            "DEFINE UN OBJETIVO Y POSICIÓN INICIAL PARA GUARDAR" in m and e is False
            for m, e in self.toast_msgs))

    def test_guardar_sin_nombre_avisa_por_toast(self):
        """Sin nombre → toast de nombre, aunque haya métricas definidas."""
        self._configurar_flujo("Base")
        self.w.config_actual = dict(self.w.config_actual)
        self.w.inp_nombre.setText("")
        self.w._guardar_tarea()
        self.assertTrue(any(
            "DEFINE EL NOMBRE DE LA TAREA PARA GUARDAR SUS MÉTRICAS" in m and e is False
            for m, e in self.toast_msgs))
        self.assertEqual(len(self.w.tareas), 1)


class TestErrorCanvas(TesterFlujoTests):

    def test_objetivo_demasiado_pequeno_no_emite(self):
        """arrastre < 6px: sin rect → sin configuración."""
        self._configurar_flujo()
        self.w._cargar_pixmap(_pixmap_util())
        self.w.canvas.modo = self.w.canvas.MODO_OBJETIVO
        self.w.canvas.arrastrando, self.w.canvas.drag_ini = True, QPoint(10, 10)
        ev = type("E", (), {"position": lambda self: QPointF(12, 12)})()
        self.w.canvas.mouseReleaseEvent(ev)
        self.assertIsNone(self.w.canvas.rect_objetivo)
        self.assertTrue(self.w.btn_guardar.isEnabled())  # clic → toast

    def test_objetivo_sin_posicion_inicial_no_emite(self):
        self.w._cargar_pixmap(_pixmap_util())
        self.w.canvas.rect_objetivo = QRect(10, 10, 100, 60)
        self.w.canvas._emitir_si_lista()            # sin punto inicial
        self.assertEqual(self.w.config_actual, {})
        self.assertTrue(self.w.btn_guardar.isEnabled())  # clic → toast

    def test_modo_objetivo_sin_imagen_avisa(self):
        self.w._pixmap_activo = None
        toasts = self._toasts()
        self.w._modo_objetivo()
        self.assertTrue(any(exito is False for _, exito in toasts))

    def test_modo_inicio_sin_imagen_avisa(self):
        self.w._pixmap_activo = None
        toasts = self._toasts()
        self.w._modo_inicio()
        self.assertTrue(any(exito is False for _, exito in toasts))


class TestErrorEditarEliminar(TesterFlujoTests):

    def test_editar_indice_invalido_ignorado(self):
        self._configurar_flujo("A")
        self.w._editar_tarea(-1)
        self.w._editar_tarea(99)
        self.assertIsNone(self.w._editando_idx)
        self.assertEqual(len(self.w.tareas), 1)

    def test_editar_sin_pixmap_avisa_y_no_edita(self):
        self._configurar_flujo("A")
        del self.w._pixmaps[0]
        toasts = self._toasts()
        self.w._editar_tarea(0)
        self.assertTrue(any(exito is False for _, exito in toasts))
        self.assertIsNone(self.w._editando_idx)

    def test_eliminar_sin_confirmar_no_borra(self):
        self._configurar_flujo("A")
        self._configurar_flujo("B")
        with self._confirmar_eliminar(False):
            self.w._eliminar_tarea(0)
        self.assertEqual(len(self.w.tareas), 2)

    def test_eliminar_indice_invalido_ignorado(self):
        self._configurar_flujo("A")
        self.w._eliminar_tarea(-1)
        self.w._eliminar_tarea(5)
        self.assertEqual(len(self.w.tareas), 1)


class TestErrorImportarExportar(TesterFlujoTests):

    def test_importar_json_vacio_avisa(self):
        ruta = self._json_temp({"tareas": []})
        toasts = self._toasts()
        with patch.object(fitts_tester_view.QFileDialog, "getOpenFileName",
                          return_value=(ruta, "JSON (*.json)")):
            ok = self.w._importar_json()
        self.assertFalse(ok)
        self.assertTrue(any("VACIO O CORRUPTO" in m and exito is False
                            for m, exito in toasts))

    def test_importar_json_invalido_no_toca_estado(self):
        self._configurar_flujo("Local")
        d = Path(tempfile.mkdtemp())
        f = d / "roto.json"
        f.write_text("{esto no es json", encoding="utf-8")
        toasts = self._toasts()
        with patch.object(fitts_tester_view.QFileDialog, "getOpenFileName",
                          return_value=(str(f), "JSON (*.json)")):
            ok = self.w._importar_json()
        self.assertFalse(ok)
        self.assertTrue(any(exito is False for _, exito in toasts))
        self.assertEqual(len(self.w.tareas), 1)     # estado intacto
        self.assertEqual(self.w.tareas[0]["nombre"], "Local")

    def test_importar_sin_imagen_referenciada(self):
        """JSON válido sin imagen (ni b64 ni archivo): importa sin pixmap."""
        datos = _json_conjunto([{
            "nombre": "SinImg", "descripcion": "",
            "obj_x": 0, "obj_y": 0, "obj_w": 50, "obj_h": 30,
            "obj_cx": 25, "obj_cy": 15, "ini_x": 0, "ini_y": 0,
            "A": 29.15, "W": 30, "W_rect": 50, "angulo_deg": 0.0,
            "ID": 1.0, "mt_teorico": 200.0,
        }], con_b64=False)
        ruta = self._json_temp(datos)
        with patch.object(fitts_tester_view.QFileDialog, "getOpenFileName",
                          return_value=(ruta, "JSON (*.json)")):
            ok = self.w._importar_json()
        self.assertTrue(ok)
        self.assertEqual(len(self.w.tareas), 1)
        self.assertEqual(self.w._pixmaps, {})       # sin imágenes
        # Sin imagen: botones activos pero el clic avisa por toast
        self.assertTrue(self.w.btn_obj.isEnabled())
        self.w._modo_objetivo()
        self.assertTrue(any("NO HAY UNA IMAGEN CARGADA" in m and exito is False
                            for m, exito in self.toast_msgs))

    def test_exportar_a_ruta_invalida_avisa(self):
        self._configurar_flujo("A")
        ruta = str(Path(tempfile.mkdtemp()) / "no_existe" / "salida.json")
        toasts = self._toasts()
        with patch.object(fitts_tester_view.QFileDialog, "getSaveFileName",
                          return_value=(ruta, "JSON (*.json)")):
            ok = self.w._exportar_json()
        self.assertFalse(ok)
        self.assertTrue(any(exito is False for _, exito in toasts))

    def test_exportar_y_guardar_sin_tareas_avisa(self):
        toasts = self._toasts()
        self.w._exportar_y_guardar()
        self.assertTrue(any("PRIMERO CAPTURE" in m and exito is False
                            for m, exito in toasts))

    def test_exportar_y_guardar_seleccion_no_guarda_en_nube(self):
        """Exporta pero responde No a Mongo → nube intacta."""
        self._configurar_flujo("A")
        self.w.mongo_activo = True
        out = Path(tempfile.mkdtemp()) / "salida.json"
        llamadas = []
        with patch.object(fitts_tester_view.QFileDialog, "getSaveFileName",
                          return_value=(str(out), "JSON (*.json)")):
            with self._exportar_mongo(False):
                with patch("viewmodel.fitts_tester_vm.fitts_db.guardar_conjunto",
                           side_effect=lambda *a, **k: llamadas.append(1)):
                    self.w._exportar_y_guardar()
        self.assertEqual(llamadas, [])              # no se guardó en nube
        self.assertTrue(out.exists())               # JSON sí se exportó

    def test_exportar_y_guardar_desea_guardar_en_nube(self):
        self._configurar_flujo("A")
        self.w.mongo_activo = True
        self.w.nombre_prueba = "Mi Prueba"
        out = Path(tempfile.mkdtemp()) / "salida.json"
        guardado = []
        with patch.object(fitts_tester_view.QFileDialog, "getSaveFileName",
                          return_value=(str(out), "JSON (*.json)")):
            with self._exportar_mongo(True):
                with self._registro_exitoso(True):
                    with patch.object(self.w, "_volver_al_inicio"):
                        with patch("viewmodel.fitts_tester_vm.fitts_db.guardar_conjunto",
                                   side_effect=lambda *a, **k: guardado.append(a)):
                            self.w._exportar_y_guardar()
        self.assertEqual(len(guardado), 1)
        self.assertEqual(guardado[0][0], "Mi Prueba")

    def test_exportar_y_guardar_json_cancelado_no_pregunta_mongo(self):
        """Cancela el guardado JSON → no se muestra pregunta de nube."""
        self._configurar_flujo("A")
        self.w.mongo_activo = True
        dialogos = []
        with patch.object(fitts_tester_view.QFileDialog, "getSaveFileName",
                          return_value=("", "JSON (*.json)")):
            with patch.object(fitts_login_view.DialogoExportarMongo, "exec",
                              side_effect=lambda *a, **k: dialogos.append(1)):
                self.w._exportar_y_guardar()
        self.assertEqual(dialogos, [])


class TestErrorMongoDB(TesterFlujoTests):

    def test_guardar_mongodb_sin_tareas_no_hace_nada(self):
        self.w.mongo_activo = True
        guardados = []
        with patch("viewmodel.fitts_tester_vm.fitts_db.guardar_conjunto",
                   side_effect=lambda *a, **k: guardados.append(1)):
            self.w._guardar_mongodb()
        self.assertEqual(guardados, [])

    def test_guardar_mongodb_sin_nube_no_hace_nada(self):
        self._configurar_flujo("A")
        self.w.mongo_activo = False
        guardados = []
        with patch("viewmodel.fitts_tester_vm.fitts_db.guardar_conjunto",
                   side_effect=lambda *a, **k: guardados.append(1)):
            self.w._guardar_mongodb()
        self.assertEqual(guardados, [])

    def test_guardar_mongodb_error_conexion_avisa(self):
        self._configurar_flujo("A")
        self.w.mongo_activo = True
        toasts = self._toasts()
        with patch("viewmodel.fitts_tester_vm.fitts_db.guardar_conjunto",
                   side_effect=RuntimeError("sin servidor")):
            self.w._guardar_mongodb()
        self.assertTrue(any("NO SE PUDO GUARDAR" in m and exito is False
                            for m, exito in toasts))

    def test_iniciar_sesion_error_conexion_no_activa_nube(self):
        self.w.mongo_activo = False
        toasts = self._toasts()
        with patch("viewmodel.fitts_tester_vm.fitts_db.conectar",
                   side_effect=RuntimeError("no mongo")):
            self.w._iniciar_sesion()
        self.assertFalse(self.w.mongo_activo)
        self.assertTrue(any("NO SE PUDO CONECTAR" in m and exito is False
                            for m, exito in toasts))

    def test_tareas_sin_imagen_avisa_al_guardar_conjunto(self):
        self._configurar_flujo("SinImg")
        self.w.tareas[0].pop("imagen", None)
        self.w._pixmaps = {}
        self.w.mongo_activo = True
        toasts = self._toasts()
        with patch("viewmodel.fitts_tester_vm.fitts_db.guardar_conjunto"):
            with self._registro_exitoso(True):
                with patch.object(self.w, "_volver_al_inicio"):
                    self.w._guardar_mongodb()
        self.assertTrue(any("SIN IMAGEN" in m and exito is False
                            for m, exito in toasts))

    def test_guardar_mongodb_sin_nombre_usa_conjunto_sin_nombre(self):
        self._configurar_flujo("T1")
        self.w.mongo_activo = True
        self.w.nombre_prueba = ""
        guardados = []
        with patch("viewmodel.fitts_tester_vm.fitts_db.guardar_conjunto",
                   side_effect=lambda *a, **k: guardados.append(a)):
            with self._registro_exitoso(True):
                with patch.object(self.w, "_volver_al_inicio"):
                    self.w._guardar_mongodb()
        self.assertEqual(guardados[0][0], "Conjunto sin nombre")


class TestErrorRegistro(TesterFlujoTests):

    def test_flujo_registrar_cancelado_vuelve_al_inicio(self):
        self.w._salida_intencional = False
        with patch.object(fitts_login_view.DialogoRegistrarPrueba, "exec",
                          return_value=QDialog.DialogCode.Rejected):
            self.w._flujo_registrar_prueba()
        self.assertTrue(self.w._salida_intencional)  # → _volver_al_inicio


if __name__ == "__main__":
    unittest.main(verbosity=2)