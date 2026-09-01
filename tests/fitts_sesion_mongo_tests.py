"""
tests/fitts_sesion_mongo_tests.py — Tests para guardado de sesión en MongoDB y visor Tester
"""

import unittest
from unittest.mock import patch, MagicMock

from PyQt6.QtWidgets import QApplication
from PyQt6.QtCore import Qt

import db.fitts_db as fitts_db
from view.fitts_usuario_view import FittsUsuarioView
from viewmodel.fitts_usuario_vm import FittsUsuarioViewModel
from view.fitts_tester_view import FittsTesterView
from viewmodel.fitts_tester_vm import FittsTesterViewModel
import view.fitts_login_view as fitts_login_view
from config.theme import CARD, ERROR, PRIMARIO


class FittsSesionMongoTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.toast_msgs = []
        self._toast_patch = patch(
            "view.fitts_toast.mostrar_toast",
            side_effect=lambda v, m, **k: self.toast_msgs.append((str(m), k.get("exito", True)))
        )
        self._toast_patch.start()
        self.addCleanup(self._toast_patch.stop)

    def test_barras_no_sobrescriben_fondos_de_botones(self):
        def color_interior(boton):
            imagen = boton.grab().toImage()
            return imagen.pixelColor(6, boton.height() // 2).name().lower()

        vista_usuario = FittsUsuarioView()
        vista_usuario.resize(1920, 1000)
        vista_usuario.btn_csv.setEnabled(True)
        vista_usuario.show()
        self.app.processEvents()

        self.assertEqual(color_interior(vista_usuario.btn_cargar), PRIMARIO.lower())
        self.assertEqual(color_interior(vista_usuario.btn_cerrar), ERROR.lower())
        self.assertEqual(color_interior(vista_usuario.btn_toggle_tareas), CARD.lower())
        vista_usuario.close()

        vista_tester = FittsTesterView()
        vista_tester.resize(1920, 1000)
        vista_tester.show()
        self.app.processEvents()

        self.assertEqual(color_interior(vista_tester.btn_captura), PRIMARIO.lower())
        self.assertEqual(color_interior(vista_tester.btn_obj), CARD.lower())
        vista_tester.close()

    def test_guardar_sesion_usuario_db(self):
        """Verifica que guardar_sesion_usuario construya el documento correcto con ley de fitts."""
        datos_usuario = {
            "nombre": "Carlos",
            "apellido": "Rivera",
            "correo": "carlos@example.com",
            "edad": 24,
            "escolaridad": "Universitaria",
            "navegador": "Chrome",
            "sitio_web": "http://example.com",
            "fecha_evaluacion": "2026-08-31"
        }
        resultados = [
            {
                "nombre": "Tarea 1",
                "exito": True,
                "A": 300.0,
                "W": 50.0,
                "ID": 2.807,
                "mt_teorico": 450.0,
                "mt_real": 420.0,
                "delta": -30.0,
                "clics": 1
            },
            {
                "nombre": "Tarea 2",
                "exito": False,
                "A": 500.0,
                "W": 30.0,
                "ID": 4.14,
                "mt_teorico": 600.0,
                "mt_real": 650.0,
                "delta": 50.0,
                "clics": 2
            }
        ]

        mock_insert = MagicMock()
        mock_insert.inserted_id = "507f1f77bcf86cd799439011"
        mock_db = MagicMock()
        mock_db.resultados.insert_one.return_value = mock_insert

        with patch("db.fitts_db.conectar", return_value=mock_db):
            sesion_id = fitts_db.guardar_sesion_usuario(
                datos_usuario, "conjunto123", "Mi Conjunto", resultados
            )
            self.assertEqual(sesion_id, "507f1f77bcf86cd799439011")
            args, _ = mock_db.resultados.insert_one.call_args
            doc = args[0]
            self.assertEqual(doc["usuario"], "Carlos Rivera")
            self.assertEqual(doc["correo"], "carlos@example.com")
            self.assertEqual(doc["resumen"]["total_tareas"], 2)
            self.assertEqual(doc["resumen"]["exitos"], 1)
            self.assertEqual(doc["resumen"]["tasa_exito_pct"], 50.0)
            self.assertEqual(len(doc["resultados"]), 2)

    def test_cerrar_y_guardar_sesion_usuario_bloqueado_en_ejecucion(self):
        """No permite cerrar mientras una tarea está en ejecución activa."""
        vista_usuario = FittsUsuarioView()
        vm_usuario = FittsUsuarioViewModel(vista_usuario)
        vista_usuario.canvas.fase = 2  # FASE_MOVER

        with patch.object(vm_usuario, "_volver_al_inicio") as mock_volver:
            vm_usuario._cerrar_y_guardar_sesion()
            mock_volver.assert_not_called()
            self.assertTrue(any("DEBE FINALIZAR" in m for m, _ in self.toast_msgs))
        vista_usuario.close()

    def test_cerrar_y_guardar_sesion_usuario_guarda_en_mongo(self):
        """Al cerrar con resultados, guarda en MongoDB y emite volver_a_inicio."""
        vista_usuario = FittsUsuarioView()
        vm_usuario = FittsUsuarioViewModel(vista_usuario)
        vista_usuario.canvas.fase = 0  # FASE_ESPERA
        vm_usuario.datos_usuario = {
            "nombre": "Ana", "apellido": "Gomez", "correo": "ana@test.com"
        }
        vm_usuario.usuario_actual = "Ana Gomez"
        vm_usuario.resultados = [
            {"nombre": "T1", "exito": True, "A": 100, "W": 50, "ID": 1.5, "mt_teorico": 200, "mt_real": 190, "delta": -10, "clics": 1}
        ]
        vm_usuario.mongo_activo = True

        guardadas = []
        with patch("db.fitts_db.guardar_sesion_usuario", side_effect=lambda *a: guardadas.append(a)):
            with patch.object(vm_usuario, "volver_a_inicio") as mock_signal:
                vm_usuario._cerrar_y_guardar_sesion()
                self.assertEqual(len(guardadas), 1)
                self.assertEqual(guardadas[0][0]["correo"], "ana@test.com")
                mock_signal.emit.assert_called_once()
        vista_usuario.close()

    def test_dialogo_historial_tester_filtrar_y_cargar(self):
        """Verifica la carga y filtrado en el diálogo del Tester."""
        sesiones = [
            {
                "usuario": "Carlos Rivera",
                "correo": "carlos@test.com",
                "conjunto_nombre": "Prueba Alpha",
                "fecha": "2026-08-31 12:00",
                "resumen": {"total_tareas": 2, "exitos": 2, "mt_real_promedio": 400.0, "delta_promedio": -20.0},
                "resultados": [
                    {"nombre": "Tarea 1", "exito": True, "A": 200, "W": 40, "ID": 2.5, "mt_teorico": 300, "mt_real": 280, "delta": -20, "clics": 1}
                ]
            },
            {
                "usuario": "Maria Lopez",
                "correo": "maria@test.com",
                "conjunto_nombre": "Prueba Beta",
                "fecha": "2026-08-31 13:00",
                "resumen": {"total_tareas": 1, "exitos": 0, "mt_real_promedio": 500.0, "delta_promedio": 100.0},
                "resultados": [
                    {"nombre": "Tarea 1", "exito": False, "A": 300, "W": 20, "ID": 4.0, "mt_teorico": 400, "mt_real": 500, "delta": 100, "clics": 3}
                ]
            }
        ]

        dlg = fitts_login_view.DialogoHistorialPruebasTester(sesiones)
        self.assertEqual(dlg.tabla_sesiones.rowCount(), 2)

        # Filtro por usuario
        dlg._filtrar_sesiones("Maria")
        self.assertEqual(dlg.tabla_sesiones.rowCount(), 1)
        self.assertEqual(dlg.tabla_sesiones.item(0, 1).text(), "Maria Lopez")

        # Quitar filtro
        dlg._filtrar_sesiones("")
        self.assertEqual(dlg.tabla_sesiones.rowCount(), 2)
        dlg.close()

    def test_navegacion_close_event_bloquea_si_fase_activa(self):
        """En Módulo Usuario con tarea en ejecución activa, la X de Windows no cierra."""
        from viewmodel.fitts_navigation import FittsNavigationController
        from PyQt6.QtGui import QCloseEvent

        with patch("view.fitts_login_view.LoginDialog.exec", return_value=0):
            nav = FittsNavigationController()
            nav.setCurrentIndex(1)
            nav.vista_usuario.canvas.fase = 2  # FASE_MOVER

            evt = QCloseEvent()
            nav.closeEvent(evt)
            self.assertFalse(evt.isAccepted())
            self.assertEqual(nav.currentIndex(), 1)  # Se queda en módulo usuario
            nav.close()

    def test_navegacion_close_event_guarda_y_vuelve_a_inicio(self):
        """En Módulo Usuario sin tarea activa, la X de Windows guarda y vuelve a Inicio."""
        from viewmodel.fitts_navigation import FittsNavigationController
        from PyQt6.QtGui import QCloseEvent

        with patch("view.fitts_login_view.LoginDialog.exec", return_value=0):
            nav = FittsNavigationController()
            nav.setCurrentIndex(1)
            nav.vista_usuario.canvas.fase = 0  # FASE_ESPERA
            nav.usuario_vm.datos_usuario = {"nombre": "Juan", "correo": "juan@test.com"}
            nav.usuario_vm.resultados = [{"nombre": "T1", "exito": True, "A": 100, "W": 50, "ID": 1.5, "mt_teorico": 200, "mt_real": 190, "delta": -10, "clics": 1}]
            nav.usuario_vm.mongo_activo = True

            guardadas = []
            with patch("db.fitts_db.guardar_sesion_usuario", side_effect=lambda *a: guardadas.append(a)):
                evt = QCloseEvent()
                nav.closeEvent(evt)
                self.assertFalse(evt.isAccepted())  # No mata la ventana
                self.assertEqual(len(guardadas), 1)  # Guarda en MongoDB
                self.assertEqual(nav.currentIndex(), 0)  # Vuelve a inicio

            # Al cerrar en inicio (índice 0) sí acepta el cierre
            evt0 = QCloseEvent()
            nav.closeEvent(evt0)
            self.assertTrue(evt0.isAccepted())
            nav.close()


if __name__ == "__main__":
    unittest.main()
