"""
model/fitts_heatmap.py — Generador de Mapas de Calor Gaussiano
==============================================================
Procesa la trayectoria del cursor registrada durante una tarea de Fitts,
interpola los puntos de movimiento rápido y calcula la matriz de calor
gaussiana ponderada por el tiempo de permanencia (dwell time),
generando una imagen compuesta lista para reportes PDF y visualización.
"""

import math
import os
import tempfile
import numpy as np
from PIL import Image
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QPixmap


def componer_heatmap_png(pixmap_base: QPixmap, heatmap_data_url: str, crop: tuple | None = None) -> str:
    """
    Compone el PNG del mapa de calor (dataURL generado en JS, estilo
    dcmox/heatmapper) sobre la captura de la página y guarda el resultado.
    El heatmap viene a tamaño de página completa en CSS px (coordenadas de
    documento) y la captura es SOLO el viewport visible (sin redimensionar la
    página). Si `crop` es (sx, sy, sw, sh) — la región visible del documento
    en CSS px — se recorta el heatmap a esa zona antes de componer, de modo
    que el solapamiento térmico coincide con lo que ve la cámara. Devuelve la
    ruta del PNG temporal, o None si falla.
    """
    if not heatmap_data_url or not isinstance(heatmap_data_url, str):
        return None
    if not heatmap_data_url.startswith("data:image"):
        return None
    if not pixmap_base or pixmap_base.isNull():
        return None

    try:
        import base64
        from PyQt6.QtCore import QRect
        from PyQt6.QtGui import QPixmap, QPainter

        datos = base64.b64decode(heatmap_data_url.split(',', 1)[1])
        hm = QPixmap()
        if not hm.loadFromData(datos, "PNG") or hm.isNull():
            return None

        if crop and len(crop) == 4:
            sx, sy = max(0, int(crop[0])), max(0, int(crop[1]))
            sw, sh = max(1, int(crop[2])), max(1, int(crop[3]))
            hm = hm.copy(QRect(sx, sy, sw, sh))
            if hm.isNull():
                return None

        w, h = pixmap_base.width(), pixmap_base.height()
        hm_escalado = hm.scaled(
            w, h,
            Qt.AspectRatioMode.IgnoreAspectRatio,
            Qt.TransformationMode.SmoothTransformation
        )

        resultado = QPixmap(pixmap_base)
        resultado.setDevicePixelRatio(1.0)
        painter = QPainter(resultado)
        painter.drawPixmap(0, 0, hm_escalado)
        painter.end()

        fd, path = tempfile.mkstemp(suffix='.png', prefix='heatmap_js_')
        os.close(fd)
        if resultado.save(path, "PNG"):
            return path
        return None
    except Exception as e:
        print("[fitts_heatmap] Error componiendo heatmap JS:", e)
        return None


def interpolar_trayectoria(trayectoria: list, paso_px: float = 4.0) -> list:
    """
    Subdivide segmentos de trayectoria rápida cada `paso_px` píxeles para
    evitar saltos discretos o puntos aislados en movimientos veloces del mouse.
    Soporta diccionarios {'x', 'y', 't'} o tuplas (x, y, dt).
    Devuelve lista de tuplas: (x, y, dt_segmento).
    """
    if not trayectoria or len(trayectoria) < 2:
        return []

    puntos = []
    for pt in trayectoria:
        if isinstance(pt, dict):
            px = pt.get("page_x", pt.get("x", 0))
            py = pt.get("page_y", pt.get("y", 0))
            puntos.append((float(px), float(py), float(pt.get("t", 0.0))))
        elif isinstance(pt, (list, tuple)):
            puntos.append((float(pt[0]), float(pt[1]), float(pt[2]) if len(pt) > 2 else 0.0))

    interpolada = []
    for i in range(len(puntos) - 1):
        x0, y0, t0 = puntos[i]
        x1, y1, t1 = puntos[i + 1]
        dist_seg = math.hypot(x1 - x0, y1 - y0)
        n_sub = max(1, int(dist_seg / paso_px))
        dt_total = max(0.001, t1 - t0)
        tiempo_segmento = dt_total / n_sub

        for j in range(n_sub):
            factor = j / n_sub
            interpolada.append((
                x0 + (x1 - x0) * factor,
                y0 + (y1 - y0) * factor,
                tiempo_segmento,
            ))

    interpolada.append((puntos[-1][0], puntos[-1][1], 0.0))
    return interpolada


