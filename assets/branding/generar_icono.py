"""Genera las variantes del icono y una lámina local de revisión visual."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from flet_platform_assets import IconOptions, load_source, render_icons

ROOT = Path(__file__).resolve().parents[1]
BRAND = ROOT / "branding"
NOCHE = (13, 20, 32, 255)


def masked(icon, shape, size):
    img = icon.resize((size, size), Image.Resampling.LANCZOS)
    mask = Image.new("L", (size, size), 0)
    draw = ImageDraw.Draw(mask)
    if shape == "circulo":
        draw.ellipse((0, 0, size - 1, size - 1), fill=255)
    else:
        draw.rounded_rectangle((0, 0, size - 1, size - 1), radius=round(size * .22), fill=255)
    img.putalpha(mask)
    return img


def main():
    fuente, _ = load_source(BRAND / "icono_mis_victorias.svg", svg_size=1024)
    fuente.save(ROOT / "icon_android.png")
    general = Image.new("RGBA", (1024, 1024), NOCHE)
    arte = fuente.crop(fuente.getbbox())
    arte.thumbnail((800, 800), Image.Resampling.LANCZOS)
    general.alpha_composite(arte, ((1024 - arte.width) // 2, (1024 - arte.height) // 2))
    general.convert("RGB").save(ROOT / "icon.png")
    resultado = render_icons(fuente, IconOptions(background=NOCHE[:3]), platform="android", derived=False)
    print("Advertencias Android:", resultado.warnings or "ninguna")
    adaptativo = Image.new("RGBA", (1024, 1024), NOCHE)
    adaptativo.alpha_composite(fuente)
    # Android presenta la ventana central de 72 dp de un lienzo de 108 dp.
    adaptativo = adaptativo.crop((171, 171, 853, 853))

    hoja = Image.new("RGB", (1450, 940), "#e8edf0")
    d = ImageDraw.Draw(hoja)
    try:
        fuente_texto = ImageFont.truetype("arial.ttf", 22)
        titulo = ImageFont.truetype("arial.ttf", 30)
    except OSError:
        fuente_texto = titulo = ImageFont.load_default()
    d.text((30, 22), "Mis Victorias · revisión del icono", font=titulo, fill="#142230")
    d.text((30, 72), "Tamaños reales en píxeles", font=fuente_texto, fill="#263c4b")
    x = 32
    for size in (48, 72, 96, 192, 512):
        d.text((x, 112), f"{size} × {size}", font=fuente_texto, fill="#263c4b")
        hoja.paste(general.convert("RGB").resize((size, size), Image.Resampling.LANCZOS), (x, 148))
        x += size + 55
    d.text((30, 692), "Máscaras simuladas sobre fondo claro y oscuro", font=fuente_texto, fill="#263c4b")
    for i, (shape, oscuro) in enumerate((("circulo", False), ("redondeado", False), ("circulo", True), ("redondeado", True))):
        x = 30 + i * 255
        color = "#172331" if oscuro else "#ffffff"
        d.rounded_rectangle((x, 736, x + 220, 920), radius=12, fill=color)
        img = masked(adaptativo, shape, 144)
        hoja.paste(img, (x + 38, 745), img)
        d.text((x + 30, 892), shape, font=fuente_texto, fill="#eef4f5" if oscuro else "#263c4b")
    hoja.save(BRAND / "previsualizacion_icono.png")


if __name__ == "__main__":
    main()
