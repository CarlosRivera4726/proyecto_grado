"""
tests/test_fitts_heatmap.py — Pruebas unitarias para el generador de mapas de calor gaussiano
"""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PyQt6.QtWidgets import QApplication
from PyQt6.QtGui import QPixmap, QColor
from PyQt6.QtCore import Qt

from model.fitts_heatmap import interpolar_trayectoria, generar_mapa_calor


class TestFittsHeatmap(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_interpolacion_trayectoria_vacia_o_un_punto(self):
        self.assertEqual(interpolar_trayectoria([]), [])
        self.assertEqual(interpolar_trayectoria([{"x": 10, "y": 10, "t": 0.1}]), [])

    def test_interpolacion_trayectoria_varios_puntos(self):
        raw = [
            {"x": 0, "y": 0, "t": 0.0},
            {"x": 40, "y": 0, "t": 0.1},
            {"x": 40, "y": 30, "t": 0.2}
        ]
        interp = interpolar_trayectoria(raw, paso_px=5.0)
        # Debe generar puntos intermedios a lo largo de los dos segmentos
        self.assertGreater(len(interp), len(raw))
        # El primer punto debe empezar cerca de 0,0
        self.assertAlmostEqual(interp[0][0], 0.0)
        self.assertAlmostEqual(interp[0][1], 0.0)
        # El último punto debe terminar en 40,30
        self.assertAlmostEqual(interp[-1][0], 40.0)
        self.assertAlmostEqual(interp[-1][1], 30.0)

    def test_generar_mapa_calor_crea_archivo_png(self):
        pix = QPixmap(300, 200)
        pix.fill(QColor("white"))

        tray = [
            {"x": 50, "y": 50, "t": 0.0},
            {"x": 100, "y": 80, "t": 0.05},
            {"x": 150, "y": 100, "t": 0.1},
            {"x": 200, "y": 120, "t": 0.15},
            {"x": 250, "y": 150, "t": 0.2}
        ]

        ruta = generar_mapa_calor(pix, tray, max_ancho=400)
        self.assertIsNotNone(ruta)
        self.assertTrue(os.path.exists(ruta))
        self.assertTrue(ruta.endswith(".png"))

        # Limpieza
        try:
            os.remove(ruta)
        except OSError:
            pass


if __name__ == "__main__":
    unittest.main()