def generar_mapa_calor(pixmap_base: QPixmap, trayectoria: list, max_ancho: int = 800) -> str:
    """
    Genera un mapa de calor gaussiano alpha-compuesto sobre `pixmap_base`
    usando la `trayectoria` proporcionada.
    Devuelve la ruta absoluta al archivo PNG temporal generado, o None si falla.
    """
    if not pixmap_base or pixmap_base.isNull() or not trayectoria or len(trayectoria) < 2:
        return None

    try:
        puntos_interpolados = interpolar_trayectoria(trayectoria)
        if not puntos_interpolados:
            return None

        orig_w = pixmap_base.width()
        orig_h = pixmap_base.height()
        scale = min(1.0, float(max_ancho) / max(1, orig_w))
        w = max(1, int(orig_w * scale))
        h = max(1, int(orig_h * scale))

        heat = np.zeros((h, w), dtype=np.float64)
        radio = max(15, int(45 * scale))

        for px_orig, py_orig, dt in puntos_interpolados:
            px = px_orig * scale
            py = py_orig * scale

            cx, cy = int(px), int(py)
            x0 = max(0, cx - radio)
            x1 = min(w, cx + radio + 1)
            y0 = max(0, cy - radio)
            y1 = min(h, cy + radio + 1)

            if x0 >= x1 or y0 >= y1:
                continue

            sigma = radio / 2.0
            denom = 2.0 * (sigma ** 2)

            for yy in range(y0, y1):
                for xx in range(x0, x1):
                    d2 = (xx - cx) ** 2 + (yy - cy) ** 2
                    if d2 <= radio * radio:
                        heat[yy, xx] += dt * math.exp(-d2 / denom)

        max_val = heat.max()
        if max_val <= 0:
            return None

        heat /= max_val

        # Preparar imagen base escalada
        img_scaled = pixmap_base.scaled(
            w, h,
            Qt.AspectRatioMode.IgnoreAspectRatio,
            Qt.TransformationMode.SmoothTransformation
        )
        qimg = img_scaled.toImage().convertToFormat(img_scaled.toImage().Format.Format_RGBA8888)
        ptr = qimg.bits()
        ptr.setsize(qimg.sizeInBytes())
        bg_arr = np.frombuffer(ptr, dtype=np.uint8).reshape((h, w, 4)).copy()

        # Construir capa de calor con rampa de color (Azul -> Cian -> Verde -> Amarillo -> Rojo)
        overlay = np.zeros((h, w, 4), dtype=np.uint8)
        for yy in range(h):
            for xx in range(w):
                v = heat[yy, xx]
                if v < 0.005:
                    continue

                if v < 0.25:
                    # Azul a Cian
                    t = v / 0.25
                    r_c = 0
                    g_c = int(255 * t)
                    b_c = 255
                elif v < 0.5:
                    # Cian a Verde
                    t = (v - 0.25) / 0.25
                    r_c = 0
                    g_c = 255
                    b_c = int(255 * (1.0 - t))
                elif v < 0.75:
                    # Verde a Amarillo
                    t = (v - 0.5) / 0.25
                    r_c = int(255 * t)
                    g_c = 255
                    b_c = 0
                else:
                    # Amarillo a Rojo
                    t = (v - 0.75) / 0.25
                    r_c = 255
                    g_c = int(255 * (1.0 - t))
                    b_c = 0

                alpha = int(min(220, 80 + 175 * v))
                overlay[yy, xx] = [r_c, g_c, b_c, alpha]

        bg_pil = Image.fromarray(bg_arr, 'RGBA')
        ov_pil = Image.fromarray(overlay, 'RGBA')
        res_pil = Image.alpha_composite(bg_pil, ov_pil)

        fd, path = tempfile.mkstemp(suffix='.png', prefix='heatmap_fitts_')
        os.close(fd)
        res_pil.save(path, format='PNG')
        return path

    except Exception as e:
        print("[fitts_heatmap] Error generando mapa de calor:", e)
        return None
