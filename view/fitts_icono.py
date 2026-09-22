"""
Fitts Lab — Icono de la aplicación
==================================
Dibuja con QPainter el logo FITTS de la pantalla de inicio
(caja blanca con borde negro + píldora negra con texto FITTS)
y lo devuelve como QIcon para la barra de título y el taskbar.
"""

from PyQt6.QtCore import QRectF, Qt
from PyQt6.QtGui import QColor, QFont, QIcon, QPainter, QPen, QPixmap

from config.theme import PRIMARIO, BORDE_FUERTE


def icono_fitts(size: int = 256) -> QIcon:
    """Logo FITTS institucional basado en assets/logo o renderizado con QPainter."""
    try:
        from view.fitts_logo_helper import obtener_icono_app
        ico = obtener_icono_app(size)
        if ico and not ico.isNull():
            return ico
    except Exception:
        pass

    px = QPixmap(size, size)
    px.fill(Qt.GlobalColor.transparent)

    p = QPainter(px)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)

    s = size / 120.0  # escala respecto al logo base de 120x100

    # ── Caja blanca con borde fuerte (120x100, radio 4, borde 3) ──
    grosor = max(1, round(3 * s))
    bw, bh = 120 * s - grosor, 100 * s - grosor
    bx, by = (size - bw) / 2, (size - bh) / 2

    p.setPen(QPen(QColor(BORDE_FUERTE), grosor))
    p.setBrush(QColor("#FFFFFF"))
    p.drawRoundedRect(QRectF(bx, by, bw, bh), 4 * s, 4 * s)

    # ── Píldora primaria interior (88x42, radio 14) ──
    pw, ph = 88 * s, 42 * s
    px_c, py_c = (size - pw) / 2, (size - ph) / 2

    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(PRIMARIO))
    p.drawRoundedRect(QRectF(px_c, py_c, pw, ph), 14 * s, 14 * s)

    # ── Texto FITTS blanco ──
    font = QFont("Inter", int(22 * s), QFont.Weight.Black)
    font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 3 * s)
    p.setFont(font)
    p.setPen(QColor("#FFFFFF"))
    p.drawText(
        QRectF(px_c, py_c, pw, ph),
        Qt.AlignmentFlag.AlignCenter,
        "FITTS",
    )

    p.end()
    return QIcon(px)


def icono_flecha_atras(color: str = "#FFFFFF", size: int = 64) -> QIcon:
    """Flecha de retroceso (volver) renderizada con QPainter."""
    px = QPixmap(size, size)
    px.fill(Qt.GlobalColor.transparent)

    p = QPainter(px)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)

    pen = QPen(QColor(color if color else BORDE_FUERTE))
    pen.setWidth(max(2, round(size * 0.14)))
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen)

    cy = size / 2
    x_punta = size * 0.10
    x_fin   = size * 0.60

    # Vástago (línea larga)
    p.drawLine(round(x_punta), round(cy), round(x_fin), round(cy))

    # Punta (chevron)
    p.drawLine(round(x_punta), round(cy),
               round(size * 0.30), round(cy - size * 0.22))
    p.drawLine(round(x_punta), round(cy),
               round(size * 0.30), round(cy + size * 0.22))

    p.end()
    return QIcon(px)


def icono_volver(color: str = "#111827", size: int = 40) -> QIcon:
    """Flecha de retroceso lineal (trazo 3px), centrada y sin relleno."""
    px = QPixmap(size, size)
    px.fill(Qt.GlobalColor.transparent)

    p = QPainter(px)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)

    pen = QPen(QColor(color if color else "#111827"))
    pen.setWidth(3)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen)

    cy = size / 2.0
    # Vástago (línea horizontal a la izquierda)
    p.drawLine(round(size * 0.65), round(cy), round(size * 0.30), round(cy))
    # Cabeza (chevron apuntando a la izquierda, más amplio)
    p.drawLine(round(size * 0.48), round(cy - size * 0.22),
               round(size * 0.30), round(cy))
    p.drawLine(round(size * 0.48), round(cy + size * 0.22),
               round(size * 0.30), round(cy))

    p.end()
    return QIcon(px)


def icono_avanzar(color: str = "#111827", size: int = 40) -> QIcon:
    """Flecha de avance lineal (trazo 3px), centrada y sin relleno."""
    px = QPixmap(size, size)
    px.fill(Qt.GlobalColor.transparent)

    p = QPainter(px)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)

    pen = QPen(QColor(color if color else "#111827"))
    pen.setWidth(3)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen)

    cy = size / 2.0
    # Vástago (línea horizontal a la derecha)
    p.drawLine(round(size * 0.35), round(cy), round(size * 0.70), round(cy))
    # Cabeza (chevron apuntando a la derecha, más amplio)
    p.drawLine(round(size * 0.52), round(cy - size * 0.22),
               round(size * 0.70), round(cy))
    p.drawLine(round(size * 0.52), round(cy + size * 0.22),
               round(size * 0.70), round(cy))

    p.end()
    return QIcon(px)
