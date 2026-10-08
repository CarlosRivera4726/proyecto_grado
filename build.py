"""
build.py — Script para compilar y empaquetar FittsLab.
Invoca el proceso de empaquetado modularizado en bundle/build_app.py.
"""
import os
import subprocess
import sys

def main():
    root_dir = os.path.dirname(os.path.abspath(__file__))
    bundle_script = os.path.join(root_dir, "bundle", "build_app.py")

    if not os.path.exists(bundle_script):
        print(f"[ERROR] No se encontró el script de empaquetado en: {bundle_script}")
        sys.exit(1)

    cmd = [sys.executable, bundle_script] + sys.argv[1:]
    res = subprocess.run(cmd, cwd=root_dir)
    sys.exit(res.returncode)

if __name__ == "__main__":
    main()
