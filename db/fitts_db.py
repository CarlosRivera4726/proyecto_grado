import os
import io
import base64
import hashlib
import secrets
from pymongo import MongoClient, DESCENDING, IndexModel, ASCENDING
from datetime import datetime, timedelta, timezone
from bson import ObjectId, Binary

try:
    from config import MONGO_URI, DB_NAME
except ImportError:
    MONGO_URI = ""
    DB_NAME   = "fitts_lab"

from model import validar_tarea

_client = None
_db     = None


def conectar():
    global _client, _db
    if not MONGO_URI:
        raise ConnectionError("Credenciales de MongoDB no configuradas en .env o variables de entorno")
    if _db is None:
        _client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=5000)
        _client.admin.command("ping")
        _db = _client[DB_NAME]
        _crear_indices(_db)
    return _db


def _crear_indices(db):
    db.conjuntos_prueba.create_indexes([
        IndexModel([("creado_en",  DESCENDING)]),
        IndexModel([("creado_por", ASCENDING)]),
    ])
    db.resultados.create_indexes([
        IndexModel([("conjunto_id", ASCENDING)]),
        IndexModel([("usuario",     ASCENDING)]),
        IndexModel([("fecha",       DESCENDING)]),
    ])
    db.usuarios.create_indexes([
        IndexModel([("nombre", ASCENDING)], unique=True),
    ])
    db.testers.create_indexes([
        IndexModel([("usuario", ASCENDING)], unique=True),
        IndexModel([("correo", ASCENDING)], sparse=True),
        IndexModel([("rol", ASCENDING)]),
    ])
    db.paginas_objetivo.create_indexes([
        IndexModel([("url_principal", ASCENDING)], unique=True),
        IndexModel([("paginas.url_objetivo", ASCENDING)]),
    ])


def _generar_hash_password(contrasena: str, salt: str = None) -> tuple:
    if not salt:
        salt = secrets.token_hex(16)
    hash_obj = hashlib.pbkdf2_hmac(
        'sha256',
        contrasena.encode('utf-8'),
        salt.encode('utf-8'),
        100000
    )
    return hash_obj.hex(), salt


def _verificar_password(contrasena: str, salt: str, hash_esperado: str) -> bool:
    hash_calculado, _ = _generar_hash_password(contrasena, salt)
    return secrets.compare_digest(hash_calculado, hash_esperado)


def contar_testers() -> int:
    db = conectar()
    return db.testers.count_documents({})


def registrar_tester(usuario: str, contrasena: str, nombre: str = "",
                     correo: str = "", rol: str = None,
                     creado_por: str = "sistema") -> dict:
    usuario = usuario.strip().lower()
    if not usuario:
        raise ValueError("El nombre de usuario es obligatorio.")
    if len(usuario) < 3:
        raise ValueError("El nombre de usuario debe tener al menos 3 caracteres.")
    if not contrasena or len(contrasena) < 4:
        raise ValueError("La contraseña debe tener al menos 4 caracteres.")

    correo_limpio = (correo or "").strip().lower()
    if not correo_limpio:
        raise ValueError("El correo electrónico es obligatorio.")
    if " " in correo_limpio or "@" not in correo_limpio or correo_limpio.count("@") != 1:
        raise ValueError("El correo electrónico debe contener el carácter @ sin espacios.")

    db = conectar()
    total_previo = db.testers.count_documents({})

    # El primer tester registrado siempre es super_tester
    if total_previo == 0:
        rol_final = "super_tester"
    else:
        rol_final = rol if rol in ("super_tester", "tester") else "tester"

    if db.testers.find_one({"usuario": usuario}):
        raise ValueError(f"El usuario '{usuario}' ya se encuentra registrado.")

    if db.testers.find_one({"correo": correo_limpio}):
        raise ValueError(f"El correo '{correo_limpio}' ya está registrado.")

    hash_pw, salt = _generar_hash_password(contrasena)
    ahora = datetime.now(timezone.utc)

    doc = {
        "usuario": usuario,
        "nombre": nombre.strip() or usuario,
        "correo": correo_limpio,
        "password_hash": hash_pw,
        "salt": salt,
        "rol": rol_final,
        "creado_en": ahora,
        "creado_por": creado_por,
        "activo": True,
        "ultimo_acceso": ahora,
    }
    resultado = db.testers.insert_one(doc)
    doc["_id"] = resultado.inserted_id
    doc.pop("password_hash", None)
    doc.pop("salt", None)
    return doc


