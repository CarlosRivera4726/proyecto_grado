"""
tests/test_fitts_heatmap.py — Pruebas unitarias para el generador de mapas de calor gaussiano
"""

import os
import sys
import base64
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PyQt6.QtWidgets import QApplication
from PyQt6.QtGui import QPixmap, QColor, QImage
from PyQt6.QtCore import Qt

from model.fitts_heatmap import interpolar_trayectoria, generar_mapa_calor, componer_heatmap_png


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

    def test_componer_heatmap_png_aplica_zona_de_calor_sobre_la_captura(self):
        """El pipeline JS->PNG (el que alimenta el reporte PDF) debe dejar la
        zona de calor visible: el resultado NO puede quedar como la captura
        original sin superponer."""
        from PIL import Image, ImageDraw

        # Captura base: fondo blanco puro
        base = QPixmap(200, 150)
        base.fill(QColor("white"))

        # Heatmap sintético estilo heatmapper JS: círculos con gradiente encima
        hm_img = Image.new("RGBA", (200, 150), (0, 0, 0, 0))
        drw = ImageDraw.Draw(hm_img)
        for (cx, cy) in [(60, 60), (120, 90)]:
            drw.ellipse([cx - 30, cy - 30, cx + 30, cy + 30],
                        fill=(240, 80, 30, 180))
        fd_tmp, png_tmp = None, None
        import tempfile
        fd_tmp, png_tmp = tempfile.mkstemp(suffix='.png')
        os.close(fd_tmp)
        hm_img.save(png_tmp, format='PNG')
        with open(png_tmp, 'rb') as f:
            data_url = "data:image/png;base64," + base64.b64encode(f.read()).decode("ascii")
        os.remove(png_tmp)

        ruta = componer_heatmap_png(base, data_url)
        self.assertIsNotNone(ruta)
        self.assertTrue(os.path.exists(ruta))

        out = QImage(ruta)
        diferencias = 0
        for yy in range(out.height()):
            for xx in range(out.width()):
                c = out.pixelColor(xx, yy)
                if c.red() < 240 or c.green() < 240 or c.blue() < 240:
                    diferencias += 1
        # La zona de calor debe cubrir una superficie apreciable (no un pixel perdido)
        self.assertGreater(diferencias, 500)

        os.remove(ruta)


if __name__ == "__main__":
    unittest.main()
