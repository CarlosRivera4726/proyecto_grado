"""
fitts_model.py — Modelo matemático de la Ley de Fitts
======================================================
Fuente única de verdad para constantes y funciones compartidas
entre fitts_tester.py y fitts_usuario.py.

Referencia: MacKenzie, I.S. (1992). Fitts' law as a research and
design tool in human-computer interaction. Human-Computer Interaction.
"""
import math

A_CONST: float = 0      # intercepto (ms)
B_CONST: float = 237    # pendiente   (ms/bit)

_CAMPOS_TAREA = {
    "nombre", "descripcion",
    "obj_x", "obj_y", "obj_w", "obj_h",
    "ini_x", "ini_y",
    "A", "W", "ID", "mt_teorico",
}


def dist(x1: float, y1: float, x2: float, y2: float) -> float:
    return math.sqrt((x2 - x1) ** 2 + (y2 - y1) ** 2)


def w_proyectado(ow: float, oh: float,
                 ix: float, iy: float,
                 cx: float, cy: float) -> float:
    """W proyectado sobre el eje del movimiento (MacKenzie 1992)."""
    dx = cx - ix
    dy = cy - iy
    d  = math.sqrt(dx * dx + dy * dy)
    if d == 0:
        return ow
    return ow * abs(dx / d) + oh * abs(dy / d)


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