def autenticar_tester(usuario_o_correo: str, contrasena: str) -> dict | None:
    identificador = usuario_o_correo.strip().lower()
    if not identificador or not contrasena:
        return None

    db = conectar()
    doc = db.testers.find_one({
        "$or": [
            {"usuario": identificador},
            {"correo": identificador}
        ]
    })
    if not doc:
        return None

    if not doc.get("activo", True):
        raise ValueError("Esta cuenta de tester está inactiva. Contacta al Super Tester.")

    if not _verificar_password(contrasena, doc.get("salt", ""), doc.get("password_hash", "")):
        return None

    ahora = datetime.now(timezone.utc)
    db.testers.update_one({"_id": doc["_id"]}, {"$set": {"ultimo_acceso": ahora}})
    doc["ultimo_acceso"] = ahora
    doc.pop("password_hash", None)
    doc.pop("salt", None)
    return doc


def listar_testers() -> list:
    db = conectar()
    return list(db.testers.find({}, {"password_hash": 0, "salt": 0}).sort("creado_en", ASCENDING))


def actualizar_rol_tester(usuario_o_id: str, nuevo_rol: str) -> bool:
    if nuevo_rol not in ("super_tester", "tester"):
        raise ValueError("Rol inválido. Debe ser 'super_tester' o 'tester'.")

    db = conectar()
    filtro = {"usuario": str(usuario_o_id).strip().lower()}
    if ObjectId.is_valid(str(usuario_o_id)):
        filtro = {"$or": [{"_id": ObjectId(str(usuario_o_id))}, {"usuario": str(usuario_o_id).strip().lower()}]}

    # Evitar despojar de rol al único super_tester
    if nuevo_rol != "super_tester":
        tester_actual = db.testers.find_one(filtro)
        if tester_actual and tester_actual.get("rol") == "super_tester":
            total_supers = db.testers.count_documents({"rol": "super_tester"})
            if total_supers <= 1:
                raise ValueError("No se puede revocar el rol al único Super Tester del sistema.")

    res = db.testers.update_one(filtro, {"$set": {"rol": nuevo_rol}})
    return res.modified_count > 0


def eliminar_tester(usuario_o_id: str) -> bool:
    db = conectar()
    filtro = {"usuario": str(usuario_o_id).strip().lower()}
    if ObjectId.is_valid(str(usuario_o_id)):
        filtro = {"$or": [{"_id": ObjectId(str(usuario_o_id))}, {"usuario": str(usuario_o_id).strip().lower()}]}

    tester_actual = db.testers.find_one(filtro)
    if tester_actual and tester_actual.get("rol") == "super_tester":
        total_supers = db.testers.count_documents({"rol": "super_tester"})
        if total_supers <= 1:
            raise ValueError("No se puede eliminar el único Super Tester del sistema.")

    res = db.testers.delete_one(filtro)
    return res.deleted_count > 0


def listar_conjuntos_resumen() -> list:
    db = conectar()
    # Proyección en servidor: evita transferir el array completo de tareas.
    cursor = db.conjuntos_prueba.aggregate([
        {"$project": {
            "nombre": 1,
            "creado_por": 1,
            "creado_en": 1,
            "num_tareas": {"$size": {"$ifNull": ["$tareas", []]}},
        }},
        {"$sort": {"creado_en": -1}},
    ])
    resumen = []
    for c in cursor:
        resumen.append({
            "_id": str(c.get("_id")),
            "nombre": c.get("nombre", "Sin nombre"),
            "creado_por": c.get("creado_por", "—"),
            "creado_en": c.get("creado_en"),
            "num_tareas": c.get("num_tareas", 0),
            "tareas": []
        })
    return resumen


def login_usuario(datos: dict) -> dict:
    edad = datos.get("edad")
    if edad is not None:
        try:
            if float(edad) < 3:
                raise ValueError("La edad del usuario debe ser de mínimo 3 años.")
        except (TypeError, ValueError) as exc:
            if "mínimo de 3" in str(exc):
                raise
            raise ValueError("La edad del usuario debe ser de mínimo 3 años.")

    db = conectar()
    ahora = datetime.now(timezone.utc)
    nombre = datos.get("nombre", "")

    update_data = {k: v for k, v in datos.items() if k != "nombre"}
    update_data["ultimo_acceso"] = ahora
    
    return db.usuarios.find_one_and_update(
        {"nombre": nombre},
        {
            "$set":         update_data,
            "$setOnInsert": {"creado_en":     ahora},
        },
        upsert=True,
        return_document=True,
    )


