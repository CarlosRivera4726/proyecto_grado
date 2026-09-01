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
