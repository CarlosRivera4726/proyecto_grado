"""tests/test_fitts_fecha.py — Validación de fechas de registro/evaluación."""

import unittest
from datetime import date, datetime
from unittest.mock import patch, MagicMock

try:
    from PyQt6.QtWebEngineWidgets import QWebEngineView
except ImportError:
    pass
from PyQt6.QtWidgets import QApplication

_app = QApplication.instance() or QApplication([])

from model.fitts_validadores import (
    validar_fecha_registro,
    mensaje_error_fecha,
    sumar_meses,
)


def _hoy():
    return date.today()


class TestSumarMeses(unittest.TestCase):
    def test_mes_normal(self):
        self.assertEqual(sumar_meses(date(2026, 1, 15), 1), date(2026, 2, 15))

    def test_cambio_de_anio(self):
        self.assertEqual(sumar_meses(date(2026, 12, 10), 1), date(2027, 1, 10))

    def test_clamp_fin_de_mes(self):
        self.assertEqual(sumar_meses(date(2026, 1, 31), 1), date(2026, 2, 28))

    def test_febrero_bisiesto(self):
        self.assertEqual(sumar_meses(date(2028, 1, 31), 1), date(2028, 2, 29))

    def test_tipo_invalido(self):
        self.assertIsNone(sumar_meses(None, 1))
        self.assertIsNone(sumar_meses("2026-01-01", 1))


class TestValidarFechaRegistro(unittest.TestCase):
    def test_hoy_valido(self):
        self.assertTrue(validar_fecha_registro(_hoy()))

    def test_limite_superior_fecha_actual_mas_un_mes(self):
        limite = sumar_meses(_hoy(), 1)
        self.assertTrue(validar_fecha_registro(limite))
        self.assertFalse(validar_fecha_registro(sumar_meses(limite, 1)))

    def test_anio_menor_o_igual_al_actual_menos_dos(self):
        base = _hoy().year - 2
        self.assertFalse(validar_fecha_registro(date(base, 6, 15)))
        self.assertTrue(validar_fecha_registro(date(base + 1, 1, 1)))

    def test_dia_fuera_de_rango(self):
        self.assertFalse(validar_fecha_registro("2026-01-00"))
        self.assertFalse(validar_fecha_registro("2026-01-32"))

    def test_mes_fuera_de_rango(self):
        self.assertFalse(validar_fecha_registro("2026-00-10"))
        self.assertFalse(validar_fecha_registro("2026-13-10"))

    def test_fecha_calendario_inexistente(self):
        self.assertFalse(validar_fecha_registro("2026-02-31"))
        self.assertFalse(validar_fecha_registro("2026-04-31"))

    def test_sobra_limite_superior(self):
        futuro = sumar_meses(_hoy(), 2)
        self.assertFalse(validar_fecha_registro(futuro))

    def test_strings(self):
        iso = _hoy().strftime("%Y-%m-%d")
        dmy = _hoy().strftime("%d/%m/%Y")
        self.assertTrue(validar_fecha_registro(iso))
        self.assertTrue(validar_fecha_registro(dmy))
        self.assertFalse(validar_fecha_registro(""))
        self.assertFalse(validar_fecha_registro("no-es-fecha"))
        self.assertFalse(validar_fecha_registro(None))

    def test_datetime_aceptado(self):
        self.assertTrue(validar_fecha_registro(datetime.now()))


class TestMensajeErrorFecha(unittest.TestCase):
    def test_mensaje_explica_rango(self):
        msg = mensaje_error_fecha()
        self.assertIn("1 y 31", msg)
        self.assertIn("1 y 12", msg)
        self.assertIn("año actual menos 2", msg)
        self.assertIn("un mes", msg)


class TestLoginDialogValidaFecha(unittest.TestCase):
    def setUp(self):
        from PyQt6.QtCore import QDate
        from view.fitts_login_view import LoginDialog
        self.dlg = LoginDialog()
        self.dlg.inp_nombre.setText("Ana")
        self.dlg.inp_apellido.setText("Pérez")
        self._hoy_qdate = QDate.currentDate()

    def tearDown(self):
        self.dlg.close()
        self.dlg.deleteLater()

    def _probar_fecha(self, dq, esperado_aceptado):
        self.dlg.inp_fecha.setDate(dq)
        with patch.object(self.dlg, "accept") as mock_accept, patch(
            "view.fitts_login_view.fitts_toast"
        ):
            self.dlg._aceptar()
        self.assertEqual(mock_accept.call_count, 1 if esperado_aceptado else 0)

    def test_fecha_futura_lejana_rechazada(self):
        # Rango ampliado a propósito: así el campo puede tomar la fecha y
        # _aceptar debe rechazarla (los límites del widget la recortan).
        self.dlg.inp_fecha.setMinimumDate(self._hoy_qdate.addYears(-20))
        self.dlg.inp_fecha.setMaximumDate(self._hoy_qdate.addYears(20))
        lejana = self._hoy_qdate.addYears(4)
        self._probar_fecha(lejana, False)

    def test_anio_demasiado_viejo_rechazado(self):
        self.dlg.inp_fecha.setMinimumDate(self._hoy_qdate.addYears(-20))
        self.dlg.inp_fecha.setMaximumDate(self._hoy_qdate.addYears(20))
        vieja = self._hoy_qdate.addYears(-5)
        self._probar_fecha(vieja, False)

    def test_fecha_hoy_aceptada(self):
        self._probar_fecha(self._hoy_qdate, True)

    def test_fuera_de_rango_queda_recortada_por_el_widget(self):
        # Sin ampliar el rango, el QDateEdit recorta la fecha al límite y no
        # se puede registrar una fecha absurda.
        self.dlg.inp_fecha.setDate(self._hoy_qdate.addYears(4))
        valor = self.dlg.inp_fecha.date()
        self.assertLessEqual(
            valor,
            self.dlg.inp_fecha.maximumDate(),
        )


class TestDialogoDatosPruebaValidaFecha(unittest.TestCase):
    def setUp(self):
        from view.fitts_login_view import DialogoDatosAdicionales
        self.dlg = DialogoDatosAdicionales()
        self.dlg.inp_sitio.setText("https://ejemplo.com")
        self._hoy_qdate = self.dlg.date_eval.date()

    def tearDown(self):
        self.dlg.close()
        self.dlg.deleteLater()

    def _probar_fecha(self, dq, esperado_aceptado):
        self.dlg.date_eval.setDate(dq)
        with patch.object(self.dlg, "accept") as mock_accept, patch(
            "view.fitts_login_view.fitts_toast"
        ):
            self.dlg._validar()
        self.assertEqual(mock_accept.call_count, 1 if esperado_aceptado else 0)

    def test_fecha_futura_rechazada(self):
        self.dlg.date_eval.setMinimumDate(self._hoy_qdate.addYears(-20))
        self.dlg.date_eval.setMaximumDate(self._hoy_qdate.addYears(20))
        self._probar_fecha(self._hoy_qdate.addYears(3), False)

    def test_fecha_actual_aceptada(self):
        self._probar_fecha(self._hoy_qdate, True)


if __name__ == "__main__":
    unittest.main()