"""
Configuración de conexión — lee credenciales desde .env en la raíz del proyecto.
Sin dependencias externas: parser manual del archivo .env.
"""
import os
import sys
from pathlib import Path

# .env se busca junto al ejecutable, en _MEIPASS o en la raíz del proyecto
_rutas_env = [
    Path(sys.executable).parent / ".env",
    Path(getattr(sys, "_MEIPASS", "")) / ".env",
    Path(__file__).parent.parent / ".env"
]
for _p in _rutas_env:
    if _p.exists() and _p.is_file():
        for _line in _p.read_text(encoding="utf-8").splitlines():
            _line = _line.strip()
            if not _line or _line.startswith("#") or "=" not in _line:
                continue
            _k, _v = _line.split("=", 1)
            os.environ.setdefault(_k.strip(), _v.strip())
        break

def _unquote(s: str) -> str:
    s = s.strip()
    if len(s) >= 2 and s[0] == s[-1] and s[0] in ('"', "'"):
        return s[1:-1]
    return s


def _req(key: str, default: str = "") -> str:
    val = os.environ.get(key, default)
    return _unquote(val) if val else default


MONGO_PASSWORD = _req("MONGO_PASSWORD", "")
MONGO_USER     = _req("MONGO_USER", "")
MONGO_CLUSTER  = _req("MONGO_CLUSTER", "")
DB_NAME        = _unquote(os.environ.get("FITTS_DB_NAME", "fitts_lab"))

if MONGO_USER and MONGO_PASSWORD and MONGO_CLUSTER:
    MONGO_URI = (
        f"mongodb+srv://{MONGO_USER.strip('\"')}:{MONGO_PASSWORD.strip('\"')}"
        f"@{MONGO_CLUSTER.strip('\"')}/?appName=Cluster0"
    )
else:
    MONGO_URI = ""
