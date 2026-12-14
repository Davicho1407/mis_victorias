
from datetime import date
from logica import programado, contadores, periodo_semana

# Prueba 1: hábito de lunes, miércoles y viernes
habito = {
    "nombre": "Estudiar Python",
    "dias_semana": [1, 3, 5]
}

viernes = date(2026, 11, 20)
sabado = date(2026, 11, 21)

print("Viernes:", programado(habito, viernes))
print("Sábado:", programado(habito, sabado))

# Prueba 2: contar victorias
tareas = [
    {"completada": True},
    {"completada": False},
    {"completada": True}
]

hechas, total = contadores(tareas)

print(f"Victorias completadas: {hechas}/{total}")

# Prueba 3: calcular fechas
print("Días del período:", len(periodo_semana(viernes)))
