import hashlib
import secrets
from pymongo import MongoClient, DESCENDING, IndexModel, ASCENDING
from datetime import datetime, timezone
from bson import ObjectId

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

    db = conectar()
    total_previo = db.testers.count_documents({})

    # El primer tester registrado siempre es super_tester
    if total_previo == 0:
        rol_final = "super_tester"
    else:
        rol_final = rol if rol in ("super_tester", "tester") else "tester"

    if db.testers.find_one({"usuario": usuario}):
        raise ValueError(f"El usuario '{usuario}' ya se encuentra registrado.")

    correo_limpio = correo.strip().lower()
    if correo_limpio and db.testers.find_one({"correo": correo_limpio}):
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
                     conjunto_id: str = None) -> str:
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

    if conjunto_id:
        db.conjuntos_prueba.update_one(
            {"_id": ObjectId(conjunto_id)},
            {
                "$set":  {"nombre": nombre, "tareas": tareas},
                "$push": {"historial": entrada},
            },
        )
        return conjunto_id

    doc = {
        "nombre":     nombre,
        "creado_por": usuario,
        "creado_en":  ahora,
        "tareas":     tareas,
        "historial":  [entrada],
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
    db = conectar()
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
