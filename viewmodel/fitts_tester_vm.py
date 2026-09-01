"""
viewmodel/fitts_tester_vm.py — ViewModel para el Módulo Tester
==============================================================
Contiene toda la lógica de negocio, control de flujo, cálculo de métricas
y gestión de estado para la definición, edición, exportación y persistencia
de tareas y conjuntos de prueba.
"""

import sys
import os
import json
import base64
from datetime import datetime

from PyQt6.QtCore import (
    QObject, pyqtSignal, QTimer, QRect, QPoint,
    QBuffer, QByteArray, QIODevice
)
from PyQt6.QtWidgets import (
    QApplication, QFileDialog, QDialog, QMessageBox
)
from PyQt6.QtGui import QPixmap

from model.fitts_model import (
    A_CONST, B_CONST, dist, w_menor, calc_ID, calc_MT, validar_tarea
)
from config.theme import qss_btn_activo

try:
    import db.fitts_db as fitts_db
    import view.fitts_login_view as fitts_login_view
    import view.fitts_toast as fitts_toast
    MONGO_OK = True
except ImportError:
    try:
        import db as fitts_db
        import view.fitts_login_view as fitts_login_view
        import view.fitts_toast as fitts_toast
        MONGO_OK = True
    except ImportError:
        MONGO_OK = False


