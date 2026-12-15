# Análisis de "Mis Victorias"

Fecha del análisis: 2026-12-14 · Rama `main`, commit `dfad55f` ("Primer guardado del proyecto").
Alcance: lectura del código versionado (96 archivos) y ejecución de la suite de pruebas. No se modificó ningún archivo existente.

---

## 1. Resumen general

"Mis Victorias" ("Avance sereno") es una app personal de productividad escrita en Python con Flet. Funciona en Windows (escritorio) y Android (APK). Todos los datos de productividad se guardan en Supabase. Cada usuario inicia sesión con correo y contraseña; la app no tiene pantalla de registro.

### Funcionalidades principales

| Área | Qué hace |
|---|---|
| **Victorias** | Resultados concretos del día, con título, área (categoría) y estado completada/pendiente. Hasta **3 pueden ser "prioridades"**; el resto son "adicionales". Se pueden crear, marcar, priorizar o despriorizar y editar el título. No se pueden borrar. |
| **Hábitos** | Hábitos recurrentes con días de la semana (ISO 1–7). Se marcan o desmarcan solo para **hoy**. Se pueden pausar o reactivar, pero no editar ni borrar. |
| **Tareas** (Agenda) | Tareas con descripción, fecha objetivo opcional y prioridad baja/normal/alta. CRUD completo y paginado. |
| **Eventos** (Agenda) | Eventos con inicio, fin opcional, ubicación y notas. CRUD completo. Se guardan en UTC y se muestran en `America/Guayaquil`. |
| **Cierre diario** | Reflexión diaria: "¿Qué conseguí hoy?" y "¿Qué voy a mejorar mañana?". Hay un registro por día. |
| **Frases de Inicio** | Carrusel de frases motivacionales con imagen. El usuario las administra y se guardan **localmente** en un JSON. |
| **Recordatorio diario** | Notificación local diaria a una hora configurable. Solo funciona en Android. |
| **Sesión persistente** | Guarda los tokens en almacenamiento seguro, restaura la sesión al abrir la app y la renueva en segundo plano. |

### Pantallas

La barra inferior (`ft.NavigationBar`) tiene 5 destinos. El índice es la variable `pantalla`:

| Índice | Pestaña | Función de vista en `main.py` | Contenido |
|---|---|---|---|
| 0 | Inicio | `vista_hoy()` | Saludo, carrusel de frases, métricas del día, 3 prioridades, tareas de hoy, próximo evento, hábitos programados hoy, victorias adicionales, formularios "Crear victoria" y "Cierre diario" |
| 1 | Agenda | `vista_agenda()` | Resumen; grupos de tareas (pendientes de hoy, vencidas, próximas, sin fecha, completadas); grupos de eventos (del día, en curso, próximos) |
| 2 | Hábitos | `vista_habitos()` | Anillo de progreso de hoy, formulario de nuevo hábito, lista con pausar/reactivar y seguimiento de la semana (lunes a domingo) |
| 3 | Victorias | `vista_areas()` | Resumen, prioridades, adicionales y conteo por área (solo del día de hoy) |
| 4 | Semana | `vista_semana()` | Últimos 7 días: victorias y hábitos, totales y fila por día |

Pantallas fuera de la barra: **Login** (`render_login`), **Preparando tu espacio** (`mostrar_preparacion`), **Reintento** (`mostrar_reintento`), **Ajustes** del recordatorio (`abrir_ajustes`), pantallas de cierre de sesión pendiente y diálogos modales (editar victoria, formularios de tarea y evento, confirmar eliminación, administrar frases).

---

## 2. Tecnología