def guardar_conjunto(nombre: str, tareas: list, usuario: str,
                     conjunto_id: str = None,
                     resolucion_w: int = None,
                     resolucion_h: int = None,
                     url_principal: str = None) -> str:
    for i, t in enumerate(tareas):
        faltantes = validar_tarea(t)
        if faltantes:
            raise ValueError(
                f"Tarea {i} («{t.get('nombre', '?')}») "
                f"le faltan campos: {faltantes}"
            )

    db    = conectar()
    ahora = datetime.now(timezone.utc)
    entrada = {"usuario": usuario, "fecha": ahora,
               "accion": "modificado" if conjunto_id else "creado"}

    # Derivar resolucion_w y resolucion_h de las tareas si no se pasaron explícitamente
    if resolucion_w is None and tareas:
        resolucion_w = tareas[0].get("resolucion_w")
    if resolucion_h is None and tareas:
        resolucion_h = tareas[0].get("resolucion_h")
    if url_principal is None and tareas:
        url_principal = tareas[0].get("url_principal") or tareas[0].get("url")

    if conjunto_id:
        update_set = {"nombre": nombre, "tareas": tareas}
        if resolucion_w is not None:
            update_set["resolucion_w"] = resolucion_w
        if resolucion_h is not None:
            update_set["resolucion_h"] = resolucion_h
        if url_principal is not None:
            update_set["url_principal"] = url_principal

        db.conjuntos_prueba.update_one(
            {"_id": ObjectId(conjunto_id)},
            {
                "$set":  update_set,
                "$push": {"historial": entrada},
            },
        )
        return conjunto_id

    doc = {
        "nombre":        nombre,
        "url_principal": url_principal or "",
        "creado_por":    usuario,
        "creado_en":     ahora,
        "resolucion_w":  resolucion_w,
        "resolucion_h":  resolucion_h,
        "tareas":        tareas,
        "historial":     [entrada],
    }
    return str(db.conjuntos_prueba.insert_one(doc).inserted_id)


def listar_conjuntos() -> list:
    db = conectar()
    return list(
        db.conjuntos_prueba.find(
            {}, {"nombre": 1, "creado_por": 1, "creado_en": 1}
        ).sort("creado_en", DESCENDING)
    )


def obtener_conjunto(conjunto_id: str) -> dict:
    db  = conectar()
    doc = db.conjuntos_prueba.find_one({"_id": ObjectId(conjunto_id)})
    if doc is None:
        raise ValueError(f"Conjunto {conjunto_id} no encontrado.")
    return doc


def eliminar_conjunto(conjunto_id: str):
    """Elimina un conjunto de pruebas y TODAS las pruebas (sesiones de
    resultados y sesiones en vivo) realizadas a partir de ese conjunto."""
    db = conectar()
    try:
        oid = ObjectId(conjunto_id)
    except Exception:
        oid = None
    filtro = {"conjunto_id": conjunto_id}
    if oid is not None:
        filtro = {"$or": [
            {"conjunto_id": conjunto_id},
            {"conjunto_id": oid},
        ]}
    db.resultados.delete_many(filtro)
    db.sesiones_en_vivo.delete_many(filtro)
    db.conjuntos_prueba.delete_one({"_id": ObjectId(conjunto_id)})


def guardar_resultado(conjunto_id: str, conjunto_nombre: str,
                      usuario: str, resultado: dict):
    db = conectar()
    db.resultados.insert_one({
        "conjunto_id":     conjunto_id,
        "conjunto_nombre": conjunto_nombre,
        "usuario":         usuario,
        "fecha":           datetime.now(timezone.utc),
        "resultado":       resultado,
    })


