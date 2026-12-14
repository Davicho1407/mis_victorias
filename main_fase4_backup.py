import os
from collections import defaultdict
from datetime import date, timedelta

import flet as ft
from dotenv import load_dotenv
from supabase import create_client

load_dotenv()
URL = os.getenv("SUPABASE_URL") or os.getenv("NEXT_PUBLIC_SUPABASE_URL")
KEY = os.getenv("SUPABASE_PUBLISHABLE_KEY") or os.getenv(
    "NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY"
)

if not URL or not KEY:
    raise SystemExit("Faltan SUPABASE_URL o SUPABASE_PUBLISHABLE_KEY en .env")

CATEGORIAS = [
    "DIIA", "Shorts", "Estudio", "Portafolio",
    "HolaVeci", "Entrenamiento", "Personal",
]


def main(page: ft.Page):
    page.title = "Mis Victorias"
    page.theme_mode = ft.ThemeMode.DARK
    page.padding = 18

    # Una conexión y una sesión para esta ventana de la aplicación.
    db = create_client(URL, KEY)
    usuario_id = None
    pantalla = 0
    aviso = ""

    def fecha_hoy():
        return date.today().isoformat()

    def consultar(desde, hasta):
        """Lee únicamente los registros del usuario y rango solicitado."""
        respuesta = (
            db.table("victorias")
            .select("id,fecha,titulo,categoria,es_prioridad,completada,created_at")
            .eq("user_id", usuario_id)
            .gte("fecha", desde)
            .lte("fecha", hasta)
            .order("created_at")
            .execute()
        )
        return respuesta.data or []

    def caja(titulo, contenido):
        return ft.Container(
            content=ft.Column(
                controls=[ft.Text(titulo, size=17, weight=ft.FontWeight.BOLD), *contenido],
                spacing=10,
            ),
            bgcolor="#202936",
            padding=16,
            border_radius=14,
        )

    def cabecera(subtitulo):
        return [
            ft.Text("MIS VICTORIAS", size=27, weight=ft.FontWeight.BOLD),
            ft.Text(subtitulo, color="#AAB7C5"),
        ]

    def casilla(victoria):
        """Una tarea con estado persistente y botón para priorizarla."""
        item_id = victoria["id"]
        principal = victoria["es_prioridad"]
        nombre = victoria["titulo"]
        return ft.Container(
            content=ft.Column(
                controls=[
                    ft.Checkbox(
                        label=nombre,
                        value=victoria["completada"],
                        on_change=lambda e, id_tarea=item_id: cambiar_estado(
                            id_tarea, bool(e.control.value)
                        ),
                    ),
                    ft.Row(
                        controls=[
                            ft.Text(
                                victoria["categoria"],
                                size=12,
                                color="#AAB7C5",
                            ),
                            ft.Button(
                                content="★ Principal" if principal else "☆ Priorizar",
                                on_click=lambda e, id_tarea=item_id, nuevo=not principal:
                                    cambiar_prioridad(id_tarea, nuevo),
                            ),
                        ],
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        wrap=True,
                    ),
                ],
                spacing=2,
            ),
            bgcolor="#293544",
            border_radius=10,
            padding=8,
        )

    def cambiar_estado(item_id, completada):
        nonlocal aviso
        try:
            (
                db.table("victorias")
                .update({"completada": completada})
                .eq("id", item_id)
                .eq("user_id", usuario_id)
                .execute()
            )
            aviso = "Victoria actualizada en Supabase."
        except Exception as error:
            aviso = f"No se pudo actualizar la tarea: {error}"
        render_app()

    def cambiar_prioridad(item_id, nueva_prioridad):
        nonlocal aviso
        try:
            tareas = consultar(fecha_hoy(), fecha_hoy())
            cantidad = sum(1 for t in tareas if t["es_prioridad"])
            if nueva_prioridad and cantidad >= 3:
                aviso = "Ya tienes 3 prioridades. Desmarca una antes de cambiar."
            else:
                (
                    db.table("victorias")
                    .update({"es_prioridad": nueva_prioridad})
                    .eq("id", item_id)
                    .eq("user_id", usuario_id)
                    .execute()
                )
                aviso = "Prioridades actualizadas."
        except Exception as error:
            aviso = f"No se pudo actualizar la prioridad: {error}"
        render_app()

    def vista_hoy():
        tareas = consultar(fecha_hoy(), fecha_hoy())
        principales = [t for t in tareas if t["es_prioridad"]]
        extras = [t for t in tareas if not t["es_prioridad"]]
        hechas_principales = sum(t["completada"] for t in principales)
        hechas_extras = sum(t["completada"] for t in extras)

        entrada = ft.TextField(
            label="Victoria concreta",
            hint_text="Ej. Publicar un carrusel de DIIA",
            max_length=160,
        )
        categoria = ft.Dropdown(
            label="Área",
            value="DIIA",
            options=[ft.DropdownOption(key=c, text=c) for c in CATEGORIAS],
        )
        es_principal = ft.Checkbox(label="Marcar como prioridad principal")

        def crear(e):
            nonlocal aviso
            nombre = (entrada.value or "").strip()
            if not nombre:
                aviso = "Escribe una victoria concreta antes de guardar."
                render_app()
                return
            if es_principal.value and len(principales) >= 3:
                aviso = "Ya tienes 3 prioridades. Puedes añadirla como adicional."
                render_app()
                return
            try:
                (
                    db.table("victorias")
                    .insert({
                        "fecha": fecha_hoy(),
                        "titulo": nombre,
                        "categoria": categoria.value or "Personal",
                        "es_prioridad": bool(es_principal.value),
                        "completada": False,
                    })
                    .execute()
                )
                aviso = "Nueva victoria guardada."
            except Exception as error:
                aviso = f"No se pudo guardar: {error}"
            render_app()

        contenido = [
            *cabecera(f"Enfoque del día · {fecha_hoy()}"),
            caja("Mis 3 prioridades", [
                ft.Text(f"{hechas_principales}/3 victorias principales completadas"),
                ft.ProgressBar(value=hechas_principales / 3),
                *(casilla(t) for t in principales),
                *([ft.Text("Aún no elegiste prioridades.")] if not principales else []),
                ft.Text(
                    "Tres prioridades completadas: objetivo diario conseguido."
                    if hechas_principales == 3
                    else "Elige hasta tres resultados que realmente importen hoy.",
                    size=12,
                    color="#8DDBAE",
                ),
            ]),
            caja(f"Victorias adicionales ({hechas_extras}/{len(extras)})", [
                *(casilla(t) for t in extras),
                *([ft.Text("Todavía no tienes tareas adicionales.")]
                  if not extras else []),
            ]),
            caja("Añadir una victoria", [
                entrada,
                categoria,
                es_principal,
                ft.Button(content="Guardar victoria", on_click=crear),
            ]),
        ]
        return contenido

    def vista_areas():
        tareas = consultar(fecha_hoy(), fecha_hoy())
        grupos = defaultdict(list)
        for tarea in tareas:
            grupos[tarea["categoria"]].append(tarea)
        contenido = [*cabecera("Tus actividades organizadas por área")]
        if not grupos:
            contenido.append(ft.Text("Agrega tu primera actividad desde la pantalla Hoy."))
        for nombre in sorted(grupos):
            items = grupos[nombre]
            hechas = sum(t["completada"] for t in items)
            contenido.append(caja(f"{nombre}: {hechas}/{len(items)}", [
                *(casilla(t) for t in items),
            ]))
        return contenido

    def vista_semana():
        fin = date.today()
        inicio = fin - timedelta(days=6)
        tareas = consultar(inicio.isoformat(), fin.isoformat())
        completas = sum(t["completada"] for t in tareas)
        porcentaje = completas / len(tareas) if tareas else 0
        por_fecha = defaultdict(list)
        for tarea in tareas:
            por_fecha[tarea["fecha"]].append(tarea)

        contenido = [
            *cabecera("Resumen de los últimos 7 días, incluido hoy"),
            caja("Progreso semanal", [
                ft.Text(f"{completas} de {len(tareas)} victorias completadas"),
                ft.ProgressBar(value=porcentaje),
                ft.Text(f"Avance: {porcentaje:.0%}"),
            ]),
        ]
        for indice in range(7):
            dia = inicio + timedelta(days=indice)
            tareas_dia = por_fecha.get(dia.isoformat(), [])
            realizadas = sum(t["completada"] for t in tareas_dia)
            fraccion = realizadas / len(tareas_dia) if tareas_dia else 0
            contenido.append(caja(dia.strftime("%d/%m/%Y"), [
                ft.Text(f"{realizadas} de {len(tareas_dia)} realizadas"),
                ft.ProgressBar(value=fraccion),
            ]))
        contenido.append(ft.Text(
            "Nota: aquí se cuentan tareas registradas, no horas trabajadas. "
            "Los días sin tareas aparecen como 0 de 0.",
            color="#AAB7C5",
            size=12,
        ))
        return contenido

    def cerrar_sesion(e):
        nonlocal usuario_id, aviso, pantalla
        try:
            db.auth.sign_out()
            usuario_id = None
            pantalla = 0
            aviso = ""
            render_login()
        except Exception as error:
            aviso = f"No se pudo cerrar la sesión: {error}"
            render_app()

    def cambiar_pantalla(e):
        nonlocal pantalla, aviso
        pantalla = e.control.selected_index
        aviso = ""
        render_app()

    def render_app():
        nonlocal aviso
        if usuario_id is None:
            render_login()
            return
        page.navigation_bar = ft.NavigationBar(
            selected_index=pantalla,
            destinations=[
                ft.NavigationBarDestination(icon=ft.Icons.TODAY, label="Hoy"),
                ft.NavigationBarDestination(icon=ft.Icons.GRID_VIEW, label="Áreas"),
                ft.NavigationBarDestination(icon=ft.Icons.BAR_CHART, label="Semana"),
            ],
            on_change=cambiar_pantalla,
        )
        try:
            if pantalla == 0:
                contenido = vista_hoy()
            elif pantalla == 1:
                contenido = vista_areas()
            else:
                contenido = vista_semana()
        except Exception as error:
            contenido = [ft.Text(f"No se pudieron cargar las victorias: {error}")]

        if aviso:
            contenido.insert(2, ft.Text(aviso, color="#8DDBAE"))

        contenido.append(ft.Button(content="Cerrar sesión", on_click=cerrar_sesion))
        page.clean()
        page.add(ft.Column(controls=contenido, expand=True, scroll=ft.ScrollMode.AUTO))
        page.update()

    def render_login():
        nonlocal aviso
        page.navigation_bar = None
        email = ft.TextField(label="Correo electrónico")
        password = ft.TextField(
            label="Contraseña", password=True, can_reveal_password=True
        )

        def entrar(e):
            nonlocal usuario_id, aviso
            try:
                respuesta = db.auth.sign_in_with_password({
                    "email": (email.value or "").strip(),
                    "password": password.value or "",
                })
                usuario_id = respuesta.user.id
                password.value = ""
                aviso = ""
                render_app()
            except Exception as error:
                aviso = f"No fue posible iniciar sesión: {error}"
                render_login()

        controles = [
            *cabecera("Tus avances, un día a la vez"),
            email,
            password,
            ft.Button(content="Iniciar sesión", on_click=entrar),
        ]
        if aviso:
            controles.append(ft.Text(aviso, color="#FFB4AB"))
        page.clean()
        page.add(ft.Column(controls=controles, spacing=16, expand=True))
        page.update()

    render_login()


if __name__ == "__main__":
    ft.run(main)
