"""
Configuración de conexión — lee credenciales desde .env en la raíz del proyecto.
Sin dependencias externas: parser manual del archivo .env.
"""
import os
from pathlib import Path

# .env está en la raíz del proyecto (un nivel arriba de config/)
_env_path = Path(__file__).parent.parent / ".env"
if _env_path.exists():
    for _line in _env_path.read_text(encoding="utf-8").splitlines():
        _line = _line.strip()
        if not _line or _line.startswith("#") or "=" not in _line:
            continue
        _k, _v = _line.split("=", 1)
        os.environ.setdefault(_k.strip(), _v.strip())

def _req(key: str) -> str:
    val = os.environ.get(key, "")
    if not val:
        raise EnvironmentError(f"Variable requerida '{key}' no encontrada en .env")
    return val

MONGO_PASSWORD = _req("MONGO_PASSWORD")
MONGO_USER     = _req("MONGO_USER")
MONGO_CLUSTER  = _req("MONGO_CLUSTER")
DB_NAME        = os.environ.get("FITTS_DB_NAME", "fitts_lab")

MONGO_URI = (
    f"mongodb+srv://{MONGO_USER}:{MONGO_PASSWORD}"
    f"@{MONGO_CLUSTER}/?appName=Cluster0"
)
