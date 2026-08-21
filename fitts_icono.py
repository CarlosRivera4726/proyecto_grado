"""
Fitts Lab — Icono de la aplicación
==================================
Dibuja con QPainter el logo FITTS de la pantalla de inicio
(caja blanca con borde negro + píldora negra con texto FITTS)
y lo devuelve como QIcon para la barra de título y el taskbar.
"""

from PyQt6.QtCore import QRectF, Qt
from PyQt6.QtGui import QColor, QFont, QIcon, QPainter, QPen, QPixmap


def icono_fitts(size: int = 256) -> QIcon:
    """Logo FITTS renderizado a `size` px (proporciones del mockup)."""
    px = QPixmap(size, size)
    px.fill(Qt.GlobalColor.transparent)

    p = QPainter(px)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)

    s = size / 120.0  # escala respecto al logo base de 120x100

    # ── Caja blanca con borde negro (120x100, radio 4, borde 3) ──
    grosor = max(1, round(3 * s))
    bw, bh = 120 * s - grosor, 100 * s - grosor
    bx, by = (size - bw) / 2, (size - bh) / 2

    p.setPen(QPen(QColor("#000000"), grosor))
    p.setBrush(QColor("#FFFFFF"))
    p.drawRoundedRect(QRectF(bx, by, bw, bh), 4 * s, 4 * s)

    # ── Píldora negra interior (88x42, radio 14) ──
    pw, ph = 88 * s, 42 * s
    px_c, py_c = (size - pw) / 2, (size - ph) / 2

    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#000000"))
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

    pen = QPen(QColor(color))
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
