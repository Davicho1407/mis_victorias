
import os
from getpass import getpass
from datetime import date

from dotenv import load_dotenv
from supabase import create_client

load_dotenv()

url = os.getenv("NEXT_PUBLIC_SUPABASE_URL")
key = os.getenv("NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY")

if not url or not key:
    raise SystemExit("Faltan datos en el archivo .env")

db = create_client(url, key)

print("MIS VICTORIAS - SUPABASE")
print("1. Registrar usuario")
print("2. Iniciar sesión")

opcion = input("Selecciona una opción: ").strip()
correo = input("Correo electrónico: ").strip()
clave = getpass("Contraseña: ")

try:
    if opcion == "1":
        respuesta = db.auth.sign_up({
            "email": correo,
            "password": clave,
        })

        if respuesta.session is None:
            print("Revisa tu correo y confirma tu cuenta.")
            raise SystemExit()

    elif opcion == "2":
        respuesta = db.auth.sign_in_with_password({
            "email": correo,
            "password": clave,
        })

    else:
        raise SystemExit("Opción no válida.")

    usuario = respuesta.user
    print("Sesión iniciada:", usuario.email)

    hoy = date.today().isoformat()

    # Guardar nuestra primera victoria
    db.table("victorias").insert({
        "fecha": hoy,
        "titulo": "Conectar Python con Supabase",
        "categoria": "Estudio",
        "es_prioridad": True,
        "completada": True,
    }).execute()

    # Leer las victorias registradas
    resultado = (
        db.table("victorias")
        .select("titulo, categoria, completada")
        .eq("fecha", hoy)
        .execute()
    )

    print("\nVICTORIAS DE HOY:")

    for victoria in resultado.data:
        estado = "HECHO" if victoria["completada"] else "PENDIENTE"
        print(f"[{estado}] {victoria['titulo']}")

except Exception as error:
    print("Error:", error)
