"""
main.py — Punto de Entrada de la Aplicación Fitts Lab
=====================================================
Inicializador limpio de QApplication y orquestador de navegación.
"""

import os
import sys

# Si se ejecuta como script principal con un Python distinto al del .venv del proyecto, delegar al .venv
if __name__ == "__main__":
    if not getattr(sys, "frozen", False):
        posibles_venvs = [
            os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".venv", "Scripts", "python.exe")),
            os.path.abspath(os.path.join(os.path.dirname(__file__), ".venv", "Scripts", "python.exe"))
        ]
        for venv_py in posibles_venvs:
            if os.path.exists(venv_py) and sys.executable.lower() != venv_py.lower():
                import subprocess
                res = subprocess.run([venv_py, os.path.abspath(__file__)] + sys.argv[1:])
                sys.exit(res.returncode)


try:
    from PyQt6.QtWebEngineWidgets import QWebEngineView
except ImportError:
    pass


from PyQt6.QtWidgets import QApplication
from PyQt6.QtGui import QFont, QFontDatabase

from view.fitts_icono import icono_fitts
from model.fitts_model import FittsModel
from viewmodel.fitts_navigation import FittsNavigationController


def _registrar_fuentes():
    """Registra la familia Inter (empaquetada en assets/fonts) para que QSS
    y QFont la resuelvan siempre, sin depender del sistema operativo."""
    base_dir = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    dir_fuentes = os.path.join(base_dir, "assets", "fonts")
    if not os.path.isdir(dir_fuentes):
        dir_fuentes = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "fonts")
    if not os.path.isdir(dir_fuentes):
        return
    for nombre in os.listdir(dir_fuentes):
        if nombre.lower().endswith((".otf", ".ttf")):
            QFontDatabase.addApplicationFont(os.path.join(dir_fuentes, nombre))


def _precalentar_mongo():
    """Abre la conexión a MongoDB en segundo plano para que el primer
    login/carga no pague el costo de DNS SRV + TLS + creación de índices."""
    import threading
    def _worker():
        try:
            import db.fitts_db as fitts_db
            fitts_db.conectar()
        except Exception:
            pass
    threading.Thread(target=_worker, daemon=True).start()


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("Fitts Lab")
    app.setWindowIcon(icono_fitts())
    _registrar_fuentes()
    app.setFont(QFont("Inter", 10))
    _precalentar_mongo()

    # 1. Capa de Modelo / Datos matemáticos
    modelo_global = FittsModel()

    # 2. Orquestador de Navegación Central (MVVM)
    navegador = FittsNavigationController(modelo_global)

    # 3. Mostrar la ventana principal
    navegador.showMaximized()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()