class FittsTesterViewModel(QObject):
    """
    ViewModel del módulo Tester.
    Conecta con la vista FittsTesterView para manipular datos y emitir señales de navegación.
    """
    volver_a_inicio = pyqtSignal()

    def __init__(self, view, model=None):
        super().__init__()
        self.view = view
        self.model = model

        # Estado de la prueba
        self.tareas = []
        self.config_actual = {}
        self._pixmap_activo = None
        self._editando_idx = None
        self.usuario_actual = None
        self.nombre_prueba = ""
        self.mongo_activo = False
        self.conjunto_cargado_id = None
        self.conjunto_cargado_owner = None
        self.conjunto_cargado_nom = ""
        self._mongo_modo = False
        self._pixmaps = {}   # idx -> QPixmap
        self._salida_intencional = False
        self._tarea_editando = None  # (idx, tarea, pixmap) mientras se edita

        # Conectar señales de la vista
        self._conectar_vista()

    def _insertar_pixmap(self, idx, pixmap):
        self._pixmaps = {
            (clave if clave < idx else clave + 1): valor
            for clave, valor in self._pixmaps.items()
        }
        self._pixmaps[idx] = pixmap

    def _extraer_pixmap(self, idx):
        pixmap = self._pixmaps.get(idx)
        self._pixmaps = {
            (clave if clave < idx else clave - 1): valor
            for clave, valor in self._pixmaps.items()
            if clave != idx
        }
        return pixmap

    def _conectar_vista(self):
        if not self.view:
            return

        # Botones de paso 1 y 2
        if hasattr(self.view, "btn_captura"):
            self.view.btn_captura.clicked.connect(self._capturar_pantalla)
        if hasattr(self.view, "btn_cargar"):
            self.view.btn_cargar.clicked.connect(self._cargar_imagen)
        if hasattr(self.view, "btn_obj"):
            self.view.btn_obj.clicked.connect(self._modo_objetivo)
        if hasattr(self.view, "btn_ini"):
            self.view.btn_ini.clicked.connect(self._modo_inicio)

        # Canvas
        if hasattr(self.view, "canvas"):
            self.view.canvas.configuracion_lista.connect(self._on_config_lista)

        # Botones panel derecho
        if hasattr(self.view, "btn_guardar"):
            self.view.btn_guardar.clicked.connect(self._guardar_tarea)
        if hasattr(self.view, "btn_exportar"):
            self.view.btn_exportar.clicked.connect(self._exportar_y_guardar)
        if hasattr(self.view, "btn_ver_resultados"):
            self.view.btn_ver_resultados.clicked.connect(self._abrir_historial_resultados)
        if hasattr(self.view, "btn_volver"):
            self.view.btn_volver.clicked.connect(self._volver_al_inicio)

    def arrancar(self):
        """Flujo inicial: diálogo REGISTRAR / IMPORTAR."""
        self._mostrar_dialogo_inicio()

    # ── Captura y Carga de Imágenes ───────────────────────────
    def _capturar_pantalla(self):
        v = self.view.window() if hasattr(self.view, "window") else self.view
        v.showMinimized()
        QTimer.singleShot(500, self._tomar_captura)

    def _tomar_captura(self):
        px = QApplication.primaryScreen().grabWindow(0)
        px.setDevicePixelRatio(1.0)
        v = self.view.window() if hasattr(self.view, "window") else self.view
        v.showMaximized()
        v.activateWindow()
        if px.isNull():
            fitts_toast.mostrar_toast(
                self.view, "NO SE PUDO TOMAR LA CAPTURA DE PANTALLA", exito=False)
            return
        self._cargar_pixmap(px)

    def _cargar_imagen(self):
        ruta, _ = QFileDialog.getOpenFileName(
            self.view, "Cargar imagen", "",
            "Imágenes (*.png *.jpg *.jpeg *.bmp *.webp)"
        )
        if ruta:
            px = QPixmap(ruta)
            if not px.isNull():
                self._cargar_pixmap(px)

    def _cargar_pixmap(self, pixmap):
        self._restaurar_tarea_editando()
        self._pixmap_activo = pixmap
        self._editando_idx = None
        self.view.canvas.cargar_imagen(pixmap)
        self.view.btn_obj.setEnabled(True)
        self.view.btn_ini.setEnabled(True)
        self.config_actual = {}
        self._resetear_metricas()
        self.view.btn_guardar.setText("＋  Agregar Tarea")
        if hasattr(self.view, "banner_edicion"):
            self.view.banner_edicion.hide()

    # ── Modos Canvas ──────────────────────────────────────────
    def _modo_objetivo(self):
        if not self._pixmap_activo or self._pixmap_activo.isNull():
            fitts_toast.mostrar_toast(
                self.view, "NO HAY UNA IMAGEN CARGADA AÚN", exito=False)
            return
        self.view.canvas.activar_modo_objetivo()
        self._set_btn_activo(self.view.btn_obj, True)
        self._set_btn_activo(self.view.btn_ini, False)

    def _modo_inicio(self):
        if not self._pixmap_activo or self._pixmap_activo.isNull():
            fitts_toast.mostrar_toast(
                self.view, "NO HAY UNA IMAGEN CARGADA AÚN", exito=False)
            return
        self.view.canvas.activar_modo_inicio()
        self._set_btn_activo(self.view.btn_ini, True)
        self._set_btn_activo(self.view.btn_obj, False)

    def _limpiar_anotaciones(self):
        self.view.canvas.limpiar_anotaciones()
        self.config_actual = {}
        self._resetear_metricas()
        self._set_btn_activo(self.view.btn_obj, False)
        self._set_btn_activo(self.view.btn_ini, False)

    def _set_btn_activo(self, btn, activo):
        btn.setStyleSheet(qss_btn_activo(activo))

    # ── Métricas y Anotaciones ────────────────────────────────
    def _on_config_lista(self, cfg):
        self.config_actual = cfg
        self.view.m_A.set(f"{cfg['A']:.1f}")
        self.view.m_Wmen.set(f"{cfg['W']:.1f}")
        self.view.m_ID.set(f"{cfg['ID']:.4f}")
        self.view.m_MT.set(f"{cfg['mt_teorico']:.2f}")
        self._set_btn_activo(self.view.btn_obj, False)
        self._set_btn_activo(self.view.btn_ini, False)

    def _resetear_metricas(self):
        for m in [self.view.m_A, self.view.m_Wmen, self.view.m_ID, self.view.m_MT]:
            m.reset()

    # ── Gestión de Tareas (CRUD) ──────────────────────────────
    def _guardar_tarea(self):
        nombre = self.view.inp_nombre.text().strip()
        if not nombre:
            fitts_toast.mostrar_toast(
                self.view, "POR FAVOR, DEFINE EL NOMBRE DE LA TAREA PARA GUARDAR SUS MÉTRICAS",
                exito=False)
            return
        if not self.config_actual or not self._pixmap_activo or self._pixmap_activo.isNull():
            fitts_toast.mostrar_toast(
                self.view, "POR FAVOR, DEFINE UN OBJETIVO Y POSICIÓN INICIAL PARA GUARDAR",
                exito=False)
            return

        c = self.config_actual
        tarea = {
            "nombre":      nombre,
            "descripcion": "",
            "obj_x":      c["obj_x"], "obj_y":    c["obj_y"],
            "obj_w":      c["obj_w"], "obj_h":    c["obj_h"],
            "obj_cx":     c["obj_cx"],"obj_cy":   c["obj_cy"],
            "ini_x":      c["ini_x"], "ini_y":    c["ini_y"],
            "A":          round(c["A"], 2),
            "W":          round(c["W"], 2),
            "W_rect":     c["W_rect"],
            "angulo_deg": round(c["angulo_deg"], 2),
            "ID":         round(c["ID"], 4),
            "mt_teorico": round(c["mt_teorico"], 2),
        }

        if self._editando_idx is not None:
            idx = self._editando_idx
            self.tareas.insert(idx, tarea)
            self._insertar_pixmap(idx, self._pixmap_activo)
            self._tarea_editando = None
            self._editando_idx = None
            if hasattr(self.view, "banner_edicion"):
                self.view.banner_edicion.hide()
            self.view.btn_guardar.setText("＋  Agregar Tarea")
        else:
            new_idx = len(self.tareas)
            self.tareas.append(tarea)
            self._pixmaps[new_idx] = self._pixmap_activo

        self._refrescar_lista_tareas()
        self.view.inp_nombre.clear()
        self._limpiar_anotaciones()
        fitts_toast.mostrar_toast(self.view, "LA TAREA HA SIDO GUARDADA CON ÉXITO")

    def _restaurar_tarea_editando(self):
        if self._tarea_editando is None:
            return
        idx, tarea, px = self._tarea_editando
        self.tareas.insert(idx, tarea)
        self._insertar_pixmap(idx, px)
        self._tarea_editando = None
        self._editando_idx = None
        if hasattr(self.view, "banner_edicion"):
            self.view.banner_edicion.hide()
        self.view.btn_guardar.setText("＋  Agregar Tarea")
        self._refrescar_lista_tareas()

    def _editar_tarea(self, idx):
        if idx < 0 or idx >= len(self.tareas):
            return
        t = self.tareas[idx]
        px = self._pixmaps.get(idx)
        if px is None or px.isNull():
            fitts_toast.mostrar_toast(
                self.view, "ESTA TAREA NO TIENE IMAGEN CARGADA EN MEMORIA", exito=False)
            return
        if self._tarea_editando is not None:
            self._restaurar_tarea_editando()
        px.setDevicePixelRatio(1.0)

        # Sacar tarea de la lista mientras se edita
        self.tareas.pop(idx)
        px = self._extraer_pixmap(idx)
        self._tarea_editando = (idx, dict(t), px)
        self._refrescar_lista_tareas()

        self._editando_idx = idx
        self._pixmap_activo = px
        self.view.canvas.cargar_imagen(
            px,
            rect_obj=QRect(t["obj_x"], t["obj_y"], t["obj_w"], t["obj_h"]),
            punto_ini=QPoint(t["ini_x"], t["ini_y"]),
        )
        self.view.btn_obj.setEnabled(True)
        self.view.btn_ini.setEnabled(True)
        self.view.banner_edicion.setText(f"✎  Editando: «{t['nombre']}»")
        self.view.banner_edicion.show()
        self.view.btn_guardar.setText("💾  Guardar Cambios")
        self.view.inp_nombre.setText(t["nombre"])
        self.view.canvas._emitir_si_lista()

    def _eliminar_tarea(self, idx):
        if idx < 0 or idx >= len(self.tareas):
            return
        dlg = fitts_login_view.DialogoConfirmarEliminar(self.tareas[idx]["nombre"], self.view)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        self.tareas.pop(idx)
        self._extraer_pixmap(idx)
        fitts_toast.mostrar_toast(self.view, "LA TAREA HA SIDO ELIMINADA CON ÉXITO")
        self._refrescar_lista_tareas()
        if self._editando_idx == idx:
            self._editando_idx = None
            self._tarea_editando = None
            if hasattr(self.view, "banner_edicion"):
                self.view.banner_edicion.hide()
            self.view.btn_guardar.setText("＋  Agregar Tarea")

    def _refrescar_lista_tareas(self):
        self.view.renderizar_lista_tareas(
            self.tareas,
            on_editar=self._editar_tarea,
            on_eliminar=self._eliminar_tarea
        )

    # ── Exportar e Importar JSON ──────────────────────────────
    def _exportar_json(self):
        if not self.tareas:
            return False
        self._restaurar_tarea_editando()
        ruta, _ = QFileDialog.getSaveFileName(
            self.view, "Guardar JSON", "tareas_fitts.json", "JSON (*.json)"
        )
        if not ruta:
            return False
        try:
            dir_j = os.path.dirname(ruta)
            guardadas = 0
            tareas_export = []
            for i, t in enumerate(self.tareas):
                tc = dict(t)
                img_n = f"captura_{i+1:02d}_{tc['nombre'][:20].replace(' ','_')}.png"
                img_p = os.path.join(dir_j, img_n)
                px = self._pixmaps.get(i)
                if px and not px.isNull():
                    px.save(img_p, "PNG")
                    guardadas += 1
                tc["imagen"] = img_n
                tc.pop("imagen_b64", None)
                tareas_export.append(tc)

            with open(ruta, "w", encoding="utf-8") as f:
                json.dump({
                    "version":         "3.0",
                    "creado":          datetime.now().isoformat(),
                    "constantes":      {"a": A_CONST, "b": B_CONST},
                    "modelo_W":        "smaller_of",
                    "nombre_conjunto": self.nombre_prueba,
                    "tareas":          tareas_export,
                }, f, ensure_ascii=False, indent=2)

            fitts_toast.mostrar_toast(
                self.view,
                f"JSON EXPORTADO CORRECTAMENTE\n{os.path.basename(ruta)}\n"
                f"Imágenes exportadas: {guardadas}")
            return True
        except Exception as ex:
            fitts_toast.mostrar_toast(
                self.view, f"ERROR AL EXPORTAR:\n{ex}", exito=False)
            return False

    def _exportar_y_guardar(self):
        if not self.tareas or not self._pixmap_activo or self._pixmap_activo.isNull():
            fitts_toast.mostrar_toast(
                self.view, "PRIMERO CAPTURE O SUBA UNA IMAGEN Y DEFINA LAS TAREAS", exito=False)
            return
        self._restaurar_tarea_editando()
        if not self._exportar_json():
            return
        if not self.mongo_activo and MONGO_OK:
            self._iniciar_sesion()
        if self.mongo_activo:
            self._guardar_mongodb()

    def _importar_json(self):
        ruta, _ = QFileDialog.getOpenFileName(
            self.view, "Importar conjunto JSON", "", "JSON (*.json)"
        )
        if not ruta:
            return False
        try:
            with open(ruta, "r", encoding="utf-8") as f:
                datos = json.load(f)
        except Exception:
            fitts_toast.mostrar_toast(
                self.view, "IMPORTE UN JSON QUE NO ESTE VACIO O CORRUPTO", exito=False)
            return False

        tareas_raw = datos.get("tareas", [])
        if not tareas_raw:
            fitts_toast.mostrar_toast(
                self.view, "IMPORTE UN JSON QUE NO ESTE VACIO O CORRUPTO", exito=False)
            return False

        self._restaurar_tarea_editando()
        dir_json = os.path.dirname(ruta)
        self.tareas.clear()
        self._pixmaps.clear()

        try:
            for i, t in enumerate(tareas_raw):
                self.tareas.append(t)
                px = QPixmap()
                b64 = t.get("imagen_b64")
                if b64:
                    px.loadFromData(base64.b64decode(b64))
                if px.isNull():
                    img_rel = t.get("imagen", "")
                    if img_rel:
                        px = QPixmap(os.path.join(dir_json, img_rel))
                if not px.isNull():
                    self._pixmaps[i] = px

            self._refrescar_lista_tareas()

            nombre_imp = datos.get("nombre_conjunto") or \
                os.path.splitext(os.path.basename(ruta))[0]
            self.nombre_prueba = nombre_imp
            self.usuario_actual = nombre_imp

            if 0 in self._pixmaps:
                self._pixmap_activo = self._pixmaps[0]
                self.view.canvas.cargar_imagen(self._pixmaps[0])
                self.view.btn_obj.setEnabled(True)
                self.view.btn_ini.setEnabled(True)

            fitts_toast.mostrar_toast(
                self.view,
                f"SE IMPORTARON {len(self.tareas)} TAREA(S) DESDE EL JSON")
            return True
        except Exception as ex:
            fitts_toast.mostrar_toast(
                self.view, f"ERROR AL IMPORTAR:\n{ex}", exito=False)
            return False

    # ── Diálogos de Inicio del Tester ─────────────────────────
    def _mostrar_dialogo_inicio(self):
        if not hasattr(fitts_login_view, "DialogInicioTester"):
            self._iniciar_sesion()
            return

        while True:
            dlg = fitts_login_view.DialogInicioTester(self.view)
            resultado = dlg.exec()
            if resultado == QDialog.DialogCode.Rejected or dlg.eleccion is None:
                self._volver_al_inicio()
                return
            if dlg.eleccion == "importar":
                if self._importar_json():
                    break
                continue
            if not self._flujo_registrar_prueba():
                return
            break

        self._iniciar_sesion()

    def _flujo_registrar_prueba(self):
        dlg = fitts_login_view.DialogoRegistrarPrueba(self.view)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            self._volver_al_inicio()
            return False
        self.nombre_prueba = dlg.nombre
        self.usuario_actual = dlg.nombre
        fitts_toast.mostrar_toast(
            self.view,
            "SIGA LOS PASOS DE LA PARTE SUPERIOR,\n"
            "PARA PODER GUARDAR LAS MÉTRICAS DE CADA TAREA")
        return True

    # ── MongoDB ───────────────────────────────────────────────
    def _iniciar_sesion(self):
        if not MONGO_OK:
            return
        try:
            fitts_db.conectar()
            self.mongo_activo = True
        except Exception as ex:
            fitts_toast.mostrar_toast(
                self.view, f"NO SE PUDO CONECTAR A MONGODB:\n{ex} — MODO LOCAL ACTIVADO",
                exito=False)

    def _guardar_mongodb(self):
        if not self.tareas or not self.mongo_activo:
            return
        nombre_conjunto = self.conjunto_cargado_nom if self._mongo_modo \
            else (self.nombre_prueba or "Conjunto sin nombre")
        tareas_mongo = []
        sin_imagen = []
        for i, t in enumerate(self.tareas):
            tc = dict(t)
            tc.pop("imagen", None)
            px = self._pixmaps.get(i)
            if px and not px.isNull():
                ba = QByteArray()
                buf = QBuffer(ba)
                buf.open(QIODevice.OpenModeFlag.WriteOnly)
                px.save(buf, "PNG")
                buf.close()
                tc["imagen_b64"] = base64.b64encode(ba.data()).decode()
            else:
                sin_imagen.append(tc.get("nombre", "?"))
            tareas_mongo.append(tc)

        if sin_imagen:
            fitts_toast.mostrar_toast(
                self.view,
                "TAREAS SIN IMAGEN:\n" + ", ".join(sin_imagen),
                exito=False)
        try:
            cid = self.conjunto_cargado_id if self._mongo_modo else None
            fitts_db.guardar_conjunto(nombre_conjunto, tareas_mongo, nombre_conjunto, cid)
            self.usuario_actual = nombre_conjunto
            self.nombre_prueba = nombre_conjunto
            self.conjunto_cargado_nom = nombre_conjunto
            if self._mongo_modo:
                self._actualizar_banner_conjunto()

            dlg = fitts_login_view.DialogoRegistroExitoso(self.view)
            dlg.exec()
            if hasattr(self.view, "_volver_al_inicio"):
                self.view._volver_al_inicio()
            elif hasattr(self.view.window(), "_volver_al_inicio") and callable(self.view.window()._volver_al_inicio):
                self.view.window()._volver_al_inicio()
            else:
                self._volver_al_inicio()
        except Exception as ex:
            fitts_toast.mostrar_toast(
                self.view, f"NO SE PUDO GUARDAR EN MONGODB:\n{ex}", exito=False)


    def _limpiar_datos(self):
        self._tarea_editando = None
        self._editando_idx = None
        if hasattr(self.view, "banner_edicion") and self.view.banner_edicion is not None:
            self.view.banner_edicion.hide()
        self.view.btn_guardar.setText("＋  Agregar Tarea")
        self.tareas = []
        self._refrescar_lista_tareas()
        self._mongo_modo = False
        self.conjunto_cargado_id = None
        self.conjunto_cargado_owner = None
        self.conjunto_cargado_nom = ""
        self._pixmaps = {}
        if hasattr(self.view, "banner_conjunto"):
            self.view.banner_conjunto.hide()

    def _actualizar_banner_conjunto(self):
        if not hasattr(self.view, "banner_conjunto"):
            return
        es_dueno = (self.usuario_actual == self.conjunto_cargado_owner)
        permiso = "Propietario" if es_dueno else f"Solo lectura/edición — Propietario: {self.conjunto_cargado_owner}"
        self.view.banner_conjunto.setText(
            f"✏  Editando conjunto: «{self.conjunto_cargado_nom}»\n{permiso}"
        )
        self.view.banner_conjunto.show()
        QTimer.singleShot(4000, self.view.banner_conjunto.hide)

    def _abrir_historial_resultados(self):
        if not MONGO_OK:
            fitts_toast.mostrar_toast(
                self.view, "MONGODB NO ESTÁ DISPONIBLE EN ESTE ENTORNO", exito=False)
            return

        try:
            if not self.mongo_activo:
                self._iniciar_sesion()

            sesiones = fitts_db.listar_sesiones_resultados()
            if not sesiones:
                fitts_toast.mostrar_toast(
                    self.view, "NO SE ENCONTRARON PRUEBAS DE USUARIOS EN MONGODB")
                return

            dlg = fitts_login_view.DialogoHistorialPruebasTester(sesiones, parent=self.view)
            dlg.exec()
        except Exception as ex:
            fitts_toast.mostrar_toast(
                self.view, f"ERROR AL CONSULTAR HISTORIAL EN MONGODB:\n{ex}", exito=False)

    def _volver_al_inicio(self):
        self._salida_intencional = True
        self.volver_a_inicio.emit()
