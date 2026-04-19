from pymongo import MongoClient, DESCENDING
from datetime import datetime
from bson import ObjectId

try:
    from fitts_config import MONGO_URI, DB_NAME
except ImportError:
    MONGO_URI = ""
    DB_NAME = "fitts_lab"

_client = None
_db = None


def conectar():
    global _client, _db
    if _db is None:
        _client = MongoClient(MONGO_URI, serverSelectionTimeoutMS=5000)
        _client.admin.command("ping")
        _db = _client[DB_NAME]
    return _db


def login_usuario(nombre: str) -> dict:
    db = conectar()
    ahora = datetime.utcnow()
    return db.usuarios.find_one_and_update(
        {"nombre": nombre},
        {
            "$set": {"ultimo_acceso": ahora},
            "$setOnInsert": {"creado_en": ahora},
        },
        upsert=True,
        return_document=True,
    )


def guardar_conjunto(nombre: str, tareas: list, usuario: str, conjunto_id: str = None) -> str:
    db = conectar()
    ahora = datetime.utcnow()
    accion = "modificado" if conjunto_id else "creado"
    entrada = {"usuario": usuario, "fecha": ahora, "accion": accion}
    if conjunto_id:
        db.conjuntos_prueba.update_one(
            {"_id": ObjectId(conjunto_id)},
            {
                "$set": {"nombre": nombre, "tareas": tareas},
                "$push": {"historial": entrada},
            },
        )
        return conjunto_id
    doc = {
        "nombre": nombre,
        "creado_por": usuario,
        "creado_en": ahora,
        "tareas": tareas,
        "historial": [entrada],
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
    db = conectar()
    return db.conjuntos_prueba.find_one({"_id": ObjectId(conjunto_id)})


def eliminar_conjunto(conjunto_id: str):
    db = conectar()
    db.conjuntos_prueba.delete_one({"_id": ObjectId(conjunto_id)})


def guardar_resultado(conjunto_id: str, conjunto_nombre: str, usuario: str, resultado: dict):
    db = conectar()
    db.resultados.insert_one({
        "conjunto_id": conjunto_id,
        "conjunto_nombre": conjunto_nombre,
        "usuario": usuario,
        "fecha": datetime.utcnow(),
        "resultado": resultado,
    })