def guardar_sesion_usuario(datos_usuario: dict, conjunto_id: str,
                           conjunto_nombre: str, resultados: list,
                           resumen: dict = None) -> str:
    edad = datos_usuario.get("edad")
    if edad is not None:
        try:
            if float(edad) < 3:
                raise ValueError("La edad del usuario debe ser de mínimo 3 años.")
        except (TypeError, ValueError) as exc:
            if "mínimo de 3" in str(exc):
                raise
            raise ValueError("La edad del usuario debe ser de mínimo 3 años.")

    db = conectar()
    ahora = datetime.now(timezone.utc)

    if resumen is None and resultados:
        total = len(resultados)
        mt_real_avg = sum(r.get("mt_real", 0) for r in resultados) / total
        mt_teorico_avg = sum(r.get("mt_teorico", 0) for r in resultados) / total
        delta_avg = sum(r.get("delta", 0) for r in resultados) / total
        resumen = {
            "total_tareas": total,
            "completadas": total,
            "mt_real_promedio": round(mt_real_avg, 2),
            "mt_teorico_promedio": round(mt_teorico_avg, 2),
            "delta_promedio": round(delta_avg, 2),
        }
        if all("exito" in r for r in resultados):
            exitos = sum(1 for r in resultados if r["exito"])
            resumen.update({
                "exitos": exitos,
                "fallos": total - exitos,
                "tasa_exito_pct": round((exitos / total) * 100, 1),
            })

    resultados_limpios = []
    for r in resultados:
        item = {
            "nombre": r.get("nombre", ""),
            "timeout": bool(r.get("timeout", False)),
            "A": round(float(r.get("A", 0)), 2),
            "W": round(float(r.get("W", 0)), 2),
            "W_rect": round(float(r.get("W_rect", 0)), 2) if "W_rect" in r and r.get("W_rect") is not None else None,
            "ID": round(float(r.get("ID", 0)), 4),
            "mt_teorico": round(float(r.get("mt_teorico", 0)), 2),
            "mt_real": round(float(r.get("mt_real", 0)), 2),
            "delta": round(float(r.get("delta", 0)), 2),
            "clics": int(r.get("cantidad_clics", r.get("clics", 0))),
            "puntos_trayectoria": len(r.get("trayectoria", [])),
            "duracion_trayectoria": round(float(
                r.get("tiempos_tray", [])[-1]
                if r.get("tiempos_tray") else r.get("mt_real", 0) / 1000
            ), 4),
        }
        if "exito" in r:
            item["exito"] = bool(r["exito"])
        if "url" in r:
            item["url"] = r.get("url", "")
        if "url_objetivo" in r:
            item["url_objetivo"] = r.get("url_objetivo", "")
        if "url_principal" in r:
            item["url_principal"] = r.get("url_principal", "")
        if "selector_css" in r:
            item["selector_css"] = r.get("selector_css", "")
        if "heatmap" in r:
            item["heatmap"] = r.get("heatmap", "")
        if r.get("heatmap") and os.path.exists(str(r.get("heatmap"))):
            import base64, io
            from PIL import Image
            try:
                ruta_img = str(r.get("heatmap"))
                if os.path.getsize(ruta_img) > 1.5 * 1024 * 1024:
                    with Image.open(ruta_img) as _im:
                        if _im.mode in ("RGBA", "P"):
                            bg = Image.new("RGB", _im.size, (255, 255, 255))
                            if _im.mode == "RGBA":
                                bg.paste(_im, mask=_im.split()[3])
                            else:
                                bg.paste(_im)
                            _im = bg
                        buf = io.BytesIO()
                        _im.save(buf, format="JPEG", quality=85, optimize=True)
                        item["heatmap_b64"] = base64.b64encode(buf.getvalue()).decode("ascii")
                else:
                    with open(ruta_img, "rb") as f_hm:
                        item["heatmap_b64"] = base64.b64encode(f_hm.read()).decode("ascii")
            except Exception:
                try:
                    with open(str(r.get("heatmap")), "rb") as f_hm:
                        item["heatmap_b64"] = base64.b64encode(f_hm.read()).decode("ascii")
                except Exception:
                    pass
        elif r.get("heatmap_b64"):
            item["heatmap_b64"] = r.get("heatmap_b64")
        resultados_limpios.append(item)

    nombre = datos_usuario.get("nombre", datos_usuario.get("nombres", ""))
    apellido = datos_usuario.get("apellido", datos_usuario.get("apellidos", ""))
    nom_completo = f"{nombre} {apellido}".strip()
    doc = {
        "tipo_documento": "sesion_usuario",
        "version_esquema": 2,
        "usuario": nom_completo or nombre or "Anónimo",
        "nombre_pila": nombre,
        "apellido": apellido,
        "correo": datos_usuario.get("correo", ""),
        "edad": datos_usuario.get("edad"),
        "escolaridad": datos_usuario.get("escolaridad", ""),
        "sitio_web": datos_usuario.get("sitio_web", ""),
        "navegador": datos_usuario.get("navegador", ""),
        "fecha_evaluacion": datos_usuario.get("fecha_evaluacion", ""),
        "conjunto_id": str(conjunto_id) if conjunto_id else None,
        "conjunto_nombre": conjunto_nombre or "Conjunto Local / Sin Nombre",
        "fecha": ahora,
        "resumen": resumen or {},
        "resultados": resultados_limpios,
    }

    return str(db.resultados.insert_one(doc).inserted_id)


