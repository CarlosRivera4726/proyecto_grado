"""
Fitts Lab — Notificaciones toast
================================
Avisos flotantes sin botones: aparecen en la esquina superior derecha
(y = 100), se mantienen 4 segundos y se desvanecen suavemente.
    verde  (EXITO) → éxito
    rojo   (ERROR) → error / advertencia
Solo se muestra un toast a la vez.
"""

from PyQt6.QtCore import Qt, QTimer, QPropertyAnimation, QEasingCurve, pyqtSignal, QObject
from PyQt6.QtWidgets import QLabel, QGraphicsOpacityEffect
from PyQt6.QtGui import QFont

from config.theme import EXITO, ERROR


class _Puente(QObject):
    """Mueve el cierre del toast al hilo de la interfaz (Qt)."""
    hecho = pyqtSignal()


_puente = _Puente()


def mostrar_toast(parent, mensaje: str, exito: bool = True):
    """Muestra un toast sobre la ventana `parent`.

    Para que la ventana aparezca, QApplication debe estar creado y la
    ventana principal en primer plano. Es seguro llamarlo desde
    cualquier hilo.
    """
    if not parent:
        return
    ventana = getattr(parent, "window", None)
    if callable(ventana):
        ventana = ventana()
    else:
        ventana = parent
    if not ventana or not ventana.isVisible():
        return

    try:
        QTimer.singleShot(
            0, lambda: _mostrar_ahora(ventana, str(mensaje), bool(exito)))
    except RuntimeError:
        pass


def _detener(toast):
    """Detiene animaciones del toast sin disparar callbacks."""
    for attr in ("_anim_ini", "_anim_fin"):
        anim = getattr(toast, attr, None)
        if anim is not None:
            try:
                anim.stop()
                anim.finished.disconnect()
            except Exception:
                pass
            anim.deleteLater()


def _mostrar_ahora(ventana, mensaje: str, exito: bool):
    """Crea/reemplaza el toast sobre `ventana`."""
    antiguo = ventana.findChild(QLabel, "_toast_flotante")
    if antiguo is not None:
        _detener(antiguo)
        antiguo.hide()
        antiguo.deleteLater()

    toast = QLabel(mensaje, ventana)
    toast.setObjectName("_toast_flotante")
    toast.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

<<<<<<< HEAD:view/fitts_toast.py
    if exito:
        fondo = "#064E3B"
        borde_color = "#10B981"
        texto_color = "#ECFDF5"
        icono = "✓  "
    else:
        fondo = "#7F1D1D"
        borde_color = "#EF4444"
        texto_color = "#FEF2F2"
        icono = "⚠  "

    if not mensaje.startswith("✓") and not mensaje.startswith("⚠") and not mensaje.startswith("✗"):
        toast.setText(f"{icono}{mensaje}")

=======
    fondo = EXITO if exito else ERROR
>>>>>>> dev-juan:fitts_toast.py
    toast.setStyleSheet(
        f"background-color: {fondo};"
        f"color: {texto_color};"
        f"border: 1.5px solid {borde_color};"
        "border-radius: 10px;"
        "padding: 12px 18px;"
    )
    fuente = QFont("Inter", 11)
    fuente.setBold(True)
    toast.setFont(fuente)
    toast.setWordWrap(True)
    toast.setMaximumWidth(500)
    toast.adjustSize()

    borde = 16
    toast.move(ventana.width() - toast.width() - borde, 80)
    toast.show()
    toast.raise_()


    effect = QGraphicsOpacityEffect(toast)
    toast.setGraphicsEffect(effect)

    anim_ini = QPropertyAnimation(effect, b"opacity", toast)
    anim_ini.setDuration(400)
    anim_ini.setStartValue(0.0)
    anim_ini.setEndValue(1.0)
    anim_ini.setEasingCurve(QEasingCurve.Type.OutCubic)
    toast._anim_ini = anim_ini
    anim_ini.start()

    def _cerrar():
        # Si otro toast reemplazó a este, ya no hay nada que hacer
        try:
            if not toast.isVisible():
                return
        except RuntimeError:
            return
        toast._anim_ini.stop()
        eff = toast.graphicsEffect()
        if eff is None:
            eff = QGraphicsOpacityEffect(toast)
            toast.setGraphicsEffect(eff)
        anim_fin = QPropertyAnimation(eff, b"opacity", toast)
        anim_fin.setDuration(400)
        anim_fin.setStartValue(1.0)
        anim_fin.setEndValue(0.0)
        anim_fin.setEasingCurve(QEasingCurve.Type.InCubic)

        toast._anim_fin = anim_fin
        anim_fin.finished.connect(toast.deleteLater)
        anim_fin.start()

    QTimer.singleShot(4000, _cerrar)