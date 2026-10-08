"""
tests/test_fitts_paginas_objetivo.py — Tests para la colección de páginas objetivo y reporte PDF sin vista fantasma
"""

import os
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from unittest.mock import patch, MagicMock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PyQt6.QtWidgets import QApplication
from PyQt6.QtCore import QObject
from PyQt6.QtGui import QPixmap

import db.fitts_db as fitts_db
from viewmodel.fitts_web_usuario_vm import FittsWebUsuarioViewModel


class TestFittsPaginasObjetivo(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_guardar_y_deduplicar_paginas_objetivo(self):
        """Verifica que una página objetivo se guarde inicialmente y que un segundo
        tester con la misma URL principal y URL objetivo no duplique la entrada."""
        db_mock = MagicMock()
        
        # Simulación 1: Base de datos limpia (no existe url_principal)
        db_mock.paginas_objetivo.find_one.return_value = None
        
        with patch("db.fitts_db.conectar", return_value=db_mock):
            res1 = fitts_db.guardar_pagina_objetivo(
                url_principal="https://miportal.com",
                url_objetivo="https://miportal.com/formulario",
                captura_b64="data:image/jpeg;base64,AAAA",
                ancho=1280,
                alto=800,
                creado_por="Tester1"
            )
            self.assertTrue(res1["guardado"])
            self.assertFalse(res1["ya_existia"])
            db_mock.paginas_objetivo.insert_one.assert_called_once()
            
            # Simulación 2: Segundo tester entra con la misma URL principal y misma URL objetivo
            db_mock.paginas_objetivo.reset_mock()
            doc_existente = {
                "_id": "mock_id_123",
                "url_principal": "https://miportal.com",
                "paginas": [
                    {
                        "url_objetivo": "https://miportal.com/formulario",
                        "captura_b64": "data:image/jpeg;base64,AAAA",
                        "ancho": 1280,
                        "alto": 800,
                    }
                ]
            }
            db_mock.paginas_objetivo.find_one.return_value = doc_existente
            
            res2 = fitts_db.guardar_pagina_objetivo(
                url_principal="https://miportal.com/",
                url_objetivo="https://miportal.com/formulario/",
                captura_b64="data:image/jpeg;base64,BBBB",
                ancho=1280,
                alto=800,
                creado_por="Tester2"
            )
            # No debe guardar de nuevo ni duplicar, sino apuntar a la existente
            self.assertFalse(res2["guardado"])
            self.assertTrue(res2["ya_existia"])
            db_mock.paginas_objetivo.insert_one.assert_not_called()
            db_mock.paginas_objetivo.update_one.assert_not_called()

    def test_obtener_pagina_objetivo(self):
        """Verifica la consulta y recuperación de la página objetivo almacenada."""
        db_mock = MagicMock()
        doc = {
            "_id": "mock_id_123",
            "url_principal": "https://miportal.com",
            "paginas": [
                {
                    "url_objetivo": "https://miportal.com/login",
                    "captura_b64": "data:image/jpeg;base64,CCCC",
                    "ancho": 1920,
                    "alto": 1080,
                    "creado_en": datetime.now(timezone.utc),
                    "creado_por": "Tester1"
                }
            ]
        }
        db_mock.paginas_objetivo.find_one.return_value = doc
        
        with patch("db.fitts_db.conectar", return_value=db_mock):
            pag = fitts_db.obtener_pagina_objetivo(
                url_principal="https://miportal.com",
                url_objetivo="https://miportal.com/login"
            )
            self.assertIsNotNone(pag)
            self.assertEqual(pag["captura_b64"], "data:image/jpeg;base64,CCCC")
            self.assertEqual(pag["ancho"], 1920)
            self.assertEqual(pag["alto"], 1080)

    def test_capturar_pagina_completa_usa_coleccion_sin_generacion_fantasma(self):
        """Verifica que el ViewModel de usuario recupere la página de la colección sin instanciar
        ninguna vista fantasma ni abrir navegadores ocultos."""
        mock_view = MagicMock()
        dummy_page = QObject()
        dummy_page.setWebChannel = MagicMock()
        dummy_page.runJavaScript = MagicMock()
        mock_view.web_view.page.return_value = dummy_page
        mock_view.web_view.url.return_value.toString.return_value = "https://miportal.com/tarea1"

        vm = FittsWebUsuarioViewModel(mock_view)
        vm.tareas = [
            {"nombre": "Tarea 1", "url": "https://miportal.com/tarea1", "url_principal": "https://miportal.com", "url_objetivo": "https://miportal.com/tarea1"}
        ]
        vm.idx_actual = 0
        vm.url_principal = "https://miportal.com"

        # Crear pixmap válido de prueba en base64
        test_pm = QPixmap(100, 100)
        test_pm.fill()
        from PyQt6.QtCore import QBuffer, QIODevice
        import base64
        buf = QBuffer()
        buf.open(QIODevice.OpenModeFlag.WriteOnly)
        test_pm.save(buf, "PNG")
        b64_str = base64.b64encode(buf.data().data()).decode("ascii")

        pag_guardada = {
            "url_principal": "https://miportal.com",
            "url_objetivo": "https://miportal.com/tarea1",
            "captura_b64": b64_str,
            "ancho": 100,
            "alto": 100
        }

        with patch("db.fitts_db.obtener_pagina_objetivo", return_value=pag_guardada) as mock_get_pag:
            captura_resultado = {"pm": None}
            def _callback(pm, crop_reg=None):
                captura_resultado["pm"] = pm

            vm._capturar_pagina_completa(
                url="https://miportal.com/tarea1",
                doc_w=800,
                doc_h=600,
                on_listo=_callback,
                tarea=vm.tareas[0]
            )

            mock_get_pag.assert_called_once()
            self.assertIsNotNone(captura_resultado["pm"])
            self.assertFalse(captura_resultado["pm"].isNull())


    def test_aplicar_conjunto_cargado_preserva_url_principal(self):
        """Verifica que al cargar un conjunto en el ViewModel del Tester, la url_principal
        se preserve y se use como destino prioritario de navegación."""
        from viewmodel.fitts_web_tester_vm import FittsWebTesterViewModel
        
        view_mock = MagicMock()
        with patch("viewmodel.fitts_web_tester_vm.QWebChannel"):
            vm = FittsWebTesterViewModel(view_mock)
        vm._navegar_a_url = MagicMock()

        tareas_mock = [
            {
                "nombre": "Tarea 1",
                "url": "https://miportal.com/seccion/tarea1",
                "url_objetivo": "https://miportal.com/seccion/tarea1",
                "url_principal": "https://miportal.com"
            }
        ]

        # Caso 1: Se pasa url_principal explícitamente (ej: desde MongoDB o JSON)
        vm._aplicar_conjunto_cargado(
            tareas_cargadas=tareas_mock,
            nombre="Conjunto Prueba",
            url_principal="https://miportal.com"
        )
        self.assertEqual(vm.url_principal, "https://miportal.com")
        vm._navegar_a_url.assert_called_with("https://miportal.com")

        # Caso 2: url_principal no viene en raíz, pero las tareas la contienen
        vm._navegar_a_url.reset_mock()
        vm._aplicar_conjunto_cargado(
            tareas_cargadas=tareas_mock,
            nombre="Conjunto Prueba 2",
            url_principal=None
        )
        self.assertEqual(vm.url_principal, "https://miportal.com")
        vm._navegar_a_url.assert_called_with("https://miportal.com")

        # Caso 3: Edición interactiva de la URL principal desde la interfaz
        vm._on_url_principal_modificada("https://nuevoportal.com")
        self.assertEqual(vm.url_principal, "https://nuevoportal.com")
        self.assertEqual(vm.tareas[0]["url_principal"], "https://nuevoportal.com")


if __name__ == "__main__":
    unittest.main()