def listar_sesiones_resultados() -> list:
    db = conectar()
    return list(
        db.resultados.find(
            {"resultados": {"$exists": True}}
        ).sort("fecha", DESCENDING)
    )


def obtener_sesion_resultado(sesion_id: str) -> dict:
    db = conectar()
    doc = db.resultados.find_one({"_id": ObjectId(sesion_id)})
    if doc is None:
        raise ValueError(f"Sesión de resultados {sesion_id} no encontrada.")
    return doc


def guardar_logo_app(imagen_bytes: bytes, formato: str = "png") -> bool:
    """Guarda o actualiza el logo institucional de la app en MongoDB."""
    db = conectar()
    ahora = datetime.now(timezone.utc)
    db.configuracion.update_one(
        {"clave": "logo_app"},
        {
            "$set": {
                "clave": "logo_app",
                "datos_bin": Binary(imagen_bytes),
                "formato": (formato or "png").lower(),
                "tamano_bytes": len(imagen_bytes),
                "actualizado_en": ahora,
            }
        },
        upsert=True
    )
    return True


def obtener_logo_app(timeout_ms: int = 2000) -> bytes | None:
    """
    Obtiene los bytes del logo almacenado en MongoDB.
    Si ocurre timeout o error de conexión, devuelve None para permitir fallback.
    """
    try:
        db = conectar()
        doc = db.configuracion.find_one({"clave": "logo_app"}, max_time_ms=timeout_ms)
        if not doc:
            return None

        datos = doc.get("datos_bin")
        if isinstance(datos, (bytes, bytearray)):
            return bytes(datos)
        elif isinstance(datos, str):
            import base64
            return base64.b64decode(datos)
        elif "datos_base64" in doc:
            import base64
            return base64.b64decode(doc["datos_base64"])
        return None
    except Exception:
        return None


def asegurar_logo_en_db(ruta_local: str = None) -> bool:
    """
    Si el logo aún no existe en MongoDB, lee el archivo de assets/logo y lo almacena.
    """
    try:
        db = conectar()
        doc = db.configuracion.find_one({"clave": "logo_app"}, {"_id": 1})
        if doc is not None:
            return True

        from pathlib import Path
        if not ruta_local:
            base_dir = Path(__file__).resolve().parent.parent
            ruta_local = base_dir / "assets" / "logo" / "logo.png"
        else:
            ruta_local = Path(ruta_local)

        if not ruta_local.exists():
            return False

        with open(ruta_local, "rb") as f:
            contenido = f.read()

        ext = ruta_local.suffix.replace(".", "") or "png"
        return guardar_logo_app(contenido, formato=ext)
    except Exception:
        return False


# ─────────────────────────────────────────────────────────────────────────────
#  SUPERVISIÓN EN TIEMPO REAL: SESIONES EN VIVO (TESTER REMOTO ↔ USUARIO)
# ─────────────────────────────────────────────────────────────────────────────
def crear_sesion_en_vivo(datos_usuario: dict | str, conjunto_id: str = None,
                         conjunto_nombre: str = "", total_tareas: int = 1) -> str:
    """Crea un documento de sesión activa en MongoDB para supervisión remota en tiempo real."""
    db = conectar()
    ahora = datetime.now(timezone.utc)
    if isinstance(datos_usuario, str):
        datos_usuario = {"nombre": datos_usuario}
    elif not isinstance(datos_usuario, dict):
        datos_usuario = {"nombre": "Usuario Web"}

    nom_usuario = datos_usuario.get("nombre", datos_usuario.get("nombres", "Usuario"))
    ape_usuario = datos_usuario.get("apellido", datos_usuario.get("apellidos", ""))
    completo = f"{nom_usuario} {ape_usuario}".strip() or "Usuario Web"

    # Dedupe: cualquier sesión anterior del mismo usuario que quedó activa
    # por un cierre forzado se marca como completada antes de crear la nueva.
    db.sesiones_en_vivo.update_many(
        {"usuario": completo, "estado": {"$ne": "completada"}},
        {"$set": {"estado": "completada", "actualizado_en": ahora}},
    )

    doc = {
        "usuario": completo,
        "datos_usuario": datos_usuario,
        "conjunto_id": str(conjunto_id) if conjunto_id else None,
        "conjunto_nombre": conjunto_nombre or "Prueba Fitts",
        "total_tareas": total_tareas,
        "tarea_actual_idx": 0,
        "estado": "en_curso",  # en_curso | esperando_aprobacion | completada
        "ultimo_evento": None,
        "comando_tester": None,
        "actualizado_en": ahora,
        "creado_en": ahora,
    }
    res = db.sesiones_en_vivo.insert_one(doc)
    return str(res.inserted_id)


