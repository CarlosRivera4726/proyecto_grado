"""
tests/test_fitts_auth_tester.py — Pruebas unitarias para autenticación y roles de Testers
========================================================================================
Valida:
- Asignación automática de rol 'super_tester' al primer tester registrado.
- Registro de testers normales con rol 'tester'.
- Cifrado seguro y verificación de contraseñas con salt (PBKDF2).
- Autenticación exitosa y rechazo con credenciales erróneas.
- Promoción / degradación de roles y protección del último Super Tester.
- Inicialización de DialogoLoginTester en modo primer super tester vs login estándar.
"""

import unittest
from unittest.mock import patch, MagicMock
from bson import ObjectId

import db.fitts_db as fitts_db


class TestFittsAuthTester(unittest.TestCase):
    def setUp(self):
        # Base de datos simulada en memoria para aislamiento completo de pruebas
        self.mock_testers = []

        self.mock_db = MagicMock()
        self.mock_db.testers.count_documents.side_effect = lambda filtro: len(
            [t for t in self.mock_testers if all(t.get(k) == v for k, v in filtro.items())]
        )

        def mock_insert_one(doc):
            doc_copy = dict(doc)
            if "_id" not in doc_copy:
                doc_copy["_id"] = ObjectId()
            self.mock_testers.append(doc_copy)
            res = MagicMock()
            res.inserted_id = doc_copy["_id"]
            return res

        def mock_find_one(filtro):
            for t in self.mock_testers:
                if "$or" in filtro:
                    for cond in filtro["$or"]:
                        if all(t.get(k) == v for k, v in cond.items()):
                            return dict(t)
                elif all(t.get(k) == v for k, v in filtro.items()):
                    return dict(t)
            return None

        def mock_update_one(filtro, update):
            for t in self.mock_testers:
                match = False
                if "$or" in filtro:
                    for cond in filtro["$or"]:
                        if all(t.get(k) == v for k, v in cond.items()):
                            match = True; break
                elif all(t.get(k) == v for k, v in filtro.items()):
                    match = True

                if match:
                    if "$set" in update:
                        t.update(update["$set"])
                    res = MagicMock()
                    res.modified_count = 1
                    return res
            res = MagicMock()
            res.modified_count = 0
            return res

        def mock_delete_one(filtro):
            for i, t in enumerate(self.mock_testers):
                match = False
                if "$or" in filtro:
                    for cond in filtro["$or"]:
                        if all(t.get(k) == v for k, v in cond.items()):
                            match = True; break
                elif all(t.get(k) == v for k, v in filtro.items()):
                    match = True

                if match:
                    self.mock_testers.pop(i)
                    res = MagicMock()
                    res.deleted_count = 1
                    return res
            res = MagicMock()
            res.deleted_count = 0
            return res

        def mock_find(filtro=None, proj=None):
            cursor = MagicMock()
            cursor.sort.return_value = self.mock_testers
            cursor.__iter__.side_effect = lambda: iter(self.mock_testers)
            return cursor

        self.mock_db.testers.insert_one.side_effect = mock_insert_one
        self.mock_db.testers.find_one.side_effect = mock_find_one
        self.mock_db.testers.update_one.side_effect = mock_update_one
        self.mock_db.testers.delete_one.side_effect = mock_delete_one
        self.mock_db.testers.find.side_effect = mock_find

        self.patch_conectar = patch("db.fitts_db.conectar", return_value=self.mock_db)
        self.patch_conectar.start()
        self.addCleanup(self.patch_conectar.stop)

    def test_primer_tester_es_super_tester_automaticamente(self):
        """Si la BD no tiene testers, el primero DEBE asumir rol de super_tester."""
        doc = fitts_db.registrar_tester(
            usuario="carlos",
            contrasena="12345",
            nombre="Carlos Rivera",
            correo="carlos@unimayor.edu.co"
        )
        self.assertEqual(doc["rol"], "super_tester")
        self.assertEqual(doc["usuario"], "carlos")
        self.assertNotIn("password_hash", doc)
        self.assertNotIn("salt", doc)

        # En la base de datos se guardó el hash y salt
        raw = self.mock_testers[0]
        self.assertIn("password_hash", raw)
        self.assertIn("salt", raw)
        self.assertEqual(raw["rol"], "super_tester")

    def test_segundo_tester_recibe_rol_tester(self):
        """Los siguientes registros no son super_tester a menos que se especifique."""
        fitts_db.registrar_tester("admin", "adminpass", "Admin", "admin@fitts.com")

        # Segundo registro sin rol explícito
        t2 = fitts_db.registrar_tester("tester2", "pass2", "Segundo Tester", "t2@fitts.com")
        self.assertEqual(t2["rol"], "tester")

    def test_autenticacion_correcta_e_incorrecta(self):
        """Verifica que autenticar_tester valide correctamente la clave y rechace incorrectas."""
        fitts_db.registrar_tester("superman", "krypton123", "Clark Kent", "clark@dailyplanet.com")

        # Login correcto por usuario
        auth_user = fitts_db.autenticar_tester("superman", "krypton123")
        self.assertIsNotNone(auth_user)
        self.assertEqual(auth_user["usuario"], "superman")
        self.assertEqual(auth_user["rol"], "super_tester")

        # Login correcto por correo
        auth_email = fitts_db.autenticar_tester("clark@dailyplanet.com", "krypton123")
        self.assertIsNotNone(auth_email)

        # Clave errónea
        auth_fail = fitts_db.autenticar_tester("superman", "clave_falsa")
        self.assertIsNone(auth_fail)

        # Usuario inexistente
        auth_inexistente = fitts_db.autenticar_tester("batman", "krypton123")
        self.assertIsNone(auth_inexistente)

    def test_actualizar_rol_y_proteger_ultimo_super_tester(self):
        """Verifica asignación de roles y que no se pueda degradar al único Super Tester."""
        fitts_db.registrar_tester("admin_unico", "pass123", "Admin", "admin@unico.com")
        fitts_db.registrar_tester("tester_normal", "pass456", "Normal", "tester@normal.com")

        # Promover tester normal a super_tester
        fitts_db.actualizar_rol_tester("tester_normal", "super_tester")
        t_actualizado = [t for t in self.mock_testers if t["usuario"] == "tester_normal"][0]
        self.assertEqual(t_actualizado["rol"], "super_tester")

        # Ahora que hay 2 super_testers, se puede degradar a uno
        fitts_db.actualizar_rol_tester("tester_normal", "tester")
        self.assertEqual(t_actualizado["rol"], "tester")

        # Intentar degradar al único super_tester restante debe lanzar ValueError
        with self.assertRaises(ValueError):
            fitts_db.actualizar_rol_tester("admin_unico", "tester")

    def test_eliminar_tester_y_proteger_ultimo_super_tester(self):
        """No se debe permitir eliminar al único Super Tester."""
        fitts_db.registrar_tester("admin_solitario", "pass123", "Admin", "admin@solitario.com")

        with self.assertRaises(ValueError):
            fitts_db.eliminar_tester("admin_solitario")

        # Si creamos otro super_tester, sí se puede eliminar el primero
        fitts_db.registrar_tester("admin2", "pass456", "Admin 2", "admin2@fitts.com", rol="super_tester")
        resultado = fitts_db.eliminar_tester("admin_solitario")
        self.assertTrue(resultado)

    def test_dialogo_inicio_opcional_al_arrancar_y_permite_cancelar_sin_salir(self):
        """El diálogo de inicio ya NO es obligatorio al arrancar para ningún tester,
        y si se abre voluntariamente y se cancela, no debe expulsar al inicio."""
        from viewmodel.fitts_web_tester_vm import FittsWebTesterViewModel

        mock_view = MagicMock()
        mock_view.web_view.url.return_value.toString.return_value = "about:blank"
        with patch("viewmodel.fitts_web_tester_vm.QWebChannel"):
            vm = FittsWebTesterViewModel(mock_view)

        with patch.object(vm, "_mostrar_dialogo_inicio") as mock_dialogo, \
             patch.object(vm, "_navegar_a_url") as mock_navegar:

            # Caso 1: Tester arranca -> ya NO se le impone el diálogo obligatorio
            datos_super = {"usuario": "carlos", "rol": "super_tester", "nombre": "Carlos"}
            vm.arrancar(datos_tester=datos_super)

            # No debe forzarse el diálogo de inicio al arrancar
            mock_dialogo.assert_not_called()
            mock_navegar.assert_called_once_with("https://www.google.com")
            mock_view.configurar_sesion_tester.assert_called_with(datos_super)

        # Caso 2: Si abre el diálogo posteriormente y lo cancela, no llama a _volver_al_inicio()
        with patch("view.fitts_login_view.DialogInicioTester") as mock_dlg_cls, \
             patch.object(vm, "_volver_al_inicio") as mock_volver:
            mock_dlg_instance = MagicMock()
            mock_dlg_instance.exec.return_value = 0  # Rejected
            mock_dlg_instance.eleccion = None
            mock_dlg_cls.return_value = mock_dlg_instance

            # Abrir diálogo voluntariamente
            vm._mostrar_dialogo_inicio(forzar_salida_al_cerrar=False)
            mock_volver.assert_not_called()

    def test_instanciar_panel_super_tester_sin_errores(self):
        """Verifica que el panel de administración de Super Tester se instancie y cargue sin KeyError ni fallos de QSS."""
        from PyQt6.QtWidgets import QApplication
        from view.fitts_super_tester_view import DialogoPanelSuperTester

        app = QApplication.instance() or QApplication([])

        fitts_db.registrar_tester("carlos", "admin123", "Carlos Rivera", "carlos@unimayor.edu.co")
        datos_super = {"usuario": "carlos", "rol": "super_tester", "nombre": "Carlos Rivera"}

        with patch("db.fitts_db.listar_conjuntos_resumen", return_value=[]), \
             patch("db.fitts_db.listar_sesiones_resultados", return_value=[]):
            panel = DialogoPanelSuperTester(datos_super)
            panel._aplicar_datos((fitts_db.listar_testers(), [], []))
            self.assertEqual(panel.usuario_actual, "carlos")
            self.assertEqual(panel.tabla_testers.rowCount(), 1)
            panel.close()


if __name__ == "__main__":
    unittest.main()
