"""
tests/test_fitts_web.py — Pruebas unitarias para el módulo de tareas web y Ley de Fitts
"""

import unittest
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from model.fitts_model import (
    dist, w_menor, calc_ID, calc_MT, validar_tarea, FittsModel
)
from model.fitts_web_scripts import JS_TESTER_INSPECTOR, JS_USUARIO_RUNNER, QWEBCHANNEL_JS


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


if __name__ == "__main__":
    unittest.main()