def notificar_objetivo_en_vivo(sesion_id: str, tarea: dict, num_tarea: int = 1,
                               total_tareas: int = 1, mt_real: float = 0.0, mt_teorico: float = 0.0,
                               delta: float = 0.0, clics: int = 1) -> bool:
    """Publica el evento de objetivo alcanzado para que la PC del tester lo capture de inmediato."""
    if not sesion_id:
        return False
    try:
        db = conectar()
        ahora = datetime.now(timezone.utc)
        if isinstance(tarea, dict) and ("mt_real" in tarea or "num_tarea" in tarea):
            # Se pasó directamente el diccionario del evento
            evento = dict(tarea)
            if "timestamp" not in evento:
                evento["timestamp"] = ahora.isoformat()
        else:
            evento = {
                "tarea": {
                    "nombre": (tarea or {}).get("nombre", f"Tarea {num_tarea}"),
                    "selector_css": (tarea or {}).get("selector_css", ""),
                    "descripcion": (tarea or {}).get("descripcion", ""),
                },
                "num_tarea": num_tarea,
                "total_tareas": total_tareas,
                "mt_real": round(float(mt_real), 2),
                "mt_teorico": round(float(mt_teorico), 2),
                "delta": round(float(delta), 2),
                "clics": int(clics),
                "timestamp": ahora.isoformat(),
            }
        db.sesiones_en_vivo.update_one(
            {"_id": ObjectId(sesion_id)},
            {
                "$set": {
                    "estado": "esperando_aprobacion",
                    "ultimo_evento": evento,
                    "comando_tester": None,
                    "actualizado_en": ahora,
                }
            }
        )
        return True
    except Exception as e:
        print("[fitts_db] Error notificando objetivo en vivo:", e)
        return False


def consultar_estado_sesion_en_vivo(sesion_id: str) -> dict | None:
    """Consulta el estado actual de una sesión en vivo por ID."""
    if not sesion_id:
        return None
    try:
        db = conectar()
        doc = db.sesiones_en_vivo.find_one({"_id": ObjectId(sesion_id)})
        if doc:
            doc["_id"] = str(doc["_id"])
        return doc
    except Exception:
        return None


def enviar_comando_tester_en_vivo(sesion_id: str, accion: str) -> bool:
    """El Tester envía la orden ('continuar' o 'repetir') hacia la PC del usuario."""
    if not sesion_id:
        return False
    try:
        db = conectar()
        ahora = datetime.now(timezone.utc)
        db.sesiones_en_vivo.update_one(
            {"_id": ObjectId(sesion_id)},
            {
                "$set": {
                    "comando_tester": {
                        "accion": accion,
                        "atendido": False,
                        "enviado_en": ahora,
                    },
                    "actualizado_en": ahora,
                }
            }
        )
        return True
    except Exception as e:
        print("[fitts_db] Error enviando comando de tester:", e)
        return False


def consultar_y_consumir_comando_tester(sesion_id: str) -> str | None:
    """La PC del usuario verifica si el tester emitió un comando y lo marca como atendido."""
    if not sesion_id:
        return None
    try:
        db = conectar()
        doc = db.sesiones_en_vivo.find_one({
            "_id": ObjectId(sesion_id),
            "comando_tester.atendido": False
        })
        if not doc or not doc.get("comando_tester"):
            return None

        accion = doc["comando_tester"].get("accion")
        ahora = datetime.now(timezone.utc)
        db.sesiones_en_vivo.update_one(
            {"_id": ObjectId(sesion_id)},
            {
                "$set": {
                    "comando_tester.atendido": True,
                    "estado": "en_curso",
                    "actualizado_en": ahora,
                }
            }
        )
        return accion
    except Exception:
        return None


def actualizar_heartbeat_sesion_en_vivo(sesion_id: str) -> bool:
    """Latido de sesión activa: refresca actualizado_en mientras la app del usuario vive."""
    if not sesion_id:
        return False
    try:
        db = conectar()
        db.sesiones_en_vivo.update_one(
            {"_id": ObjectId(sesion_id)},
            {"$set": {"actualizado_en": datetime.now(timezone.utc)}}
        )
        return True
    except Exception:
        return False


