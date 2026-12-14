"""Mis Victorias · Fase 6.2.4 · Python + Flet + Supabase.

Conserva public.victorias de la fase 4 y agrega:
- public.habitos: actividades que se repiten por día de la semana
- public.habito_registros: marca por hábito y fecha
- public.cierres_diarios: reflexión del día

Ejecutar primero supabase_fase5.sql en el SQL Editor de Supabase.
"""

from collections import defaultdict
from datetime import date, datetime, timezone

import flet as ft

from config import crear_cliente
from logica import CATEGORIAS, DIAS, contadores, periodo_semana, programado, resumen_habitos
from services.repositorio import Repositorio


def main(page: ft.Page):
    page.title = "Mis Victorias · 6.2.4 · Reparación visual"
    page.theme_mode = ft.ThemeMode.DARK
    page.padding = 16

    db = crear_cliente()
    repo = Repositorio(db)
    usuario_id = None
    pantalla = 0
    aviso = ""
    aviso_error = False
    diagnostico_victorias = ""

    def hoy():
        return date.today().isoformat()

    def notificar(texto, error=False):
        nonlocal aviso, aviso_error
        aviso, aviso_error = texto, error

    def consultar_victorias(desde: str, hasta: str):
        # La consulta vive en servicios/repositorio.py.
        datos = repo.consultar_victorias(usuario_id, desde, hasta)
        print(f"[Victorias] {desde} a {hasta}: {len(datos)} registro(s)", flush=True)
        return datos

    def diagnosticar_victorias(e):
        """Compara la consulta del repositorio con una consulta sin filtro de fecha."""
        nonlocal diagnostico_victorias
        if usuario_id is None:
            diagnostico_victorias = "Primero inicia sesión."
            render_app()
            return
        try:
            fecha_actual = hoy()
            por_repo = repo.consultar_victorias(usuario_id, fecha_actual, fecha_actual)
            sin_fecha = (
                db.table("victorias")
                .select("id,fecha")
                .eq("user_id", usuario_id)
                .order("fecha", desc=True)
                .limit(20)
                .execute()
                .data or []
            )
            fechas = sorted({r["fecha"] for r in sin_fecha}, reverse=True)
            diagnostico_victorias = (
                f"Fecha local: {fecha_actual} | "
                f"Repositorio hoy: {len(por_repo)} | "
                f"Consulta directa (hasta 20 registros): {len(sin_fecha)} | "
                f"Fechas: {', '.join(fechas) if fechas else 'ninguna'}"
            )
        except Exception as error:
            diagnostico_victorias = f"Error del diagnóstico: {type(error).__name__}: {error}"
        render_app()

    def consultar_habitos(solo_activos=False):
        return repo.consultar_habitos(
            usuario_id, 
            solo_activos=solo_activos
        )

    def consultar_marcas(desde: str, hasta: str):
       return repo.consultar_marcas(
           usuario_id, 
           desde, 
           hasta
        )

    def consultar_cierre():
        return repo.consultar_cierre(
            usuario_id, 
            hoy()
        )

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
            ft.Text("Versión 6.2.4-R · Reparación de victorias", size=11, color="#8DDBAE"),
            ft.Text(texto, color="#AAB7C5"),
        ]

    def tarjeta_victoria(tarea):
        """Tarjeta simple: muestra el título también fuera del Checkbox."""
        item_id = tarea["id"]
        principal = bool(tarea.get("es_prioridad", False))
        titulo_victoria = str(tarea.get("titulo") or "(Sin título)")
        categoria_victoria = str(tarea.get("categoria") or "Personal")
        return ft.Container(
            content=ft.Column(
                controls=[
                    ft.Text(
                        titulo_victoria,
                        size=16,
                        weight=ft.FontWeight.BOLD,
                        color="#FFFFFF",
                    ),
                    ft.Checkbox(
                        label="Marcar como completada",
                        value=bool(tarea.get("completada", False)),
                        on_change=lambda e, tid=item_id: cambiar_estado_victoria(
                            tid, bool(e.control.value)
                        ),
                    ),
                    ft.Text(
                        f"Área: {categoria_victoria}",
                        size=12,
                        color="#AAB7C5",
                    ),
                    ft.Button(
                        content="★ Principal" if principal else "☆ Priorizar",
                        on_click=lambda e, tid=item_id, nuevo=not principal:
                            cambiar_prioridad(tid, nuevo),
                    ),
                ],
                spacing=6,
            ),
            bgcolor="#293544",
            border_radius=10,
            padding=12,
        )

    
    def cambiar_estado_victoria(
        item_id: str,
        completada: bool
    ):
        try:
            repo.actualizar_estado_victoria(
                usuario_id=usuario_id,
                victoria_id=item_id,
                completada=completada
            )

            notificar("Victoria guardada en Supabase.")

        except Exception as error:
            notificar(
                f"No se pudo actualizar la victoria: {error}",
                error=True
            )

        render_app()


    
    def cambiar_prioridad(
        item_id: str,
        nuevo: bool
    ):
        try:
            repo.actualizar_prioridad_victoria(
                usuario_id=usuario_id,
                victoria_id=item_id,
                fecha=hoy(),
                es_prioridad=nuevo
            )

            notificar("Prioridad actualizada correctamente.")

        except ValueError as error:
            notificar(
                str(error),
                True
            )

        except Exception as error:
            notificar(
                f"Error al cambiar la prioridad: {error}",
                True
            )

        render_app()


    
    def cambiar_estado_habito(
        habito_id: str,
        completado: bool
    ):
        try:
            repo.guardar_marca_habito(
                usuario_id=usuario_id,
                habito_id=habito_id,
                fecha=hoy(),
                completado=completado
            )

            mensaje = (
                "Hábito completado correctamente."
                if completado
                else "Marca del hábito eliminada."
            )

            notificar(mensaje)

        except Exception as error:
            notificar(
                f"No se pudo actualizar el hábito: {error}",
                True
            )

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
                nueva_victoria = repo.crear_victoria(
                    usuario_id=usuario_id,
                    fecha=hoy(),
                    titulo=nombre,
                    categoria=area.value or "Personal",
                    es_prioridad=bool(principal.value)
                )

                notificar(
                    f"Victoria '{nueva_victoria['titulo']}' guardada."
                )

            except Exception as error:
                notificar(
                    f"Error al crear la victoria: {error}",
                    True
                )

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
                cierre_guardado = repo.guardar_cierre(
                    usuario_id=usuario_id,
                    fecha=hoy(),
                    logros=logros.value,
                    siguiente_paso=siguiente.value
                )

                notificar(
                    "Cierre diario guardado correctamente."
                )

            except ValueError as error:
                notificar(
                    str(error),
                    True
                )

            except Exception as error:
                notificar(
                    f"No se pudo guardar el cierre: {error}",
                    True
                )

            render_app()


        return [
            *cabecera(f"Tu enfoque · {hoy()}"),
            caja("Comprobación de victorias (temporal)", [
                ft.Text(
                    f"Registros entregados a la pantalla Hoy: {len(tareas)} "
                    f"| Principales: {len(principales)} | Adicionales: {len(extras)}",
                    color="#8DDBAE",
                    selectable=True,
                ),
                *[
                    ft.Text(
                        f"{i + 1}. {t.get('titulo') or '(Sin título)'} "
                        f"— {'Principal' if t.get('es_prioridad') else 'Adicional'} "
                        f"— {'Hecha' if t.get('completada') else 'Pendiente'}",
                        size=14,
                        color="#FFFFFF",
                        selectable=True,
                    )
                    for i, t in enumerate(tareas)
                ],
                *([ft.Text("La pantalla recibió cero victorias para la fecha de hoy.")]
                  if not tareas else []),
            ]),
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
                nuevo_habito = repo.crear_habito(
                    usuario_id=usuario_id,
                    nombre=titulo,
                    categoria=categoria.value or "Personal",
                    dias_semana=dias
                )

                notificar(
                    f"Hábito '{nuevo_habito['nombre']}' "
                    "creado correctamente."
                )

            except Exception as error:
                notificar(
                    f"No se pudo crear el hábito: {error}",
                    True
                )

            render_app()


        
        def cambiar_activo(habito_id, nuevo):
            try:
                habito_actualizado = repo.actualizar_activo_habito(
                    usuario_id=usuario_id,
                    habito_id=habito_id,
                    activo=nuevo
                )

                estado = (
                    "reactivado" if habito_actualizado["activo"]
                    else "pausado"
                )

                notificar(
                    f"Hábito {estado} correctamente."
                )

            except Exception as error:
                notificar(
                    f"No se pudo cambiar el hábito: {error}",
                    True
                )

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
        contenido = [
            *cabecera("Tus victorias puntuales organizadas por área"),
            ft.Text(
                f"Registros entregados a Áreas hoy: {len(tareas)}",
                color="#8DDBAE",
                selectable=True,
            ),
        ]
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
            contenido = [ft.Text(
                f"No se pudieron cargar los datos: {type(error).__name__}: {error}",
                color="#FFB4AB",
                selectable=True,
            )]

        # Diagnóstico visible incluso si la consola no muestra los print().
        if pantalla in (0, 2, 3):
            contenido.insert(min(3, len(contenido)), ft.Button(
                content="Diagnosticar lectura de victorias",
                on_click=diagnosticar_victorias,
            ))
            if diagnostico_victorias:
                contenido.insert(min(4, len(contenido)), ft.Text(
                    diagnostico_victorias, selectable=True, color="#F2D48C",
                ))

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
