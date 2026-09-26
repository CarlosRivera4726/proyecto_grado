"""
tests/fitts_sesion_mongo_tests.py — Tests para guardado de sesión en MongoDB y visor Tester
"""

import os
import sys
import tempfile
import unittest
from datetime import datetime
from unittest.mock import patch, MagicMock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PyQt6.QtWebEngineWidgets import QWebEngineView
from PyQt6.QtWidgets import QApplication
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QCloseEvent

import db.fitts_db as fitts_db
import view.fitts_login_view as fitts_login_view
from viewmodel.fitts_navigation import FittsNavigationController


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
                "A": 300.0,
                "W": 50.0,
                "ID": 2.807,
                "mt_teorico": 450.0,
                "mt_real": 420.0,
                "delta": -30.0,
                "cantidad_clics": 1,
                "trayectoria": [(0, 0), (10, 10)],
                "tiempos_tray": [0.0, 0.42],
            },
            {
                "nombre": "Tarea 2",
                "A": 500.0,
                "W": 30.0,
                "ID": 4.14,
                "mt_teorico": 600.0,
                "mt_real": 650.0,
                "delta": 50.0,
                "cantidad_clics": 2,
                "timeout": True,
                "trayectoria": [(0, 0), (20, 20)],
                "tiempos_tray": [0.0, 0.65],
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
            self.assertEqual(doc["tipo_documento"], "sesion_usuario")
            self.assertEqual(doc["version_esquema"], 2)
            self.assertEqual(doc["resumen"]["total_tareas"], 2)
            self.assertEqual(doc["resumen"]["completadas"], 2)
            self.assertNotIn("exitos", doc["resumen"])
            self.assertEqual(len(doc["resultados"]), 2)
            self.assertNotIn("exito", doc["resultados"][0])
            self.assertEqual(doc["resultados"][1]["clics"], 2)
            self.assertTrue(doc["resultados"][1]["timeout"])

    def test_listar_sesiones_excluye_resultados_individuales(self):
        mock_db = MagicMock()
        mock_db.resultados.find.return_value.sort.return_value = []
        with patch("db.fitts_db.conectar", return_value=mock_db):
            self.assertEqual(fitts_db.listar_sesiones_resultados(), [])
        mock_db.resultados.find.assert_called_once_with(
            {"resultados": {"$exists": True}}
        )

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

        # Filtro por usuario (se muestra solo el primer término + "...")
        dlg._filtrar_sesiones("Maria")
        self.assertEqual(dlg.tabla_sesiones.rowCount(), 1)
        self.assertIn("Maria", dlg.tabla_sesiones.item(0, 1).text())

        # Quitar filtro
        dlg._filtrar_sesiones("")
        self.assertEqual(dlg.tabla_sesiones.rowCount(), 2)
        dlg.close()

    def test_generar_mapa_calor_tarea_y_pdf(self):
        """Verifica que el diálogo del Tester genere el PDF con el reporte visual usando la imagen de la sesión."""
        from PIL import Image as PILImage
        fd, temp_img = tempfile.mkstemp(suffix='.png', prefix='test_real_heatmap_')
        os.close(fd)
        img = PILImage.new('RGB', (400, 300), color=(73, 109, 137))
        img.save(temp_img, "PNG")

        sesion = {
            "usuario": "Test Heatmap",
            "correo": "test@fitts.com",
            "fecha": datetime.now(),
            "resumen": {"total_tareas": 1, "completadas": 1, "mt_real_promedio": 1200},
            "resultados": [
                {
                    "nombre": "Tarea Test Visual",
                    "url": "https://test.com",
                    "selector_css": "#btn-test",
                    "A": 300.0,
                    "W": 50.0,
                    "ID": 2.5,
                    "mt_teorico": 800.0,
                    "mt_real": 1200.0,
                    "delta": 400.0,
                    "clics": 1,
                    "exito": True,
                    "heatmap": temp_img
                }
            ]
        }
        dlg = fitts_login_view.DialogoHistorialPruebasTester([sesion])
        dlg.sesion_seleccionada = sesion
        temp_pdf = os.path.join(tempfile.gettempdir(), "test_reporte_tester.pdf")
        with patch("PyQt6.QtWidgets.QFileDialog.getSaveFileName", return_value=(temp_pdf, "PDF")):
            with patch("os.startfile", return_value=None):
                dlg._generar_pdf()

        self.assertTrue(os.path.exists(temp_pdf))
        self.assertGreater(os.path.getsize(temp_pdf), 1000)

        # Limpieza
        if os.path.exists(temp_img):
            try:
                os.remove(temp_img)
            except Exception:
                pass
        if os.path.exists(temp_pdf):
            try:
                os.remove(temp_pdf)
            except Exception:
                pass
        dlg.close()


if __name__ == "__main__":
    unittest.main(exit=False)