def marcar_supervision_tester(sesion_id: str, activo: bool) -> bool:
    """Marca/desmarca que un tester está supervisando la sesión en vivo.
    El usuario consulta esta bandera al atinar al objetivo: si nadie
    supervisa, no se muestra la espera de validación."""
    if not sesion_id:
        return False
    try:
        db = conectar()
        db.sesiones_en_vivo.update_one(
            {"_id": ObjectId(sesion_id)},
            {
                "$set": {
                    "supervisada_por": True if activo else None,
                    "actualizado_en": datetime.now(timezone.utc),
                }
            }
        )
        return True
    except Exception:
        return False


def finalizar_sesion_en_vivo(sesion_id: str) -> bool:
    """Marca la sesión en vivo como completada."""
    if not sesion_id:
        return False
    try:
        db = conectar()
        ahora = datetime.now(timezone.utc)
        db.sesiones_en_vivo.update_one(
            {"_id": ObjectId(sesion_id)},
            {"$set": {"estado": "completada", "actualizado_en": ahora}}
        )
        return True
    except Exception:
        return False


def listar_sesiones_en_vivo_activas() -> list:
    """Devuelve las sesiones realmente en vivo para supervisión del tester.
    Excluye completadas y zombies (sin latido en los últimos 15 s).
    Limpia automáticamente en la BD las sesiones zombies."""
    try:
        db = conectar()
        ahora = datetime.now(timezone.utc)
        umbral = ahora - timedelta(seconds=60)

        # Marcar automáticamente como completadas las sesiones inactivas / zombies
        db.sesiones_en_vivo.update_many(
            {
                "estado": {"$ne": "completada"},
                "actualizado_en": {"$lt": umbral},
            },
            {"$set": {"estado": "completada"}}
        )

        cursor = db.sesiones_en_vivo.find(
            {
                "estado": {"$ne": "completada"},
                "actualizado_en": {"$gte": umbral},
            }
        ).sort("actualizado_en", DESCENDING).limit(20)

        sesiones = []
        for s in cursor:
            sesiones.append({
                "sesion_id": str(s["_id"]),
                "usuario": s.get("usuario", "Usuario"),
                "conjunto_nombre": s.get("conjunto_nombre", "Prueba Web"),
                "total_tareas": s.get("total_tareas", 0),
                "estado": s.get("estado", "en_curso"),
                "actualizado_en": s.get("actualizado_en"),
            })
        return sesiones
    except Exception:
        return []


# ─────────────────────────────────────────────────────────────────────────────
#  COLECCIÓN DE PÁGINAS OBJETIVO (BASE PARA REPORTES PDF SIN VISTA FANTASMA)
# ─────────────────────────────────────────────────────────────────────────────
def normalizar_url(url: str) -> str:
    """Limpia y normaliza una URL quitando espacios y barra final."""
    if not url:
        return ""
    u = str(url).strip()
    # Quitar barra final preservando urls vacías o simples
    while u.endswith("/") and len(u) > 1 and not u.endswith("://"):
        u = u[:-1]
    return u


def guardar_pagina_objetivo(url_principal: str, url_objetivo: str,
                             captura_b64: str, ancho: int = 0, alto: int = 0,
                             creado_por: str = "Tester") -> dict:
    """
    Guarda la página objetivo asociada a una URL principal en la colección 'paginas_objetivo'.
    Si la URL principal ya tiene guardada esa misma URL objetivo, no la duplica ni la
    sobrescribe, sino que apunta a la página ya guardada previamente.
    """
    u_princ = normalizar_url(url_principal)
    u_obj = normalizar_url(url_objetivo)
    if not u_obj:
        return {"guardado": False, "motivo": "url_objetivo_vacia"}
    if not u_princ:
        u_princ = u_obj

    db = conectar()
    ahora = datetime.now(timezone.utc)

    # 1. Verificar si ya existe documento para url_principal
    doc = db.paginas_objetivo.find_one({"url_principal": u_princ})
    if doc:
        # Verificar si la URL objetivo ya existe dentro de esta colección
        for p in doc.get("paginas", []):
            if normalizar_url(p.get("url_objetivo", "")) == u_obj:
                return {
                    "guardado": False,
                    "ya_existia": True,
                    "url_principal": u_princ,
                    "url_objetivo": u_obj
                }

        # Si no existe, agregarla a la colección bajo esta url_principal
        nueva_pag = {
            "url_objetivo": u_obj,
            "captura_b64": captura_b64,
            "ancho": int(ancho or 0),
            "alto": int(alto or 0),
            "creado_en": ahora,
            "creado_por": creado_por,
            "actualizado_en": ahora,
        }
        db.paginas_objetivo.update_one(
            {"_id": doc["_id"]},
            {
                "$push": {"paginas": nueva_pag},
                "$set": {"actualizado_en": ahora},
            }
        )
        return {
            "guardado": True,
            "ya_existia": False,
            "url_principal": u_princ,
            "url_objetivo": u_obj
        }
    else:
        # Crear la colección/documento para url_principal con la página objetivo
        nueva_pag = {
            "url_objetivo": u_obj,
            "captura_b64": captura_b64,
            "ancho": int(ancho or 0),
            "alto": int(alto or 0),
            "creado_en": ahora,
            "creado_por": creado_por,
            "actualizado_en": ahora,
        }
        nuevo_doc = {
            "url_principal": u_princ,
            "paginas": [nueva_pag],
            "creado_en": ahora,
            "actualizado_en": ahora,
        }
        db.paginas_objetivo.insert_one(nuevo_doc)
        return {
            "guardado": True,
            "ya_existia": False,
            "url_principal": u_princ,
            "url_objetivo": u_obj
        }


