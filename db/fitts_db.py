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