- **Lenguaje:** Python, `requires-python = ">=3.13,<3.14"`.
- **Framework de UI:** [Flet](https://flet.dev) 1.1.2, que usa Flutter por debajo. El registro de compilación muestra Flutter 3.47.9 y JDK 17.
- **Backend:** Supabase (Postgres + Auth), usado directamente desde el cliente con la clave *publicable*. No hay servidor propio.

### Dependencias (`pyproject.toml`)

| Paquete | Versión | Uso |
|---|---|---|
| `flet` | 1.1.2 | UI |
| `flet-secure-storage` | 1.1.2 | Tokens de sesión (`services/almacen_sesion.py`) |
| `flet-notifications` | 1.1.2 | Recordatorio diario en Android |
| `supabase` | 2.34.1 | Cliente de BD y autenticación (trae `postgrest`, `supabase_auth` y `httpx`, que el código importa directamente) |
| `python-dotenv` | 1.2.4 | Carga de `.env` |
| `tzdata` | 2026.6 | Zona horaria `America/Guayaquil` en Android/Windows |
| `idna` | 3.20 | Fijada explícitamente; el código no explica el motivo |

No hay `requirements.txt` ni lockfile. Las dependencias transitivas no están fijadas.

### Configuración

- Existe un archivo **`.env`** (no versionado) con la URL y la clave publicable de Supabase. No se reproduce su contenido.
- Existe **`config_publica.json`** (no versionado, en `.gitignore`), una alternativa para el APK. `config.py` exige exactamente las claves `SUPABASE_URL` y `SUPABASE_PUBLISHABLE_KEY`, URL HTTPS y prefijo `sb_publishable_`.
- `config.py → crear_cliente()` da prioridad a `SUPABASE_URL` y `SUPABASE_PUBLISHABLE_KEY`, después a `NEXT_PUBLIC_*` y por último al JSON. Crea el cliente con `auto_refresh_token=False`, porque la renovación la gestiona la app.

### Ejecución y compilación

- **Desarrollo:** `flet run` (crea `.flet/storage/...` y las variables `FLET_APP_STORAGE_*`) o `python main.py` (`ft.run(main)`). Se usa el intérprete de `.venv`.
- **Pruebas:** `python -m unittest discover -s tests -v`.
- **APK:** `flet build apk`. Según `docs/SPRINT_9_2A_1_...`, se usa el paquete `com.misvictorias.app` y salida en `build/apk*`. `[tool.flet]` define `product`, `org`, `module = "main"` e icono adaptativo `#0D1420`.
- `build/` contiene `flutter/` (con carpetas `android`, `ios`, `macos`), `python-app` y `site-packages`. No está versionada (aparece como `??` en git). No hay evidencia de compilaciones para iOS o macOS.

---

## 3. Estructura del proyecto

```
MisVictorias/
├── main.py                  # Punto de entrada (~290 líneas): servicios, sesión y navegación. Las pantallas están en ui/pantallas/ (actualizado tras la división)
├── logica.py                # Reglas puras: DIAS, CATEGORIAS, programado(), periodo_semana(), contadores(), resumen_habitos()
├── config.py                # Creación del cliente Supabase desde .env / config_publica.json
├── pyproject.toml           # Dependencias y configuración de flet build
├── services/                # Acceso a datos y servicios (sin UI)
│   ├── repositorio.py           # Victorias, hábitos, marcas de hábitos, cierres diarios
│   ├── repositorio_tareas.py    # Tareas (+ fila_confirmada(), helper reutilizado)
│   ├── repositorio_eventos.py   # Eventos (+ ZONA y convertir_instante())
│   ├── autenticacion.py         # ServicioAutenticacion: login, restauración, renovación y cierre
│   ├── almacen_sesion.py        # Tokens en SecureStorage
│   ├── recordatorio_diario.py   # Notificación diaria (SharedPreferences + flet_notifications)
│   ├── errores_datos.py         # Excepciones de dominio y mensajes de error seguros
│   ├── diagnostico_auth.py      # Registro de diagnóstico opcional (variable de entorno)
│   └── repositorio_pre_limpieza.py  # Copia antigua (no se importa)
├── ui/                      # Componentes de presentación (no acceden a datos)
│   ├── tema.py                  # Tokens: Colores, Tipografia, Espaciado, Bordes, aplicar_tema()
│   ├── diseno_premium.py        # Secciones, métricas, barras de progreso y filas de Inicio
│   ├── habitos_premium.py       # Anillo de progreso, tarjeta de hábito y seguimiento semanal
│   ├── victorias_premium.py     # Fila de victoria, resumen y tarjeta por área
│   ├── semana_premium.py        # Tarjeta semanal y fila por día
│   ├── agenda.py                # Formularios y tarjetas de tarea/evento (llaman al repositorio que reciben)
│   ├── carrusel_frases.py       # Carrusel y administración de frases
│   ├── catalogo_frases.py       # Persistencia local en JSON de las frases e imágenes
│   ├── componentes.py           # crear_caja(), crear_cabecera()
│   ├── componentes_avisos.py    # crear_aviso() (éxito/error/advertencia)
│   ├── componentes_estados.py   # crear_estado_vacio()
│   ├── componentes_habitos.py   # Versión anterior de las tarjetas de hábito (aparentemente sin uso)
│   └── componentes_victorias.py # crear_tarjeta_victoria()
├── tests/                   # 40 archivos unittest (174 pruebas)
├── docs/                    # Informes de sprints e incidentes (sesión, Android, recordatorio)
├── assets/                  # icon.png, icon_android.png, amanecer_andino.png, branding/ (SVG + script del icono)
├── _supabase.py             # Script de consola inicial (registro/login + inserta una victoria de prueba)
├── prueba_logica.py         # Comprobación manual de logica.py
├── prototipo_inicio.py, diagnostico_*.py   # Prototipos y diagnósticos
└── main_fase4_backup.py, main_fase5_backup.py, main_pre_limpieza.py   # Copias antiguas de main.py
```

No versionados: `.env`, `config_publica.json`, `.venv/`, `.flet/`, `__pycache__/` y `build/`.

---

## 4. Arquitectura

### Patrón

Es una arquitectura en capas sencilla, cercana a MVC o a un "controlador + repositorios + vistas tontas":

1. **Lógica pura** (`logica.py`): funciones sin Flet ni Supabase.
2. **Servicios / repositorios** (`services/`): una clase por agregado con el cliente Supabase inyectado (`Repositorio(db)`, `RepositorioTareas(db)`, `RepositorioEventos(db)`). Validan la entrada y **verifican la respuesta** de cada escritura. Si la fila devuelta no coincide, lanzan una excepción (`fila_confirmada()` y comparaciones explícitas).
3. **Componentes de UI** (`ui/`): funciones que devuelven controles Flet. Reciben datos ya preparados y *callbacks*. Por convención no consultan datos; la excepción es `ui/agenda.py`, que llama a `repo.crear/editar/eliminar` del repositorio que recibe.
4. **Controlador** (`main.py → main(page)`): una sola función con **clausuras anidadas**. Ahí están las vistas, los manejadores de eventos, la navegación y todo el estado.

### Manejo de estado

- Todo el estado vive en **variables locales de `main()`**, modificadas con `nonlocal`: `usuario_id`, `pantalla`, `aviso`/`aviso_error`, borradores de formularios (`borrador_victoria`, `borrador_habito`, `borrador_cierre`), `paginas_agenda`, `formularios_inicio`, `carrusel_frases`, tareas de renovación, etc.
- No hay *store*, ni observables, ni caché de datos. **Cada acción vuelve a consultar Supabase y reconstruye toda la pantalla**:

```python
def render_app():
    ...  # rescata borradores de los campos actuales
    page.navigation_bar = ft.NavigationBar(selected_index=pantalla, ...)
    vistas = (vista_hoy, vista_agenda, vista_habitos, vista_areas, vista_semana)
    contenido = vistas[pantalla]()
    ...
    page.clean()
    page.add(ft.SafeArea(content=ft.Column(controls=[...contenido...])))
    page.update()
```

- Para no perder lo que el usuario escribió al re-renderizar, `render_app()` copia los valores de los campos abiertos (`campos_*`) a tuplas `borrador_*` antes de destruirlos.
- Los avisos se fijan con `notificar(texto, error)` y se pintan en el siguiente render.

### Navegación

- `NavigationBar.on_change → cambiar_pantalla()` cambia `pantalla` y llama a `render_app()`.
- Hay enlaces internos (por ejemplo "Ver Agenda" → `pantalla = 1`, "Ver Semana" → `pantalla = 4`, "+ Nueva victoria" → `pantalla = 0` con el formulario abierto).
- Ajustes, Login y las pantallas de error **reemplazan** el contenido de la página (`page.clean()`) y quitan la barra. No hay rutas (`page.route`) ni pila de vistas.

### Asincronía

- Las operaciones de datos son **síncronas** dentro de los manejadores. El cliente `supabase` síncrono bloquea hasta recibir respuesta.
- Autenticación, renovación y recordatorio son `async`. La autenticación usa `asyncio.to_thread`, `asyncio.Lock` y "generaciones" para cancelar operaciones obsoletas. La renovación es una tarea de fondo (`mantener_sesion`) controlada con un `asyncio.Event`. Es la parte más elaborada y probada del código.

---

## 5. Persistencia de datos

| Dónde | Qué | Archivo |
|---|---|---|
| **Supabase Postgres** (nube) | victorias, hábitos, marcas de hábitos, cierres diarios, tareas, eventos | `services/repositorio*.py` |
| **Supabase Auth** | Usuarios (correo/contraseña) | `services/autenticacion.py` |
| **SecureStorage** de Flet (Keystore en Android) | `access_token` y `refresh_token`, clave `mis_victorias.sesion.v1` | `services/almacen_sesion.py` |
| **SharedPreferences** de Flet | Configuración del recordatorio `{"activo", "hora"}`, clave `recordatorio.v1.<sha256(usuario)>` | `services/recordatorio_diario.py` |
| **Archivos locales** (`FLET_APP_STORAGE_DATA` o `%LOCALAPPDATA%\MisVictorias\data`) | `frases/<sha256(usuario)>/catalogo.json` + imágenes `<uuid>.png/jpg` | `ui/catalogo_frases.py` |

### Esquema de Supabase (deducido del código)

> **Actualización 2026-12-14:** el esquema real se exportó de producción y está versionado en [supabase/migrations/20261214000000_esquema_base.sql](supabase/migrations/20261214000000_esquema_base.sql), que es la referencia oficial. Lo confirmado:
> - Las 6 tablas tienen **RLS activada**, con 4 políticas cada una (`user_id = auth.uid()`, rol `authenticated`).
> - `user_id` tiene `default auth.uid()`.
> - Los límites de longitud también se validan con `CHECK` en la base.
> - `dias_semana` es `smallint[]`.
> - `victorias` tiene una columna `notas` que la app no usa.
> - **No** hay restricción para el límite de 3 prioridades.
> - `tareas` y `eventos` no tienen `on delete cascade` hacia `auth.users`.
> - Borrar un hábito borra en cascada sus registros.
> - No hay triggers, funciones ni `pg_cron`.
>
> Las tablas de abajo se escribieron antes de ver el esquema, deduciéndolo del código. Son coherentes con él.

**`victorias`**
| Campo | Tipo inferido | Notas |
|---|---|---|
| `id` | uuid/texto | PK (se compara como `str`) |
| `user_id` | uuid | Dueño |
| `fecha` | date (`YYYY-MM-DD`) | Día de la victoria |
| `titulo` | texto ≤160 | Validado en la app |
| `categoria` | texto | Uno de `CATEGORIAS` (no se valida en el repositorio) |
| `es_prioridad` | bool | Máximo 3 por día (validado **solo en la app**) |
| `completada` | bool | Se inserta en `False` |
| `created_at` | timestamp | Orden de listado |

**`habitos`**
| Campo | Tipo inferido | Notas |
|---|---|---|
| `id`, `user_id` | | |
| `nombre` | texto ≤160 | |
| `categoria` | texto | |
| `dias_semana` | int[] | ISO 1=lunes … 7=domingo, ordenados y sin duplicados |
| `activo` | bool | Pausa/reactivación |
| `created_at` | timestamp | |

**`habito_registros`** (marcas diarias)
| Campo | Tipo inferido | Notas |
|---|---|---|
| `user_id`, `habito_id` | | Sin `id` visible en el código |
| `fecha` | date | |
| `completado` | bool | Siempre se escribe `True`; al desmarcar se **borra la fila** |
| — | — | Restricción única inferida: `(user_id, habito_id, fecha)` (`on_conflict` del upsert) |

**`cierres_diarios`**
| Campo | Tipo inferido | Notas |
|---|---|---|
| `user_id`, `fecha` | | Única inferida: `(user_id, fecha)` |
| `logros` | texto ≤2000 | |
| `siguiente_paso` | texto ≤2000 | |
| `updated_at` | timestamptz | La app lo escribe en UTC |

**`tareas`**
| Campo | Tipo inferido | Notas |
|---|---|---|
| `id`, `user_id`, `created_at` | | |
| `titulo` | texto ≤160 | |
| `descripcion` | texto / null | |
| `fecha_objetivo` | date / null | |
| `prioridad` | texto | `baja` · `normal` · `alta` |
| `completada` | bool | |
| `completada_en` | timestamptz / null | Se fija al completar y se pone en null al desmarcar |

**`eventos`**
| Campo | Tipo inferido | Notas |
|---|---|---|
| `id`, `user_id`, `created_at` | | |
| `titulo` | texto ≤160 | |
| `inicio` | timestamptz (UTC) | |
| `fin` | timestamptz / null | Debe ser posterior a `inicio` |
| `ubicacion`, `notas` | texto / null | |

### Modelo de frases (local)

Es una lista JSON de 1 a 100 objetos `{id ≤80, encabezado ≤40, titulo ≤100, secundario ≤140, imagen}`. `imagen` es `amanecer_andino.png` o `<32 hex>.png|.jpg`. El archivo se escribe de forma atómica (temporal + `fsync` + `os.replace`).

### Representación en memoria

No hay clases de modelo (ni dataclasses ni pydantic). Los registros circulan como **`dict`** tal como los devuelve Supabase. Las marcas de hábitos se convierten en un `set[tuple[habito_id, 'YYYY-MM-DD']]`.

---

## 6. Hábitos, tareas y victorias por dentro

### Victorias

- **Archivos:** `services/repositorio.py` (`consultar_victorias`, `crear_victoria`, `actualizar_estado_victoria`, `actualizar_prioridad_victoria`, `actualizar_titulo_victoria`), `main.py` (`vista_hoy`, `vista_areas`, `cambiar_estado_victoria`, `cambiar_prioridad`, `editar_victoria`) y la UI (`ui/victorias_premium.py`, `ui/componentes_victorias.py`, `ui/diseno_premium.fila_prioridad`).
- **Qué es una "victoria":** es **una entidad que el usuario crea a mano** (un resultado concreto para hoy), no un logro que se dispare automáticamente. **No existe ningún mecanismo que genere victorias de forma automática** a partir de hábitos o tareas. "Victoria completada" significa que el usuario marcó la casilla (`completada = True`).
- **Regla de las 3 prioridades.** Se comprueba en dos sitios:

```python
# main.py · crear_victoria (al crear)
if principal.value and len(principales) >= 3:
    notificar("Ya tienes 3 prioridades; agrégala como adicional.", True)

# services/repositorio.py · actualizar_prioridad_victoria (al cambiar)
prioridades_actuales = sum(1 for tarea in tareas if tarea["es_prioridad"])
if es_prioridad and prioridades_actuales >= 3:
    raise LimitePrioridades("Ya tienes 3 prioridades principales. ...")
```

- Las victorias se ligan a una `fecha`. Inicio y Victorias muestran solo las de **hoy**; Semana muestra las de los últimos 7 días.

### Hábitos

- **Archivos:** `services/repositorio.py` (`consultar_habitos`, `crear_habito`, `actualizar_activo_habito`, `consultar_marcas`, `guardar_marca_habito`), `logica.py` (`programado`, `resumen_habitos`), `ui/habitos_premium.py` (`datos_semana`, `seguimiento_semana`, `tarjeta_progreso`) y `main.py` (`vista_habitos`, `cambiar_estado_habito`).
- **Programación:**

```python
def programado(habito: dict, dia: date) -> bool:
    return dia.isoweekday() in (habito.get("dias_semana") or [])
```

- **Marcar / desmarcar:** marcar hace un `upsert` en `habito_registros`. Desmarcar hace un `delete` de esa fila y después una consulta para verificar que ya no existe. Solo se puede marcar **el día de hoy** (`fecha=hoy()`); no hay forma de marcar días pasados.
- **Resumen por día:**

```python
def resumen_habitos(habitos, completados, dia):
    activos = [h for h in habitos if h.get("activo") and programado(h, dia)]
    hechos = sum((h["id"], dia.isoformat()) in completados for h in activos)
    return hechos, len(activos)
```

- **Limitación conocida (la UI la avisa):** el histórico se calcula con la programación **actual** de los hábitos **activos**. Si pausas un hábito o cambias sus días, las cifras pasadas cambian. Esto pasa porque no se guarda un historial de programación.

### Rachas

**No existe cálculo de racha** en el código. Una búsqueda de "racha" y "streak" no da ningún resultado. Lo más parecido es:
- `datos_semana()`: estado por día de la semana actual (lunes a domingo): "Con registros", "Sin registros", "Sin programación" o "Futuro".
- `vista_semana()`: totales de los últimos 7 días.

Si quieres rachas (de hábitos o de estudio), habría que implementarlas desde cero. El mejor lugar sería una función pura en `logica.py` que reciba hábitos y marcas.

### Tareas

- **Archivos:** `services/repositorio_tareas.py` y `ui/agenda.py`. En `main.py`: `vista_agenda` y la tarjeta "Tareas de hoy" de `vista_hoy`.
- **Paginación con detección de "hay más":** pide `tamano + 1` filas (`range` de PostgREST es inclusivo) y devuelve `(filas[:tamano], len(filas) > tamano)`.
- **Verificación de escrituras:**

```python
def fila_confirmada(respuesta, usuario, identificador=None):
    filas = respuesta.data
    if not isinstance(filas, list) or len(filas) != 1 or not isinstance(filas[0], dict):
        raise RegistroNoEncontradoOperacion("Operación no confirmada")
    ...
```

- Las tareas **no están conectadas** con las victorias: completar una tarea no crea ni completa ninguna victoria.

### Cierre diario

`repo.guardar_cierre()` hace un `upsert` por `(user_id, fecha)`. Si falla, el texto se conserva como borrador.

---

## 7. Interfaz

- **Sistema de estilos:** no se usa CSS ni Tailwind; son controles **Flet (Material 3)** con un tema oscuro propio en `ui/tema.py`:
  - `Colores`: `FONDO #0D1420`, `SUPERFICIE #172231`, `SUPERFICIE_ELEVADA #202D3D`, `TEXTO #F4F6F8`, `TEXTO_SECUNDARIO #A6B3C2`, `PROGRESO #52C992` (verde, para hábitos y tareas), `PRIORIDAD #D8B574` (dorado, para victorias y eventos), `ERROR #FFB4AB`, `ADVERTENCIA #FFD28A`, `BORDE #6D8291`.
  - `Tipografia` (24/20/16/14, peso W_600 en títulos), `Espaciado` (4–32) y `Bordes` (radio 16 en tarjetas, 12 en botones).
  - `aplicar_tema(page)` fija `ThemeMode.DARK` y un `ColorScheme` coherente.
- **Componentes reutilizables más útiles para un módulo nuevo:**
  - `seccion_inicio(titulo, icono, color, controles)`: tarjeta de sección con icono. Es el contenedor estándar.
  - `cuadricula_metricas([(etiqueta, valor, icono, color), ...])`: rejilla de KPIs.
  - `progreso_inicio(valor, color, etiqueta, detalle)` y `barra_semanal(...)`: barras de 6 px accesibles.
  - `tarjeta_progreso(hechos, total)`: anillo de progreso hecho con Canvas.
  - `tarjeta_semanal(...)` y `fila_dia(...)`: resumen semanal.
  - `dos_columnas(*controles)` y `pareja_inicio(a, b)`: diseño adaptable (breakpoints de 900 px y 500 px).
  - `crear_aviso(texto, tipo)`, `crear_estado_vacio(texto)` y `crear_caja(titulo, controles)`.
  - Diálogos de formulario siguiendo el patrón de `ui/agenda.abrir_formulario` (`AlertDialog` modal, texto de error debajo y botones Cancelar/Guardar).
- **Convenciones visuales:** verde = constancia y progreso; dorado = prioridad y logros. Tarjetas con radio 10–16 sobre `SUPERFICIE` o `SUPERFICIE_ELEVADA`. Ancho máximo de contenido de 1100 px. Cabecera de pantalla "MIS VICTORIAS · AVANCE SERENO" + título + descripción (`cabecera_pantalla()` en `main.py`). Etiquetas `Semantics`, `tooltip` y `semantics_label` para accesibilidad. Todos los textos en español.
- **Inconsistencias:** hay colores escritos directamente fuera del tema (`"#AAB7C5"`, `"#FFB4AB"`, `"#12372F"`, `"#8DDBAE"`, `"#FFAA99"`, `"#9909121B"`) y tamaños de letra literales (11, 12, 13, 18, 22).

---

## 8. Calidad

### Pruebas

- Hay **40 archivos `unittest`** en `tests/`. Usan objetos simulados (página Flet falsa, cliente Supabase falso y almacenamiento falso); no tocan la nube.
- Resultado de ejecutarla hoy: **174 pruebas, 173 correctas, 1 error**. El error, `test_vf_02_1_simulacion.test_archivo_sql_solo_consultas`, ocurre porque falta `docs/VF_02_1_SIMULACION_SOLO_LECTURA.sql`. Los propios informes de `docs/` lo describen como "error preexistente".
- La cobertura es fuerte en sesión y autenticación, errores, interfaz por sprint y repositorios de agenda.

### Linter y formato

**No hay** configuración de linter, formateador ni type checker (ruff, black, flake8, mypy o pre-commit). Tampoco hay CI.

### Convenciones

- Nombres en **español** (`consultar_habitos`, `vista_hoy`, `Colores.PROGRESO`) y `snake_case`. Clases en `PascalCase` (`RepositorioTareas`).
- Módulos con docstring inicial que declara su responsabilidad ("no realizan consultas ni escrituras").
- Los errores se muestran con mensajes genéricos y seguros (`mensaje_error_datos`); nunca se muestra el texto de la excepción.
- Cada sprint queda documentado en `docs/` y tiene su propio archivo de prueba.

### Deuda técnica y problemas detectados

1. **`main.py` monolítico** *(resuelto: dividido en `ui/pantallas/`, un módulo por pantalla con un `Contexto` compartido; `main.py` quedó en unas 290 líneas)*. Antes: unas 1170 líneas en una sola función `main()` con decenas de clausuras y variables `nonlocal`. Cada pantalla nueva la hace crecer y aumenta el riesgo de efectos colaterales entre vistas.
2. **Re-render total y consultas síncronas:** cada clic vuelve a consultar todas las tablas de la pantalla y reconstruye la página. En Agenda se hacen unas 11 consultas por render. La UI queda bloqueada durante esas llamadas de red.
3. **Fechas inconsistentes:** victorias, hábitos y cierres usan `date.today()` (hora del **dispositivo**), mientras que tareas y eventos usan `datetime.now(ZONA)` (`America/Guayaquil`). Si el dispositivo está en otra zona, "hoy" puede diferir entre secciones.
4. **Límite de 3 prioridades solo en el cliente:** se comprueba leyendo y luego escribiendo. Dos dispositivos a la vez podrían superar el límite. No se sabe si la base de datos tiene una restricción.
5. **Esquema de base de datos fuera del repositorio:** no hay SQL, migraciones ni RLS. La seguridad depende de que la RLS de Supabase esté bien configurada, y eso **no se puede comprobar desde el código**.
6. **Código muerto y duplicado:**
   - `main_fase4_backup.py`, `main_fase5_backup.py`, `main_pre_limpieza.py`, `services/repositorio_pre_limpieza.py` y `prototipo_inicio.py` son copias antiguas sin uso.
   - `ui/componentes_habitos.py` (`crear_tarjeta_habito_hoy`, `crear_tarjeta_habito_gestion`), `crear_hero` y `frase_del_dia` (importadas en `main.py` pero sin uso). En `main.py`, `cabecera()` y `crear_cabecera` también están sin uso.
   - Hay dos implementaciones casi idénticas de la barra de progreso (`progreso_inicio` y `barra_semanal`) y dos listas de nombres de días (`logica.DIAS` y la tupla de `fila_dia`).
7. **Versiones desalineadas:** el título de la ventana dice "6.2.4 · Reparación visual", `crear_cabecera` dice "6.2.4-R" y `pyproject.toml` dice `0.1.0`.
8. **`_supabase.py`** es un script de consola antiguo que inserta una victoria de prueba **sin `user_id`**. Si se ejecuta, escribe en la tabla real.
9. **Riesgos de pérdida de datos:**
   - **Frases e imágenes solo locales:** se pierden al desinstalar la app, al borrar sus datos o al cambiar de dispositivo, y no se sincronizan entre Windows y Android.
   - **El recordatorio** también es local (SharedPreferences).
   - **Desmarcar un hábito borra la fila.** No hay historial ni deshacer (es intencional, pero no queda rastro).
   - **Victorias y hábitos no se pueden borrar desde la app**, solo pausar. No hay riesgo de borrado accidental, pero la basura se acumula.
   - **Sin modo sin conexión:** si falla la red al guardar, la UI conserva el borrador (cierre, victoria, hábito), pero no hay cola de reintentos.
   - La prueba `test_vf_02_1_simulacion.py` simula una **retención de 30 días** sobre `victorias` (filas con `fecha < hoy − 29`). No se sabe si esa política existe o se aplicó en la base real (ver Dudas).
10. Durante las pruebas aparecen avisos de asyncio ("Executing <Task …> took 0.29 seconds"). Son benignos, pero indican trabajo bloqueante dentro del bucle de eventos.

---

## 9. Puntos de integración para el módulo "Aprendizaje / segundo cerebro"

### 9.1 Dónde ponerlo (siguiendo las capas que ya existen)

```
logica_aprendizaje.py            # PURO: semana actual de la ruta, agregados de horas, algoritmo de repaso (p. ej. SM-2), rachas de estudio
services/repositorio_aprendizaje.py   # Una clase (o varias: RepositorioRuta, RepositorioSesiones, RepositorioNotas, RepositorioTarjetas)
ui/aprendizaje_ruta.py           # fases → semanas → temas
ui/aprendizaje_sesion.py         # temporizador
ui/aprendizaje_notas.py
ui/aprendizaje_repaso.py         # tarjetas
ui/aprendizaje_panel.py          # horas semanales (reutiliza tarjeta_semanal / barra_semanal / cuadricula_metricas)
tests/test_aprendizaje_*.py      # mismo estilo unittest + dobles
supabase/migrations/*.sql        # NUEVO: versionar por fin el esquema y la RLS
```

- **Repositorios:** copiar el patrón de `RepositorioTareas`: constructor con el cliente, `validar_*()` previo, `fila_confirmada()` para cada escritura, filtro obligatorio `.eq("user_id", usuario)`, paginación `(filas, hay_mas)` y excepciones de `services/errores_datos.py`. En `main.py` se instanciaría junto a los demás: `repo_aprendizaje = RepositorioAprendizaje(db)`.
- **Vistas:** una función `vista_aprendizaje()` dentro de `main()`, añadida a la tupla `vistas` de `render_app()` y a `destinations`. Para no agravar el monolito, conviene que el controlador del módulo viva en su propio archivo (por ejemplo, una clase `ControladorAprendizaje(page, usuario_id, repo, render_app)`, al estilo de `CarruselFrases`) y que `main.py` solo lo instancie y llame a `construir()`.
- **Navegación:** la barra ya tiene **5 destinos**, el máximo recomendado por Material. Opciones:
  - (a) Una 6.ª pestaña "Aprender", más apretada en móvil.
  - (b) Unir "Victorias" y "Semana", o pasar "Semana" a un botón, para liberar un hueco.
  - (c) Una sola pestaña "Aprender" con **subnavegación interna** (`ft.Tabs` o `SegmentedButton`: Ruta · Sesión · Notas · Repaso · Panel).

  Recomiendo **(c) combinada con (b)**: así la barra sigue en 5 destinos y el módulo agrupa sus 5 subvistas. Es una decisión de producto que te corresponde.

### 9.2 Modelos propuestos (tablas nuevas, todas con `user_id` + RLS `auth.uid() = user_id`)

| Tabla | Campos clave |
|---|---|
| `aprendizaje_fases` | `id, user_id, nombre, orden, fecha_inicio, activa, created_at` |
| `aprendizaje_semanas` | `id, user_id, fase_id, numero, objetivo, fecha_inicio` |
| `aprendizaje_temas` | `id, user_id, semana_id, titulo, estado (pendiente/en_curso/dominado), orden, categoria` (reutilizar `CATEGORIAS`, p. ej. "Estudio") |
| `sesiones_estudio` | `id, user_id, tema_id null, inicio timestamptz, fin timestamptz null, duracion_seg, nota_breve, created_at` |
| `notas` | `id, user_id, tema_id null, titulo, contenido, created_at, updated_at` (+ opcional `notas_enlaces(origen_id, destino_id)` para el "segundo cerebro") |
| `tarjetas_repaso` | `id, user_id, tema_id null, nota_id null, frente, reverso, facilidad (2.5), intervalo_dias, repeticiones, proxima_revision date, created_at` |
| `repasos` | `id, user_id, tarjeta_id, fecha, calificacion (0–5)` (historial: evita perder datos como pasa al desmarcar hábitos) |

Usa `timestamptz` en UTC para los instantes, como en `eventos`, y `date` para los días, como en `victorias`. Calcula "hoy" y "semana" con `ZONA` (`services/repositorio_eventos.py`).

### 9.3 Qué reutilizar

- **Hábitos:** al terminar una sesión de estudio se puede marcar automáticamente un hábito de estudio con `repo.guardar_marca_habito(...)`. Por ejemplo, el ejemplo de la propia UI, "Estudiar Python 25 minutos". Haría falta un campo que vincule el hábito con el tema, o elegir el hábito al iniciar la sesión.
- **Victorias:** una sesión completada o una fase terminada puede generar una victoria de categoría "Estudio" con `repo.crear_victoria(...)`. Hoy las victorias son siempre manuales; esta sería la primera "victoria disparada", así que conviene decidir si se crea ya completada (`completada=True`, que hoy no se permite en `crear_victoria`).
- **Semana:** `vista_semana()` y `fila_dia()` se pueden ampliar con una columna "Horas de estudio" sumando `sesiones_estudio.duracion_seg` por día.
- **Agenda:** las sesiones planificadas se pueden mostrar como eventos, o reutilizar `RepositorioEventos` con un campo de vínculo.
- **Recordatorio:** `RecordatorioDiario` usa un `ID_RECORDATORIO` fijo (913001). Un recordatorio de repaso necesitaría otro ID y otra clave de preferencias.
- **UI:** `seccion_inicio`, `cuadricula_metricas`, `tarjeta_progreso` (anillo), `tarjeta_semanal`, `crear_aviso`, `crear_estado_vacio` y el diálogo de `ui/agenda.abrir_formulario`.

### 9.4 Migraciones de datos

- **No hay datos existentes que migrar.** El módulo usa tablas nuevas y no cambia las actuales.
- Sí hace falta:
  1. **Crear el esquema y la RLS** de las tablas nuevas en Supabase.
  2. Idealmente, **recuperar y versionar** el SQL de las 6 tablas actuales (hoy no está en el repositorio).
  3. Si se vinculan hábitos con temas, `ALTER TABLE habitos ADD COLUMN tema_id uuid null` (compatible hacia atrás porque `consultar_habitos` selecciona columnas explícitas).
- **Comprobar que no existe una política de retención de 30 días** (prueba VF_02_1) que pueda aplicarse a tablas nuevas o a victorias generadas por el estudio. Si existe, el panel histórico de horas perdería datos.

### 9.5 Riesgos

1. **El temporizador frente al re-render total.** `render_app()` hace `page.clean()` en cada acción, así que un temporizador hecho con controles locales se destruiría o reiniciaría. Solución:
   - Guardar el **instante de inicio** (en una fila `sesiones_estudio` con `fin = null`, o en almacenamiento local) y calcular el tiempo transcurrido como `ahora − inicio` en cada render.
   - Actualizar solo un `ft.Text` con una tarea `async` cancelable (patrón `mantener_sesion` + `asyncio.Event`).
   - Detenerla en `cerrar_sesion()`, igual que `detener_renovacion`.
   - Así el temporizador sobrevive a cambios de pestaña, al cierre de la app y a Android matando el proceso.
2. **Sin modo sin conexión:** si falla la red al terminar una sesión, se pierde la duración. Conviene guardar la sesión en curso localmente (archivo atómico como `CatalogoFrases.guardar`) hasta que Supabase la confirme.
3. **Crecimiento de `main.py`:** si el módulo se mete como clausuras en `main()`, el archivo superaría las 1500–2000 líneas. Mejor un controlador en archivo propio.
4. **Rendimiento:** notas largas y muchas tarjetas con consultas síncronas en cada render pueden bloquear la UI. Hay que paginar (patrón `consultar(..., pagina, tamano)`) y no cargar el contenido completo de las notas en las listas.
5. **Zona horaria:** las horas semanales y la próxima revisión deben usar `ZONA` de forma coherente. No mezclar con `date.today()`.
6. **Hábitos con programación mutable:** si las horas de estudio se relacionan con hábitos, el histórico hereda la limitación de la sección 6.
7. **RLS:** al ser un cliente con clave publicable, **cada tabla nueva debe tener RLS activada** o sus datos quedarían expuestos a otros usuarios autenticados.
8. **Navegación:** pasar de 5 destinos degrada la usabilidad en móvil (ver 9.1).

---

## 10. Dudas (no determinables desde el código)

1. ~~**Esquema real en Supabase**~~ **Resuelto el 2026-12-14:** ver `supabase/migrations/20261214000000_esquema_base.sql`. La RLS es correcta en las 6 tablas.
2. ~~**Retención de 30 días**~~ **Resuelto:** no existe `pg_cron` ni triggers, así que no hay ningún borrado automático. La prueba solo simulaba una consulta.
3. ~~**Zona horaria del dispositivo**~~ **Resuelto en código:** ahora todo "hoy" se calcula con `logica.fecha_hoy()` (`America/Guayaquil`).
4. **Significado de las categorías "DIIA" y "HolaVeci":** parecen proyectos personales; el código no lo explica.
5. **Motivo de fijar `idna==3.20`** en las dependencias.
6. **Plataformas:** existen `build/flutter/ios` y `macos` (no versionados), pero no hay evidencia de que se compile o se use en iOS o macOS. Según los docs, Android tuvo incidentes de autenticación (`INCIDENTE_AUTH_ANDROID_01/02`) y una compilación del recordatorio que no terminó por un bloqueo de archivos en Windows. No se pudo confirmar el estado actual del APK.
7. **Versionado:** cuál es la versión "oficial" de la app (`0.1.0`, `6.2.4` o la numeración de sprints 9.x).
8. **Contenido de `.env` y `config_publica.json`:** existen, pero no se revisaron por indicación expresa. No se verificó a qué proyecto de Supabase apuntan.
