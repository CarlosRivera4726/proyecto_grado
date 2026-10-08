"""
crear_super_tester.py — Script CLI para registrar o promover un Super Tester en MongoDB Atlas
=============================================================================================
Uso interactivo:
    py crear_super_tester.py

Uso con argumentos:
    py crear_super_tester.py --usuario admin --password secret --nombre "Super Admin" --correo admin@correo.com

Para promover un tester ya existente:
    py crear_super_tester.py --promover nombre_usuario
"""

import sys
import argparse
import getpass

try:
    import db.fitts_db as fitts_db
except ImportError:
    print("[ERROR] No se pudo importar el módulo db.fitts_db. Asegúrate de ejecutar desde la raíz del proyecto.")
    sys.exit(1)


def main():
    parser = argparse.ArgumentParser(description="Herramienta para crear o promover un Super Tester en Fitts Lab.")
    parser.add_argument("--usuario", "-u", type=str, help="Nombre de usuario del Super Tester")
    parser.add_argument("--password", "-p", type=str, help="Contraseña (mínimo 4 caracteres)")
    parser.add_argument("--nombre", "-n", type=str, default="", help="Nombre completo")
    parser.add_argument("--correo", "-c", type=str, default="", help="Correo electrónico")
    parser.add_argument("--promover", type=str, help="Promover un tester existente a Super Tester indicando su nombre de usuario")

    args = parser.parse_args()

    print("=" * 60)
    print("      FITTS LAB — GESTIÓN DE SUPER TESTER (ADMIN)")
    print("=" * 60)

    # Modo Promoción
    if args.promover:
        usuario_prom = args.promover.strip().lower()
        try:
            exito = fitts_db.actualizar_rol_tester(usuario_prom, "super_tester")
            if exito:
                print(f"[ÉXITO] El usuario '{usuario_prom}' ha sido promovido a 'super_tester' exitosamente.")
            else:
                print(f"[AVISO] No se realizaron cambios. Verifica si el usuario '{usuario_prom}' existe.")
        except Exception as e:
            print(f"[ERROR] No se pudo promover el usuario: {e}")
        return

    # Modo Creación
    usuario = args.usuario
    password = args.password
    nombre = args.nombre
    correo = args.correo

    if not usuario:
        usuario = input("Ingrese nombre de usuario (ej: admin): ").strip()

    if not password:
        password = getpass.getpass("Ingrese contraseña: ").strip()

    if not nombre and not args.usuario:
        nombre = input("Ingrese nombre completo (opcional): ").strip()

    if not correo:
        correo = input("Ingrese correo electrónico: ").strip()
        if not correo or "@" not in correo:
            print("\n[ERROR] El correo electrónico es obligatorio y debe contener @.")
            sys.exit(1)

    try:
        resultado = fitts_db.registrar_tester(
            usuario=usuario,
            contrasena=password,
            nombre=nombre,
            correo=correo,
            rol="super_tester",
            creado_por="consola_cli"
        )
        print("\n" + "-" * 60)
        print("  ¡SUPER TESTER CREADO SATISFACTORIAMENTE!")
        print("-" * 60)
        print(f"  Usuario : {resultado.get('usuario')}")
        print(f"  Nombre  : {resultado.get('nombre')}")
        print(f"  Correo  : {resultado.get('correo') or '(ninguno)'}")
        print(f"  Rol     : {resultado.get('rol')}")
        print(f"  ID      : {resultado.get('_id')}")
        print("-" * 60)
        print("Ya puedes iniciar sesión como Super Tester en la aplicación.\n")
    except Exception as e:
        print(f"\n[ERROR] No se pudo registrar el Super Tester: {e}\n")
        sys.exit(1)


if __name__ == "__main__":
    main()
