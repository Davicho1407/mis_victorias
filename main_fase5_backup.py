import os
from collections import defaultdict
from datetime import date, datetime, timezone

import flet as ft
from dotenv import load_dotenv
from supabase import create_client

from logica import CATEGORIAS, DIAS, contadores, periodo_semana, programado, resumen_habitos

load_dotenv()
URL = os.getenv("SUPABASE_URL") or os.getenv("NEXT_PUBLIC_SUPABASE_URL")
KEY = os.getenv("SUPABASE_PUBLISHABLE_KEY") or os.getenv(
    "NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY"
)
if not URL or not KEY:
    raise SystemExit("Faltan URL y clave publishable de Supabase en .env")


def main(page: ft.Page):
    page.title = "Mis Victorias · Fase 5"
    page.theme_mode = ft.ThemeMode.DARK
    page.padding = 16

    db = create_client(URL, KEY)
    usuario_id = None
    pantalla = 0
    aviso = ""
    aviso_error = False

    def hoy():
        return date.today().isoformat()

    def notificar(texto, error=False):
        nonlocal aviso, aviso_error
        aviso, aviso_error = texto, error

    def consultar_victorias(desde: str, hasta: str):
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

    def consultar_habitos(solo_activos=False):
        consulta = (
            db.table("habitos")
            .select("id,nombre,categoria,dias_semana,activo,created_at")
            .eq("user_id", usuario_id)
            .order("created_at")
        )
        if solo_activos:
            consulta = consulta.eq("activo", True)
        return consulta.execute().data or []

    def consultar_marcas(desde: str, hasta: str):
        respuesta = (
            db.table("habito_registros")
            .select("habito_id,fecha,completado")
            .eq("user_id", usuario_id)
            .gte("fecha", desde)
            .lte("fecha", hasta)
            .execute()
        )
        return {
            (item["habito_id"], item["fecha"])
            for item in (respuesta.data or [])
            if item["completado"]
        }

    def consultar_cierre():
        respuesta = (
            db.table("cierres_diarios")
            .select("logros,siguiente_paso")
            .eq("user_id", usuario_id)
            .eq("fecha", hoy())
            .limit(1)
            .execute()
        )
        return (respuesta.data or [{}])[0]

    def caja(titulo, controles):
        return ft.Container(
            content=ft.Column(
                controls=[ft.Text(titulo, size=18, weight=ft.FontWeight.BOLD), *controles],
                spacing=10,
            ),
            bgcolor="#202936",
            border_radius=14,
            padding=15,
        )

    def cabecera(texto):
        return [
            ft.Text("MIS VICTORIAS", size=27, weight=ft.FontWeight.BOLD),
            ft.Text(texto, color="#AAB7C5"),
        ]

    def tarjeta_victoria(tarea):
        item_id = tarea["id"]
        principal = bool(tarea["es_prioridad"])
        return ft.Container(
            content=ft.Column(
                controls=[
                    ft.Checkbox(
                        label=tarea["titulo"],
                        value=bool(tarea["completada"]),
                        on_change=lambda e, tid=item_id: cambiar_estado_victoria(
                            tid, bool(e.control.value)
                        ),
                    ),
                    ft.Row(
                        controls=[
                            ft.Text(tarea["categoria"], size=12, color="#AAB7C5"),
                            ft.Button(
                                content="★ Principal" if principal else "☆ Priorizar",
                                on_click=lambda e, tid=item_id, nuevo=not principal:
                                    cambiar_prioridad(tid, nuevo),
                            ),
                        ],
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        wrap=True,
                    ),
                ],
                spacing=3,
            ),
            bgcolor="#293544",
            border_radius=10,
            padding=8,
        )

    def cambiar_estado_victoria(item_id: str, completada: bool):
        try:
            (
                db.table("victorias")
                .update({"completada": completada})
                .eq("id", item_id)
                .eq("user_id", usuario_id)
                .execute()
            )
            notificar("Victoria guardada en Supabase.")
        except Exception as error:
            notificar(f"No se pudo marcar la victoria: {error}", error=True)
        render_app()

    def cambiar_prioridad(item_id: str, nuevo: bool):
        try:
            tareas = consultar_victorias(hoy(), hoy())
            cuenta = sum(bool(t["es_prioridad"]) for t in tareas)
            if nuevo and cuenta >= 3:
                notificar("Ya hay 3 prioridades. Quita otra antes de agregar.", True)
            else:
                (
                    db.table("victorias")
                    .update({"es_prioridad": nuevo})
                    .eq("id", item_id)
                    .eq("user_id", usuario_id)
                    .execute()
                )
                notificar("Prioridades actualizadas.")
        except Exception as error:
            notificar(f"Error al actualizar prioridades: {error}", True)
        render_app()

    def cambiar_estado_habito(habito_id: str, completado: bool):
        try:
            if completado:
                (
                    db.table("habito_registros")
                    .upsert(
                        {
                            "user_id": usuario_id,
                            "habito_id": habito_id,
                            "fecha": hoy(),
                            "completado": True,
                        },
                        on_conflict="user_id,habito_id,fecha",
                    )
                    .execute()
                )
            else:
                (
                    db.table("habito_registros")
                    .delete()
                    .eq("user_id", usuario_id)
                    .eq("habito_id", habito_id)
                    .eq("fecha", hoy())
                    .execute()
                )
            notificar("Hábito actualizado.")
        except Exception as error:
            notificar(f"No se pudo guardar el hábito: {error}", True)
        render_app()

    def tarjeta_habito(habito, completado):
        return ft.Container(
            content=ft.Column(
                controls=[
                    ft.Checkbox(
                        label=habito["nombre"],
                        value=completado,
                        on_change=lambda e, hid=habito["id"]:
                            cambiar_estado_habito(hid, bool(e.control.value)),
                    ),
                    ft.Text(habito["categoria"], size=12, color="#AAB7C5"),
                ],
                spacing=2,
            ),
            bgcolor="#293544",
            border_radius=10,
            padding=9,
        )

    def vista_hoy():
        tareas = consultar_victorias(hoy(), hoy())
        principales = [t for t in tareas if t["es_prioridad"]]
        extras = [t for t in tareas if not t["es_prioridad"]]
        pri_hechas, _ = contadores(principales)
        extras_hechas, _ = contadores(extras)

        rutinas = [
            h for h in consultar_habitos(solo_activos=True)
            if programado(h, date.today())
        ]
        marcas = consultar_marcas(hoy(), hoy())
        hab_hechos = sum((h["id"], hoy()) in marcas for h in rutinas)
        cierre = consultar_cierre()

        nueva_tarea = ft.TextField(
            label="Resultado concreto",
            hint_text="Ej. Publicar un carrusel de DIIA",
            max_length=160,
        )
        area = ft.Dropdown(
            label="Área",
            value="DIIA",
            options=[ft.DropdownOption(key=c, text=c) for c in CATEGORIAS],
        )
        principal = ft.Checkbox(label="Es una de mis 3 prioridades")

        def crear_victoria(e):
            nombre = (nueva_tarea.value or "").strip()
            if not nombre:
                notificar("Escribe un resultado concreto.", True)
                render_app()
                return
            if principal.value and len(principales) >= 3:
                notificar("Ya tienes 3 prioridades; agrégala como adicional.", True)
                render_app()
                return
            try:
                (
                    db.table("victorias")
                    .insert({
                        "user_id": usuario_id,
                        "fecha": hoy(),
                        "titulo": nombre,
                        "categoria": area.value or "Personal",
                        "es_prioridad": bool(principal.value),
                        "completada": False,
                    })
                    .execute()
                )
                notificar("Nueva victoria guardada.")
            except Exception as error:
                notificar(f"Error al crear la victoria: {error}", True)
            render_app()

        logros = ft.TextField(
            label="¿Qué conseguí hoy?",
            hint_text="Una victoria concreta, incluso si fue pequeña",
            value=cierre.get("logros", ""),
            multiline=True,
            min_lines=2,
            max_lines=4,
            max_length=2000,
        )
        siguiente = ft.TextField(
            label="¿Qué voy a mejorar mañana?",
            hint_text="Escribe un siguiente paso alcanzable",
            value=cierre.get("siguiente_paso", ""),
            multiline=True,
            min_lines=2,
            max_lines=4,
            max_length=2000,
        )

        def guardar_cierre(e):
            try:
                (
                    db.table("cierres_diarios")
                    .upsert(
                        {
                            "user_id": usuario_id,
                            "fecha": hoy(),
                            "logros": (logros.value or "").strip(),
                            "siguiente_paso": (siguiente.value or "").strip(),
                            "updated_at": datetime.now(timezone.utc).isoformat(),
                        },
                        on_conflict="user_id,fecha",
                    )
                    .execute()
                )
                notificar("Cierre del día guardado.")
            except Exception as error:
                notificar(f"No se pudo guardar el cierre: {error}", True)
            render_app()

        return [
            *cabecera(f"Tu enfoque · {hoy()}"),
            caja("Tus 3 prioridades", [
                ft.Text(f"{pri_hechas}/3 prioridades completadas"),
                ft.ProgressBar(value=pri_hechas / 3),
                *(tarjeta_victoria(t) for t in principales),
                *([ft.Text("Selecciona hasta tres resultados importantes para hoy.")]
                  if not principales else []),
            ]),
            caja(f"Victorias adicionales · {extras_hechas}/{len(extras)}", [
                *(tarjeta_victoria(t) for t in extras),
                *([ft.Text("Aún no agregaste tareas adicionales.")]
                  if not extras else []),
            ]),
            caja(f"Hábitos programados hoy · {hab_hechos}/{len(rutinas)}", [
                ft.ProgressBar(value=(hab_hechos / len(rutinas)) if rutinas else 0),
                *(tarjeta_habito(h, (h["id"], hoy()) in marcas) for h in rutinas),
                *([ft.Text("Crea tus hábitos recurrentes en la pestaña Hábitos.")]
                  if not rutinas else []),
            ]),
            caja("Crear una victoria para hoy", [
                nueva_tarea,
                area,
                principal,
                ft.Button(content="Añadir victoria", on_click=crear_victoria),
            ]),
            caja("Cierre diario · 2 minutos", [
                logros,
                siguiente,
                ft.Button(content="Guardar reflexión", on_click=guardar_cierre),
            ]),
        ]

    def vista_habitos():
        habitos = consultar_habitos()
        nombre = ft.TextField(
            label="Nuevo hábito recurrente",
            hint_text="Ej. Estudiar Python 25 minutos",
            max_length=160,
        )
        categoria = ft.Dropdown(
            label="Área",
            value="Estudio",
            options=[ft.DropdownOption(key=c, text=c) for c in CATEGORIAS],
        )
        casillas_dias = [ft.Checkbox(label=etiqueta, value=True) for _, etiqueta in DIAS]

        def crear(e):
            titulo = (nombre.value or "").strip()
            dias = [numero for (numero, _), control in zip(DIAS, casillas_dias) if control.value]
            if not titulo:
                notificar("Escribe un nombre para el hábito.", True)
                render_app()
                return
            if not dias:
                notificar("Marca al menos un día de la semana.", True)
                render_app()
                return
            try:
                (
                    db.table("habitos")
                    .insert({
                        "user_id": usuario_id,
                        "nombre": titulo,
                        "categoria": categoria.value or "Personal",
                        "dias_semana": dias,
                        "activo": True,
                    })
                    .execute()
                )
                notificar("Hábito creado. Aparecerá automáticamente en sus días.")
            except Exception as error:
                notificar(f"No se pudo crear el hábito: {error}", True)
            render_app()

        def cambiar_activo(habito_id, nuevo):
            try:
                (
                    db.table("habitos")
                    .update({"activo": nuevo})
                    .eq("id", habito_id)
                    .eq("user_id", usuario_id)
                    .execute()
                )
                notificar("Hábito reactivado." if nuevo else "Hábito pausado.")
            except Exception as error:
                notificar(f"No se pudo cambiar el hábito: {error}", True)
            render_app()

        contenido = [
            *cabecera("Rutinas que se repiten automáticamente según los días elegidos"),
            caja("Crear hábito", [
                nombre,
                categoria,
                ft.Text("Repetir los días:"),
                ft.Row(controls=casillas_dias, wrap=True),
                ft.Button(content="Guardar hábito", on_click=crear),
            ]),
        ]

        for habito in habitos:
            activo = bool(habito["activo"])
            dias = ", ".join(
                etiqueta for numero, etiqueta in DIAS
                if numero in habito["dias_semana"]
            )
            contenido.append(
                caja(habito["nombre"], [
                    ft.Text(f"{habito['categoria']} · {dias}"),
                    ft.Text("Activo" if activo else "Pausado", color="#AAB7C5"),
                    ft.Button(
                        content="Pausar" if activo else "Reactivar",
                        on_click=lambda e, hid=habito["id"], nuevo=not activo:
                            cambiar_activo(hid, nuevo),
                    ),
                ])
            )
        if not habitos:
            contenido.append(ft.Text("Todavía no hay hábitos. Crea el primero arriba."))
        return contenido

    def vista_areas():
        tareas = consultar_victorias(hoy(), hoy())
        grupos = defaultdict(list)
        for tarea in tareas:
            grupos[tarea["categoria"]].append(tarea)
        contenido = [*cabecera("Tus victorias puntuales organizadas por área")]
        if not grupos:
            contenido.append(ft.Text("Crea victorias desde la pestaña Hoy."))
        for categoria in sorted(grupos):
            hechas, total = contadores(grupos[categoria])
            contenido.append(caja(f"{categoria} · {hechas}/{total}", [
                *(tarjeta_victoria(t) for t in grupos[categoria])
            ]))
        contenido.append(ft.Text(
            "Los hábitos recurrentes se configuran en la pestaña Hábitos.",
            color="#AAB7C5", size=12,
        ))
        return contenido

    def vista_semana():
        dias = periodo_semana()
        inicio, fin = dias[0].isoformat(), dias[-1].isoformat()
        tareas = consultar_victorias(inicio, fin)
        habitos = consultar_habitos(solo_activos=True)
        marcas = consultar_marcas(inicio, fin)

        por_fecha = defaultdict(list)
        for tarea in tareas:
            por_fecha[tarea["fecha"]].append(tarea)

        tareas_hechas, tareas_total = contadores(tareas)
        habitos_hechos = 0
        habitos_total = 0
        for dia in dias:
            hechos, total = resumen_habitos(habitos, marcas, dia)
            habitos_hechos += hechos
            habitos_total += total

        contenido = [
            *cabecera("Tus últimos siete días, incluido hoy"),
            caja("Victorias puntuales", [
                ft.Text(f"{tareas_hechas} de {tareas_total} realizadas"),
                ft.ProgressBar(value=tareas_hechas / tareas_total if tareas_total else 0),
            ]),
            caja("Hábitos de la semana", [
                ft.Text(f"{habitos_hechos} de {habitos_total} marcas previstas"),
                ft.ProgressBar(value=habitos_hechos / habitos_total if habitos_total else 0),
            ]),
        ]

        for dia in dias:
            hechas, total = contadores(por_fecha[dia.isoformat()])
            hab_hechos, hab_total = resumen_habitos(habitos, marcas, dia)
            contenido.append(caja(dia.strftime("%d/%m/%Y"), [
                ft.Text(f"Victorias: {hechas}/{total} · Hábitos: {hab_hechos}/{hab_total}"),
            ]))

        contenido.append(ft.Text(
            "El resumen histórico de hábitos utiliza la programación ACTUAL de hábitos "
            "activos. Si pausas un hábito o cambias sus días, las cifras históricas "
            "pueden variar. Las victorias puntuales no cambian.",
            color="#AAB7C5", size=12,
        ))
        return contenido

    def cambiar_pantalla(e):
        nonlocal pantalla
        pantalla = e.control.selected_index
        notificar("")
        render_app()

    def cerrar_sesion(e):
        nonlocal usuario_id, pantalla
        try:
            db.auth.sign_out()
            usuario_id = None
            pantalla = 0
            notificar("")
            render_login()
        except Exception as error:
            notificar(f"Error al cerrar sesión: {error}", True)
            render_app()

    def render_app():
        if usuario_id is None:
            render_login()
            return
        page.navigation_bar = ft.NavigationBar(
            selected_index=pantalla,
            destinations=[
                ft.NavigationBarDestination(icon=ft.Icons.TODAY, label="Hoy"),
                ft.NavigationBarDestination(icon=ft.Icons.REPEAT, label="Hábitos"),
                ft.NavigationBarDestination(icon=ft.Icons.GRID_VIEW, label="Áreas"),
                ft.NavigationBarDestination(icon=ft.Icons.BAR_CHART, label="Semana"),
            ],
            on_change=cambiar_pantalla,
        )
        try:
            vistas = (vista_hoy, vista_habitos, vista_areas, vista_semana)
            contenido = vistas[pantalla]()
        except Exception as error:
            contenido = [ft.Text(f"No se pudieron cargar los datos: {error}")]

        if aviso:
            contenido.insert(
                min(2, len(contenido)),
                ft.Text(aviso, color="#FFB4AB" if aviso_error else "#8DDBAE"),
            )
        contenido.append(ft.Button(content="Actualizar pantalla", on_click=lambda e: render_app()))
        contenido.append(ft.Button(content="Cerrar sesión", on_click=cerrar_sesion))

        page.clean()
        page.add(ft.Column(controls=contenido, expand=True, scroll=ft.ScrollMode.AUTO))
        page.update()

    def render_login():
        nonlocal usuario_id
        page.navigation_bar = None
        correo = ft.TextField(label="Correo electrónico")
        clave = ft.TextField(label="Contraseña", password=True, can_reveal_password=True)

        def entrar(e):
            nonlocal usuario_id
            try:
                respuesta = db.auth.sign_in_with_password({
                    "email": (correo.value or "").strip(),
                    "password": clave.value or "",
                })
                usuario_id = respuesta.user.id
                clave.value = ""
                notificar("")
                render_app()
            except Exception as error:
                notificar(f"No fue posible iniciar sesión: {error}", True)
                render_login()

        controles = [
            *cabecera("Tres prioridades, hábitos y cierre diario"),
            correo,
            clave,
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
