"""
fitts_model.py — Modelo matemático de la Ley de Fitts
======================================================
Fuente única de verdad para constantes y funciones compartidas
entre fitts_tester.py y fitts_usuario.py.

Referencia: MacKenzie, I.S. (1992). Fitts' law as a research and
design tool in human-computer interaction. Human-Computer Interaction.
"""
import math
##Teóricamente el valor para a debería ser idealmente 0 bits/s o también se puede tomar como ms/bit según en que unidad se quiere el tiempo de movimiento. Es idealmente 0 ya que una tarea sin dificultad no debería requerir tiempo. El rendimiento para un ratón convencional esta entre 3.7 bits/s y 4.9 bits/s por lo que si b es igual a 1 sobre el rendimiento podemos decir que el rango valido para b en ms/bit está entre 204 ms/bit y 270ms/bit [28].
#R. W. Soukoreff y I. S. MacKenzie, «Towards a standard for pointing device evaluation, perspectives on 27 years of Fitts’ law research in HCI», International Journal of Human-Computer Studies. [En línea]. Avaible: https://doi.org/10.1016/j.ijhcs.2004.09.001 [Último acceso: 25-04-2026].
A_CONST: float = 0      # intercepto (ms)$
B_CONST: float = 237    # pendiente   (ms/bit)

_CAMPOS_TAREA = {
    "nombre", "descripcion",
    "obj_x", "obj_y", "obj_w", "obj_h",
    "ini_x", "ini_y",
    "A", "W", "ID", "mt_teorico",
}


def dist(x1: float, y1: float, x2: float, y2: float) -> float:
    return math.sqrt((x2 - x1) ** 2 + (y2 - y1) ** 2)


def w_menor(ow: float, oh: float) -> float:
    """W como el menor entre ancho y alto del objetivo (SMALLER OF)."""
    return min(ow, oh)


def calc_ID(A: float, W: float) -> float:
    if W <= 0:
        return 0.0
    v = A / W + 1
    return math.log2(v) if v > 0 else 0.0


def calc_MT(A: float, W: float) -> float:
    return A_CONST + B_CONST * calc_ID(A, W)


def validar_tarea(t: dict) -> list[str]:
    """Devuelve lista de campos faltantes. Lista vacía = tarea válida."""
    return sorted(_CAMPOS_TAREA - t.keys())


class FittsModel:
    """Clase envoltorio del modelo matemático de Fitts para inyección de dependencias."""
    A_CONST = A_CONST
    B_CONST = B_CONST

    @staticmethod
    def dist(x1: float, y1: float, x2: float, y2: float) -> float:
        return dist(x1, y1, x2, y2)

    @staticmethod
    def w_menor(ow: float, oh: float) -> float:
        return w_menor(ow, oh)

    @staticmethod
    def calc_ID(A: float, W: float) -> float:
        return calc_ID(A, W)

    @staticmethod
    def calc_MT(A: float, W: float) -> float:
        return calc_MT(A, W)

    @staticmethod
    def validar_tarea(t: dict) -> list[str]:
        return validar_tarea(t)

    @staticmethod
    def validar_usuario(usuario: str) -> bool:
        return bool(usuario and str(usuario).strip())

