"""
tests/test_fitts_logo.py — Pruebas unitarias para Logo Dinámico y Fallback Local
================================================================================
Valida:
1. Almacenamiento y recuperación binaria del logo en MongoDB (fitts_db).
2. Fallback automático ante errores de conexión o timeout.
3. Resolución local de archivos en assets/logo/.
4. Carga inmediata de pixmap y worker asíncrono en fitts_logo_helper.
"""

import unittest
from unittest.mock import patch, MagicMock
from pathlib import Path
from PyQt6.QtWidgets import QApplication, QLabel
from PyQt6.QtGui import QPixmap
import sys

import db.fitts_db as fitts_db
import view.fitts_logo_helper as logo_helper


class TestFittsLogoDinamico(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication(sys.argv)

    def test_01_resolucion_ruta_local(self):
        """Verifica que se detecte el archivo en assets/logo/logo.png."""
        ruta = logo_helper.obtener_ruta_logo_local()
        self.assertIsNotNone(ruta, "No se encontró el directorio o archivo del logo local.")
        self.assertTrue(ruta.exists(), f"El archivo {ruta} no existe físicamente.")
        self.assertEqual(ruta.name.lower(), "logo.png")

    def test_02_pixmap_local_valido(self):
        """Verifica que se genere un QPixmap local no nulo con las dimensiones deseadas."""
        px = logo_helper.obtener_pixmap_local(max_w=190, max_h=120)
        self.assertIsNotNone(px)
        self.assertFalse(px.isNull())
        self.assertLessEqual(px.width(), 190)
        self.assertLessEqual(px.height(), 120)

    def test_03_icono_app_valido(self):
        """Verifica que se genere un QIcon institucional a partir del logo."""
        ico = logo_helper.obtener_icono_app(64)
        self.assertIsNotNone(ico)
        self.assertFalse(ico.isNull())

    def test_04_guardar_y_obtener_logo_mongo_mock(self):
        """Valida que guardar_logo_app y obtener_logo_app interactúen correctamente con MongoDB."""
        fake_bytes = b"\x89PNG\r\n\x1a\nTESTLOGO123"
        mock_col = MagicMock()
        mock_doc = {"clave": "logo_app", "datos_bin": fake_bytes, "formato": "png"}
        mock_col.find_one.return_value = mock_doc

        mock_db = MagicMock()
        mock_db.configuracion = mock_col

        with patch("db.fitts_db.conectar", return_value=mock_db):
            ok = fitts_db.guardar_logo_app(fake_bytes, formato="png")
            self.assertTrue(ok)
            mock_col.update_one.assert_called_once()

            recuperado = fitts_db.obtener_logo_app()
            self.assertEqual(recuperado, fake_bytes)

    def test_05_obtener_logo_fallback_en_error(self):
        """Si MongoDB lanza una excepción o timeout, obtener_logo_app debe retornar None limpiamente."""
        with patch("db.fitts_db.conectar", side_effect=Exception("Timeout simulado de red")):
            res = fitts_db.obtener_logo_app(timeout_ms=500)
            self.assertIsNone(res, "Debe retornar None para permitir el fallback sin excepciones.")

    def test_06_configurar_logo_dinamico_inmediato(self):
        """Verifica que configurar_logo_dinamico asigne de inmediato el logo local en el QLabel."""
        lbl = QLabel()
        worker = logo_helper.configurar_logo_dinamico(lbl, max_w=190, max_h=120)
        
        # El pixmap debe estar asignado inmediatamente (0ms)
        self.assertIsNotNone(lbl.pixmap(), "El QLabel debe tener un QPixmap inmediatamente.")
        self.assertFalse(lbl.pixmap().isNull(), "El QPixmap asignado no debe ser nulo.")

        if worker:
            worker.wait(3000)


if __name__ == "__main__":
    unittest.main()
