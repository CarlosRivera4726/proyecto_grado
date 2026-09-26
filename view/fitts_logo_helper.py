"""
view/fitts_logo_helper.py — Gestor Dinámico del Logo de la Aplicación
====================================================================
Gestiona la resolución del logo de la aplicación con:
1. Fallback local inmediato desde `assets/logo/` (sin esperas ni parpadeos).
2. Carga dinámica en segundo plano (QThread) desde MongoDB.
3. Actualización suave del widget QLabel al recibir datos de MongoDB.
"""

import sys
from pathlib import Path
from PyQt6.QtCore import QThread, pyqtSignal, Qt
from PyQt6.QtGui import QPixmap, QIcon

# Directorio base del proyecto y carpeta del logo local
_ROOT_DIR = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
_LOGO_DIR = _ROOT_DIR / "assets" / "logo"
if not _LOGO_DIR.exists():
    _LOGO_DIR = Path(__file__).resolve().parent.parent / "assets" / "logo"


def obtener_ruta_logo_local() -> Path | None:
    """Busca y retorna la ruta del logo en assets/logo/ si existe."""
    if not _LOGO_DIR.exists():
        return None

    # Prioridad exacta: logo.png
    exacto = _LOGO_DIR / "logo.png"
    if exacto.exists():
        return exacto

    # Alternativas comunes en assets/logo/
    for ext in ("*.png", "*.jpg", "*.jpeg", "*.webp", "*.svg"):
        archivos = list(_LOGO_DIR.glob(ext))
        if archivos:
            return archivos[0]

    return None


def obtener_pixmap_local(max_w: int = 190, max_h: int = 120) -> QPixmap | None:
    """Carga de forma inmediata el logo desde assets/logo/ escalado suavemente."""
    ruta = obtener_ruta_logo_local()
    if not ruta or not ruta.exists():
        return None

    px = QPixmap(str(ruta))
    if px.isNull():
        return None

    if max_w > 0 and max_h > 0:
        return px.scaled(
            max_w,
            max_h,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
    return px


def obtener_ruta_logo_ux() -> "Path | None":
    """Ruta del segundo logo de inicio (assets/logo/logo_ux.png)."""
    exacto = _LOGO_DIR / "logo_ux.png"
    return exacto if exacto.exists() else None


def _cargar_pixmap(ruta, max_w: int, max_h: int) -> "QPixmap | None":
    if not ruta or not ruta.exists():
        return None
    px = QPixmap(str(ruta))
    if px.isNull():
        return None
    if max_w > 0 and max_h > 0:
        return px.scaled(
            max_w, max_h,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
    return px


def obtener_pixmap_logo_ux(max_w: int = 190, max_h: int = 120) -> "QPixmap | None":
    """Carga el segundo logo de inicio (logo_ux.png) escalado suavemente."""
    return _cargar_pixmap(obtener_ruta_logo_ux(), max_w, max_h)


def obtener_ruta_icono_local() -> Path | None:
    """Busca la imagen del icono de la aplicación (assets/logo/icono.png)."""
    exacto = _LOGO_DIR / "icono.png"
    if exacto.exists():
        return exacto
    return obtener_ruta_logo_local()


def obtener_pixmap_icono(max_w: int = 190, max_h: int = 120) -> QPixmap | None:
    """Carga la imagen del icono (icono.png) escalada suavemente."""
    ruta = obtener_ruta_icono_local()
    if not ruta or not ruta.exists():
        return None

    px = QPixmap(str(ruta))
    if px.isNull():
        return None

    if max_w > 0 and max_h > 0:
        return px.scaled(
            max_w,
            max_h,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
    return px


def obtener_icono_app(size: int = 256) -> QIcon | None:
    """Retorna un QIcon basado en el icono (icono.png) o el logo local."""
    px = obtener_pixmap_icono(size, size)
    if px and not px.isNull():
        return QIcon(px)
    return None


class LogoAsyncWorker(QThread):
    """
    Hilo en segundo plano para consultar MongoDB sin bloquear la UI.
    Si Mongo responde con una imagen válida, emite `logo_cargado(QPixmap)`.
    Si hay timeout o falla de red, termina silenciosamente sin alterar la UI.
    """
    logo_cargado = pyqtSignal(QPixmap)

    def __init__(self, max_w: int = 190, max_h: int = 120, parent=None):
        super().__init__(parent)
        self.max_w = max_w
        self.max_h = max_h

    def run(self):
        try:
            import db.fitts_db as fitts_db
            # Intentar obtener logo desde MongoDB (timeout corto de 2.5s)
            raw_bytes = fitts_db.obtener_logo_app(timeout_ms=2500)

            # Mantener MongoDB sincronizado con el logo local empaquetado
            ruta_local = obtener_ruta_logo_local()
            if ruta_local:
                try:
                    with open(ruta_local, "rb") as f:
                        bytes_local = f.read()
                except Exception:
                    bytes_local = None
                if bytes_local and raw_bytes != bytes_local:
                    ext = ruta_local.suffix.replace(".", "") or "png"
                    fitts_db.guardar_logo_app(bytes_local, formato=ext)
                    raw_bytes = bytes_local

            # Si la base de datos está conectada pero aún no tenía el logo, sembrarlo
            if not raw_bytes:
                if ruta_local:
                    fitts_db.asegurar_logo_en_db(str(ruta_local))
                    raw_bytes = fitts_db.obtener_logo_app(timeout_ms=2000)

            if raw_bytes:
                px = QPixmap()
                if px.loadFromData(raw_bytes) and not px.isNull():
                    if self.max_w > 0 and self.max_h > 0:
                        px_scaled = px.scaled(
                            self.max_w,
                            self.max_h,
                            Qt.AspectRatioMode.KeepAspectRatio,
                            Qt.TransformationMode.SmoothTransformation,
                        )
                    else:
                        px_scaled = px
                    self.logo_cargado.emit(px_scaled)
        except Exception:
            # Fallo silencioso: la interfaz ya tiene el logo de fallback
            pass


def configurar_logo_dinamico(
    label,
    max_w: int = 190,
    max_h: int = 120,
    parent_widget=None,
) -> LogoAsyncWorker | None:
    """
    Aplica el logo dinámico a un QLabel:
    1. Carga INMEDIATAMENTE el logo local desde assets/logo/ (0 ms de espera).
    2. Lanza un worker asíncrono para consultar MongoDB.
    3. Si Mongo devuelve el logo, actualiza suavemente el pixmap del QLabel.
    """
    if label is None:
        return None

    # Paso 1: Fallback local inmediato
    px_local = obtener_pixmap_local(max_w, max_h)
    if px_local and not px_local.isNull():
        label.setPixmap(px_local)

    # Paso 2: Consulta asíncrona a MongoDB
    padre = parent_widget or label
    worker = LogoAsyncWorker(max_w, max_h, parent=padre)

    def _actualizar_pixmap(px: QPixmap):
        if not px.isNull() and label:
            label.setPixmap(px)

    worker.logo_cargado.connect(_actualizar_pixmap)

    # Almacenar referencia en el widget para evitar recolección por GC de Python
    padre._logo_worker = worker
    worker.start()

    return worker
