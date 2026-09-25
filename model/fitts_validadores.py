"""
model/fitts_validadores.py — Validadores y helpers de formato compartidos
==========================================================================
Reglas únicas usadas por los flujos de Tester y Usuario:
- validar_url: enlaces https:// con cualquier dominio (.com, .gov.co, ...).
- validar_correo: correos con cualquier dominio.
- primer_termino: muestra solo el primer término de un nombre.
- quitar_barra_final: muestra la URL tal como la escribió el tester.
"""

import re
from datetime import datetime, timezone

# Dominio: etiquetas alfanuméricas con guiones, TLD de 2+ letras y
# opcionalmente un segundo nivel de 2 letras (.gov.co, .edu.co, .com.co).
# Se permite una ruta opcional tras el dominio. Se rechazan espacios.
_PATRON_URL = re.compile(
    r"^https://[A-Za-z0-9\-]+(\.[A-Za-z0-9\-]+)*\.[A-Za-z]{2,}"
    r"(\.[A-Za-z]{2})?(/[^\s]*)?$"
)

_MENSAJE_ERROR_URL = (
    "El enlace de URL ingresado debe iniciar con https:// y terminar en un "
    "dominio como: .com, .gov.co, .edu.co, etc."
)

_PATRON_CORREO = re.compile(
    r"^[^\s@]+@[^\s@]+\.[A-Za-z]{2,}(\.[A-Za-z]{2})?$"
)

_MENSAJE_ERROR_CORREO = (
    "El correo electrónico ingresado debe contener el carácter @ y terminar "
    "en un dominio como: .com, .gov.co, .edu.co, etc."
)


def validar_url(texto: str) -> bool:
    """True si el enlace inicia con https:// y termina en un dominio válido."""
    texto = (texto or "").strip()
    if not texto or " " in texto:
        return False
    return bool(_PATRON_URL.match(texto))


def validar_correo(texto: str) -> bool:
    """True si el correo contiene @ en medio y termina en dominio válido."""
    texto = (texto or "").strip()
    if not texto or " " in texto:
        return False
    return bool(_PATRON_CORREO.match(texto))


def mensaje_error_url() -> str:
    return _MENSAJE_ERROR_URL


def mensaje_error_correo() -> str:
    return _MENSAJE_ERROR_CORREO


def primer_termino(nombre: str) -> str:
    """Devuelve solo el primer término del nombre con tres puntos suspensivos
    cuando el nombre tiene más de un término (ej. 'Juan...' para 'Juan Pérez')."""
    partes = (nombre or "").strip().split()
    if not partes:
        return ""
    if len(partes) == 1:
        return partes[0]
    return partes[0] + "..."


def fecha_local_str(fecha, fmt: str = "%d/%m/%Y %H:%M") -> str:
    """Formatea un datetime de MongoDB (guardado en UTC) en hora local del
    equipo. Acepta datetime aware o naive (naive se asume UTC)."""
    if isinstance(fecha, datetime):
        if fecha.tzinfo is None:
            fecha = fecha.replace(tzinfo=timezone.utc)
        return fecha.astimezone().strftime(fmt)
    return str(fecha or "")[:16]


def quitar_barra_final(url: str) -> str:
    """Quita la '/' final que Chromium añade a la raíz de un dominio, para
    mostrar la URL exactamente como el tester la registró."""
    url = (url or "").strip()
    if "://" in url:
        esquema, resto = url.split("://", 1)
        if resto.endswith("/") and "/" not in resto[:-1]:
            return f"{esquema}://{resto[:-1]}"
    elif url.endswith("/") and url.count("/") == 1:
        return url[:-1]
    return url