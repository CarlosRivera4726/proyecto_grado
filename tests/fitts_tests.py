"""
tests/fitts_tests.py — Tests unitarios del modelo matemático
=============================================================
Ejecutar desde la raíz del proyecto:
    python -m pytest tests/
  o bien:
    python tests/fitts_tests.py
"""
import sys, os, unittest, math

# Garantiza que la raíz del proyecto esté en el path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from model import A_CONST, B_CONST, dist, w_proyectado, calc_ID, calc_MT, validar_tarea


class TestDist(unittest.TestCase):
    def test_pitagoras(self):
        self.assertAlmostEqual(dist(0, 0, 3, 4), 5.0)

    def test_mismo_punto(self):
        self.assertEqual(dist(5, 5, 5, 5), 0.0)

    def test_negativo(self):
        self.assertAlmostEqual(dist(-1, -1, 2, 3), 5.0)


class TestCalcID(unittest.TestCase):
    def test_w_cero(self):
        self.assertEqual(calc_ID(100, 0), 0.0)

    def test_a_igual_w(self):
        self.assertAlmostEqual(calc_ID(100, 100), 1.0)

    def test_incremento_dificultad(self):
        self.assertGreater(calc_ID(200, 10), calc_ID(100, 50))

    def test_w_negativo(self):
        self.assertEqual(calc_ID(100, -5), 0.0)


class TestCalcMT(unittest.TestCase):
    def test_proporcional_a_id(self):
        id1 = calc_ID(100, 50)
        id2 = calc_ID(200, 10)
        self.assertAlmostEqual(calc_MT(100, 50), A_CONST + B_CONST * id1)
        self.assertAlmostEqual(calc_MT(200, 10), A_CONST + B_CONST * id2)

    def test_constante_a(self):
        self.assertEqual(A_CONST, 0)

    def test_constante_b(self):
        self.assertEqual(B_CONST, 237)


class TestWProyectado(unittest.TestCase):
    def test_movimiento_horizontal(self):
        W = w_proyectado(40, 20, 0, 50, 100, 50)
        self.assertAlmostEqual(W, 40.0)

    def test_movimiento_vertical(self):
        W = w_proyectado(40, 20, 50, 0, 50, 100)
        self.assertAlmostEqual(W, 20.0)

    def test_distancia_cero(self):
        W = w_proyectado(40, 20, 50, 50, 50, 50)
        self.assertEqual(W, 40)

    def test_diagonal_45(self):
        W = w_proyectado(40, 40, 0, 0, 100, 100)
        esperado = 40 * abs(math.cos(math.radians(45))) + 40 * abs(math.sin(math.radians(45)))
        self.assertAlmostEqual(W, esperado, places=5)


class TestValidarTarea(unittest.TestCase):
    def _tarea_completa(self):
        return {
            "nombre": "Test", "descripcion": "desc",
            "obj_x": 10, "obj_y": 10, "obj_w": 40, "obj_h": 20,
            "ini_x": 0,  "ini_y": 0,
            "A": 100.0,  "W": 40.0, "ID": 1.32, "mt_teorico": 313.0,
        }

    def test_tarea_valida(self):
        self.assertEqual(validar_tarea(self._tarea_completa()), [])

    def test_faltan_campos(self):
        t = self._tarea_completa()
        del t["descripcion"]; del t["obj_w"]
        faltantes = validar_tarea(t)
        self.assertIn("descripcion", faltantes)
        self.assertIn("obj_w",       faltantes)

    def test_tarea_vacia(self):
        self.assertGreater(len(validar_tarea({})), 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
