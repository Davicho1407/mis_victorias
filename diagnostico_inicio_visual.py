"""Aislamiento local de Inicio con datos ficticios; no conecta con Supabase."""
import argparse
import flet as ft
from ui.componentes import crear_caja
from ui.componentes_estados import crear_estado_vacio
from ui.componentes_habitos import crear_tarjeta_habito_hoy
from ui.componentes_victorias import crear_tarjeta_victoria
from ui.tema import aplicar_tema, Colores


def indicador(variante, valor, color, etiqueta, detalle):
    if variante == "B":
        return ft.Container(height=6, bgcolor=Colores.SUPERFICIE_ELEVADA, border_radius=3,
                            tooltip=f"Sustitución de diagnóstico: {detalle}")
    return ft.ProgressBar(value=valor, color=color, semantics_label=etiqueta, semantics_value=detalle)


def vista(cantidad, habitos, omitir, variante_prioridades="A", variante_habitos="A",
          prioridades_completadas=0, habitos_completados=0):
    if prioridades_completadas > cantidad or habitos_completados > (2 if habitos else 0):
        raise ValueError("Los completados no pueden superar los registros de muestra")
    controles = [ft.Text(f"DIAG-GRIS-03 · DATOS FICTICIOS · Prioridades {variante_prioridades} / Hábitos {variante_habitos}", color=Colores.PROGRESO)]
    if "prioridades" not in omitir:
        filas = [crear_tarjeta_victoria(str(i), f"Prioridad de muestra {i}", "Personal", i <= prioridades_completadas, True,
                                       lambda *_: None, lambda *_: None, lambda *_: None)
                 for i in range(1, cantidad + 1)]
        controles.append(crear_caja("Tus 3 prioridades", [
            ft.Text(f"{prioridades_completadas}/3 prioridades completadas"),
            indicador(variante_prioridades, prioridades_completadas / 3, Colores.PRIORIDAD,
                      "Prioridades completadas", f"{prioridades_completadas} de 3"),
            *(filas or [crear_estado_vacio("Selecciona hasta tres resultados importantes para hoy.")]),
        ]))
    if "habitos" not in omitir:
        filas = [crear_tarjeta_habito_hoy(str(i), f"Hábito de muestra {i}", "Personal", i <= habitos_completados, lambda *_: None)
                 for i in range(1, 3)] if habitos else []
        controles.append(crear_caja("Hábitos programados hoy", [
            indicador(variante_habitos, habitos_completados / 2 if habitos else 0, Colores.PROGRESO,
                      "Hábitos completados", f"{habitos_completados} de {2 if habitos else 0}"),
            *(filas or [crear_estado_vacio("Crea tus hábitos recurrentes en la pestaña Hábitos.")]),
        ]))
    return controles


def main(page, cantidad=3, habitos=False, omitir=(), variante_prioridades="A", variante_habitos="A", prioridades_completadas=0, habitos_completados=0):
    aplicar_tema(page)
    page.title = "Diagnóstico visual · datos ficticios"
    estado = {"p": variante_prioridades, "h": variante_habitos, "cantidad": cantidad,
              "habitos": habitos, "pc": prioridades_completadas, "hc": habitos_completados}
    contenido = ft.Column(spacing=16, controls=vista(cantidad, habitos, omitir,
        estado["p"], estado["h"], prioridades_completadas, habitos_completados))

    def cambiar(clave, evento):
        estado[clave] = evento.control.value if clave in ("p", "h") else int(evento.control.value)
        if clave == "pc" and estado["pc"] > estado["cantidad"]:
            estado["cantidad"] = estado["pc"]
        if clave == "hc" and estado["hc"]:
            estado["habitos"] = True
        contenido.controls = vista(estado["cantidad"], estado["habitos"], omitir, estado["p"], estado["h"],
                                  estado["pc"], estado["hc"])
        page.update()

    selector = ft.Row(wrap=True, controls=[
        ft.Dropdown(label="Prioridades", value=estado["p"], width=150,
                    options=[ft.DropdownOption(key="A", text="A · barra"), ft.DropdownOption(key="B", text="B · 6 px")],
                    on_select=lambda e: cambiar("p", e)),
        ft.Dropdown(label="Hábitos", value=estado["h"], width=150,
                    options=[ft.DropdownOption(key="A", text="A · barra"), ft.DropdownOption(key="B", text="B · 6 px")],
                    on_select=lambda e: cambiar("h", e)),
        ft.Dropdown(label="Prioridades hechas", value=str(estado["pc"]), width=150,
                    options=[ft.DropdownOption(key="0"), ft.DropdownOption(key="1")],
                    on_select=lambda e: cambiar("pc", e)),
        ft.Dropdown(label="Hábitos hechos", value=str(estado["hc"]), width=150,
                    options=[ft.DropdownOption(key="0"), ft.DropdownOption(key="1")],
                    on_select=lambda e: cambiar("hc", e)),
    ])
    page.add(ft.SafeArea(expand=True, content=ft.Column(expand=True, scroll=ft.ScrollMode.AUTO,
        horizontal_alignment=ft.CrossAxisAlignment.CENTER, controls=[
            ft.Container(max_width=1100, width=1100, content=ft.Column(spacing=16,
                controls=[selector, contenido]))])))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--prioridades", type=int, choices=[0, 1, 3], default=3)
    parser.add_argument("--habitos", action="store_true")
    parser.add_argument("--omitir", choices=["prioridades", "habitos"], action="append", default=[])
    parser.add_argument("--variante-prioridades", choices=["A", "B"], default="A")
    parser.add_argument("--variante-habitos", choices=["A", "B"], default="A")
    parser.add_argument("--prioridades-completadas", type=int, choices=[0, 1], default=0)
    parser.add_argument("--habitos-completados", type=int, choices=[0, 1], default=0)
    args = parser.parse_args()
    if args.prioridades_completadas > args.prioridades or (args.habitos_completados and not args.habitos):
        parser.error("Los completados necesitan registros de muestra")
    ft.run(lambda page: main(page, args.prioridades, args.habitos, args.omitir,
                             args.variante_prioridades, args.variante_habitos,
                             args.prioridades_completadas, args.habitos_completados))
