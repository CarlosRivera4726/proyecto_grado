"""
main.py — Punto de Entrada de la Aplicación Fitts Lab
=====================================================
Inicializador limpio de QApplication y orquestador de navegación.
"""

import os
import sys

# Si se ejecuta como script principal con un Python distinto al del .venv del proyecto, delegar al .venv
if __name__ == "__main__":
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
from PyQt6.QtGui import QFont

from view.fitts_icono import icono_fitts
from model.fitts_model import FittsModel
from viewmodel.fitts_navigation import FittsNavigationController


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("Fitts Lab")
    app.setWindowIcon(icono_fitts())
    app.setFont(QFont("Inter", 10))

    # 1. Capa de Modelo / Datos matemáticos
    modelo_global = FittsModel()

    # 2. Orquestador de Navegación Central (MVVM)
    navegador = FittsNavigationController(modelo_global)

    # 3. Mostrar la ventana principal
    navegador.showMaximized()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()

