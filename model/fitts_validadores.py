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
from datetime import datetime, timezone, date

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


_PATRON_SIN_CARACTERES_ESPECIALES = re.compile(
    r"^[A-Za-zÁÉÍÓÚáéíóúÜüÑñ0-9\s]+$"
)

_PATRON_SOLO_LETRAS = re.compile(
    r"^[A-Za-zÁÉÍÓÚáéíóúÜüÑñ\s]+$"
)


def validar_sin_caracteres_especiales(texto: str, permitir_numeros: bool = True) -> bool:
    """True si el texto no contiene caracteres especiales (como !@#$%^&*()_+=[]{}|;:'\",<>/¿?¡~`\\).
    Permite letras en español (con tildes, diéresis y eñes), espacios y opcionalmente números."""
    texto = (texto or "").strip()
    if not texto:
        return True
    if permitir_numeros:
        return bool(_PATRON_SIN_CARACTERES_ESPECIALES.match(texto))
    return bool(_PATRON_SOLO_LETRAS.match(texto))


def mensaje_error_caracteres_especiales(campo: str = "") -> str:
    if campo:
        return f"NO SE ACEPTAN CARACTERES ESPECIALES EN EL CAMPO {campo.upper()}"
    return "NO SE ACEPTAN CARACTERES ESPECIALES"


def mensaje_error_url() -> str:
    return _MENSAJE_ERROR_URL


def mensaje_error_correo() -> str:
    return _MENSAJE_ERROR_CORREO


_MENSAJE_ERROR_FECHA = (
    "La fecha debe estar en un rango normal: día entre 1 y 31, mes entre 1 y "
    "12, año mayor al año actual menos 2 años, y menor o igual a la fecha "
    "actual más un mes."
)


def _dias_en_mes(anio: int, mes: int) -> int:
    if mes in (1, 3, 5, 7, 8, 10, 12):
        return 31
    if mes in (4, 6, 9, 11):
        return 30
    # Febrero (bisiesto)
    return 29 if (anio % 4 == 0 and (anio % 100 != 0 or anio % 400 == 0)) else 28


def sumar_meses(fecha, meses: int):
    """Suma meses a una fecha haciendo clamp del fin de mes (31/01 +1 = 28/02).
    Acepta date/datetime y devuelve un date."""
    if not isinstance(fecha, (datetime, date)):
        return None
    base = fecha.date() if isinstance(fecha, datetime) else fecha
    total = base.year * 12 + (base.month - 1) + meses
    anio = total // 12
    mes = total % 12 + 1
    dia = min(base.day, _dias_en_mes(anio, mes))
    return date(anio, mes, dia)


def _extraer_fecha(fecha):
    """Normaliza fecha (date, datetime o str) a tupla (dia, mes, anio),
    o None si no es interpretable. Strings aceptados: yyyy-mm-dd y dd/mm/yyyy."""
    if isinstance(fecha, datetime):
        return fecha.day, fecha.month, fecha.year
    if isinstance(fecha, date):
        return fecha.day, fecha.month, fecha.year
    if isinstance(fecha, str):
        texto = (fecha or "").strip()
        if not texto:
            return None
        for patron in (r"^(\d{4})-(\d{1,2})-(\d{1,2})$",
                       r"^(\d{1,2})/(\d{1,2})/(\d{4})$"):
            m = re.match(patron, texto)
            if m:
                a, b, c = m.groups()
                if patron.startswith(r"^(\d{4})"):
                    anio, mes, dia = int(a), int(b), int(c)
                else:
                    dia, mes, anio = int(a), int(b), int(c)
                return dia, mes, anio
    return None


def validar_fecha_registro(fecha) -> bool:
    """Valida una fecha de registro/evaluación dentro de un rango normal:
    día ∈ [1, 31], mes ∈ [1, 12], año > año actual − 2 y fecha ≤ fecha
    actual + 1 mes. Rechaza fechas calendario inexistentes (31/02, 31/04)."""
    valores = _extraer_fecha(fecha)
    if not valores:
        return False
    dia, mes, anio = valores
    if not (1 <= dia <= 31):
        return False
    if not (1 <= mes <= 12):
        return False
    if anio <= datetime.now().year - 2:
        return False
    if dia > _dias_en_mes(anio, mes):
        return False
    limite = sumar_meses(date.today(), 1)
    if limite is None:
        return False
    return date(anio, mes, dia) <= limite


def mensaje_error_fecha() -> str:
    return _MENSAJE_ERROR_FECHA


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