import os
import stat
import shutil
import subprocess
import sys
import time

def remove_readonly(func, path, excinfo):
    try:
        os.chmod(path, stat.S_IWRITE)
        func(path)
    except Exception as e:
        print(f"Aviso al limpiar {path}: {e}")

def asegurar_pyinstaller():
    """Verifica si PyInstaller está disponible en el entorno de Python actual.
    Si no está instalado, intenta instalarlo automáticamente."""
    try:
        import PyInstaller
        return sys.executable
    except ImportError:
        print("PyInstaller no encontrado en el entorno actual.")
        print("Instalando PyInstaller...")
        cmd_install = [sys.executable, "-m", "pip", "install", "pyinstaller"]
        res = subprocess.run(cmd_install)
        if res.returncode != 0:
            print("[ERROR] No se pudo instalar PyInstaller automáticamente.")
            print("Por favor ejecuta manualmente: pip install pyinstaller")
            sys.exit(1)
        return sys.executable

def detectar_carpeta_escritorio():
    """Detecta la ruta del escritorio del usuario actual (estándar o OneDrive)."""
    user_home = os.path.expanduser("~")
    candidatos = [
        os.path.join(user_home, "Desktop", "FittsLab"),
        os.path.join(user_home, "OneDrive", "Escritorio", "FittsLab"),
        os.path.join(user_home, "Escritorio", "FittsLab"),
        os.path.join(user_home, "OneDrive", "Desktop", "FittsLab"),
    ]
    for cand in candidatos:
        padre = os.path.dirname(cand)
        if os.path.exists(padre):
            return cand
    return os.path.join(user_home, "Desktop", "FittsLab")

def main():
    bundle_dir = os.path.dirname(os.path.abspath(__file__))
    root_dir = os.path.dirname(bundle_dir)
    dist_dir = os.path.join(root_dir, "dist")
    build_dir = os.path.join(root_dir, "build")
    spec_file = os.path.join(root_dir, "FittsLab.spec")

    print("=" * 60)
    print("  INICIANDO PROCESO DE EMPAQUETADO FITTSLAB")
    print("=" * 60)
    print(f"Directorio raíz: {root_dir}")
    print(f"Archivo spec:    {spec_file}")

    if not os.path.exists(spec_file):
        print(f"[ERROR] No se encontró el archivo spec en: {spec_file}")
        sys.exit(1)

    print("\n1. Limpiando carpetas previas de compilación...")
    for d in [dist_dir, build_dir]:
        if os.path.exists(d):
            try:
                shutil.rmtree(d, onerror=remove_readonly)
                print(f"   - Limpiado: {os.path.basename(d)}")
            except Exception as e:
                print(f"   [!] Aviso limpiando {d}: {e}")

    # Asegurar PyInstaller disponible
    asegurar_pyinstaller()

    print("\n2. Ejecutando PyInstaller...")
    cmd = [sys.executable, "-m", "PyInstaller", "--noconfirm", spec_file]
    res = subprocess.run(cmd, cwd=root_dir)
    if res.returncode != 0:
        print(f"\n[ERROR] PyInstaller falló con código {res.returncode}")
        sys.exit(res.returncode)

    is_ci = ("--ci" in sys.argv) or ("--no-desktop" in sys.argv) or (os.environ.get("CI", "").lower() == "true")
    make_zip = ("--zip" in sys.argv)

    src_fitts = os.path.join(dist_dir, "FittsLab")
    if os.path.exists(src_fitts):
        if not is_ci and sys.platform == "win32":
            print("\n3. Verificando procesos activos...")
            subprocess.run(["taskkill", "/F", "/IM", "FittsLab.exe"], capture_output=True)
            time.sleep(1)

            target_desktop_dir = detectar_carpeta_escritorio()
            print(f"\n4. Copiando compilación a Escritorio ({target_desktop_dir})...")
            try:
                if os.path.exists(target_desktop_dir):
                    shutil.rmtree(target_desktop_dir, onerror=remove_readonly)
                shutil.copytree(src_fitts, target_desktop_dir, dirs_exist_ok=True)
                print(f"   -> Copiado con éxito a: {target_desktop_dir}")
            except Exception as e:
                print(f"   [!] Aviso al copiar al escritorio ({e}). La compilación principal sigue en:")
                print(f"       {src_fitts}")
        else:
            print("\n3. Omitiendo copia al escritorio (Modo CI / No-Desktop detectado).")

        zip_output = None
        if make_zip:
            print("\n5. Generando archivo comprimido .zip...")
            zip_base_name = os.path.join(dist_dir, "FittsLab-windows")
            zip_output = shutil.make_archive(zip_base_name, "zip", dist_dir, "FittsLab")
            print(f"   -> Archivo comprimido creado: {zip_output}")

        exe_path = os.path.join(src_fitts, "FittsLab.exe" if sys.platform == "win32" else "FittsLab")

        print("\n" + "=" * 60)
        print("  ¡EMPAQUETADO Y COMPILACIÓN COMPLETADOS CON ÉXITO!")
        print("=" * 60)
        print(f"  Ejecutable disponible en:")
        print(f"  - Dist:       {exe_path}")
        if not is_ci and sys.platform == "win32":
            target_desktop_dir = detectar_carpeta_escritorio()
            desktop_exe = os.path.join(target_desktop_dir, "FittsLab.exe")
            if os.path.exists(desktop_exe):
                print(f"  - Escritorio: {desktop_exe}")
        if zip_output and os.path.exists(zip_output):
            print(f"  - Release Zip:{zip_output}")
        print("=" * 60 + "\n")
    else:
        print("[ERROR] No se encontró la carpeta de salida generada por PyInstaller.")
        sys.exit(1)

if __name__ == "__main__":
    main()