def obtener_pagina_objetivo(url_principal: str = "", url_objetivo: str = "") -> dict | None:
    """
    Busca y devuelve la página objetivo guardada en la colección 'paginas_objetivo'
    para la URL objetivo dada (y URL principal si está disponible).
    """
    u_princ = normalizar_url(url_principal)
    u_obj = normalizar_url(url_objetivo)
    if not u_obj and not u_princ:
        return None

    try:
        db = conectar()
        # 1. Búsqueda preferente por url_principal + url_objetivo
        if u_princ and u_obj:
            doc = db.paginas_objetivo.find_one({
                "url_principal": u_princ,
                "paginas.url_objetivo": u_obj
            })
            if doc:
                for p in doc.get("paginas", []):
                    if normalizar_url(p.get("url_objetivo", "")) == u_obj:
                        return {
                            "url_principal": doc.get("url_principal", u_princ),
                            "url_objetivo": p.get("url_objetivo"),
                            "captura_b64": p.get("captura_b64"),
                            "ancho": p.get("ancho", 0),
                            "alto": p.get("alto", 0),
                            "creado_en": p.get("creado_en"),
                            "creado_por": p.get("creado_por")
                        }

        # 2. Búsqueda de respaldo solo por url_objetivo en toda la colección
        if u_obj:
            doc = db.paginas_objetivo.find_one({"paginas.url_objetivo": u_obj})
            if doc:
                for p in doc.get("paginas", []):
                    if normalizar_url(p.get("url_objetivo", "")) == u_obj:
                        return {
                            "url_principal": doc.get("url_principal", ""),
                            "url_objetivo": p.get("url_objetivo"),
                            "captura_b64": p.get("captura_b64"),
                            "ancho": p.get("ancho", 0),
                            "alto": p.get("alto", 0),
                            "creado_en": p.get("creado_en"),
                            "creado_por": p.get("creado_por")
                        }

        # 3. Búsqueda de respaldo solo por url_principal (primera página disponible)
        if u_princ:
            doc = db.paginas_objetivo.find_one({"url_principal": u_princ})
            if doc and doc.get("paginas"):
                p = doc["paginas"][0]
                return {
                    "url_principal": doc.get("url_principal", u_princ),
                    "url_objetivo": p.get("url_objetivo"),
                    "captura_b64": p.get("captura_b64"),
                    "ancho": p.get("ancho", 0),
                    "alto": p.get("alto", 0),
                    "creado_en": p.get("creado_en"),
                    "creado_por": p.get("creado_por")
                }

        return None
    except Exception as e:
        print("[fitts_db] Error obteniendo página objetivo de colección:", e)
        return None


def existe_pagina_objetivo(url_principal: str = "", url_objetivo: str = "") -> bool:
    """Verifica si la página objetivo ya se encuentra guardada en la colección."""
    u_princ = normalizar_url(url_principal)
    u_obj = normalizar_url(url_objetivo)
    if not u_obj:
        return False
    try:
        db = conectar()
        if u_princ:
            filtro = {"url_principal": u_princ, "paginas.url_objetivo": u_obj}
        else:
            filtro = {"paginas.url_objetivo": u_obj}
        return db.paginas_objetivo.count_documents(filtro) > 0
    except Exception:
        return False


