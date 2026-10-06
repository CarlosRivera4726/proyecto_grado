import os
import stat
import shutil
import subprocess
import sys

def remove_readonly(func, path, excinfo):
    try:
        os.chmod(path, stat.S_IWRITE)
        func(path)
    except Exception as e:
        print(f"Warning removing {path}: {e}")

def main():
    root = os.path.dirname(os.path.abspath(__file__))
    dist_dir = os.path.join(root, "dist")
    build_dir = os.path.join(root, "build")
    target_desktop_dir = r"C:\Users\ovied\OneDrive\Escritorio\FittsLab"
    
    print("Limpiando carpetas previas...")
    for d in [dist_dir, build_dir]:
        if os.path.exists(d):
            shutil.rmtree(d, onerror=remove_readonly)
            
    pyinstaller_exe = r"c:\Users\ovied\OneDrive\Escritorio\TESIS\appv2\.venv\Scripts\pyinstaller.exe"
    spec_file = os.path.join(root, "FittsLab.spec")
    
    print("Ejecutando PyInstaller...")
    cmd = [pyinstaller_exe, "--noconfirm", spec_file]
    res = subprocess.run(cmd, cwd=root)
    if res.returncode != 0:
        print(f"PyInstaller falló con código {res.returncode}")
        sys.exit(res.returncode)
        
    src_fitts = os.path.join(dist_dir, "FittsLab")
    if os.path.exists(src_fitts):
        print("Cerrando instancias previas de FittsLab.exe si están abiertas...")
        subprocess.run(["taskkill", "/F", "/IM", "FittsLab.exe"], capture_output=True)
        import time
        time.sleep(1)

        print(f"Copiando compilación a {target_desktop_dir}...")
        if os.path.exists(target_desktop_dir):
            try:
                shutil.rmtree(target_desktop_dir, onerror=remove_readonly)
            except Exception as e:
                print(f"Aviso rmtree: {e}")
        shutil.copytree(src_fitts, target_desktop_dir, dirs_exist_ok=True)
        print("¡Empaquetado y actualización completados con éxito!")
    else:
        print("Error: No se encontró la carpeta de salida generada por PyInstaller.")
        sys.exit(1)

if __name__ == "__main__":
    main()
