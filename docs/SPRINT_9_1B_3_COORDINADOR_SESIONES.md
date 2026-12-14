# Sprint 9.1B.3: coordinación de sesiones

**Estado: NO APTO para activar restauración automática.** Existe integración de renovación y pruebas simuladas, pero no se garantiza la invalidación duradera ante todos los fallos ni se ha validado el comportamiento nativo con una cuenta real.

## Archivos

- `config.py`: crea el cliente compartido con `auto_refresh_token=False`.
- `services/autenticacion.py`: el coordinador existente incorpora versión de sesión, renovación explícita, comprobación de identidad y persistencia de la pareja rotada; serializa login, renovación y cierre.
- `services/almacen_sesion.py`: agrega una marca de cierre sin secretos dentro de la misma clave y lectura que no devuelve credenciales cuando encuentra la marca.
- `main.py`: inicia tras el login una tarea asíncrona retenida que espera hasta el margen de renovación y usa el coordinador; el cierre la detiene. No se añadió restauración al iniciar.
- `tests/test_coordinador_sesiones.py`: pruebas del coordinador y de su conexión con la interfaz. Se actualizaron `tests/test_config_android.py` y `tests/test_cierre_seguro.py` para la nueva opción y marca.

## Renovación y concurrencia

El temporizador interno del SDK está desactivado: en esta versión `_start_auto_refresh_token` crea un `threading.Timer` solo si `auto_refresh_token` es verdadero. La tarea de Flet calcula el vencimiento a partir de la sesión recibida en login y pide la renovación 60 segundos antes, sin llamar a `get_session`. `ServicioAutenticacion.renovar` utiliza `refresh_session(refresh_token)` con el token de la sesión activa bajo el mismo `asyncio.Lock` que login y cierre; dos solicitudes concurrentes de la misma versión comparten el resultado. Comprueba el usuario y ambos tokens y espera la escritura segura. El cliente y los eventos normales del SDK siguen actualizando los encabezados que usan los repositorios. No se añade un callback propio ni se bloquea uno esperando SecureStorage. La tarea conserva una referencia, controla sus errores y recoge su resultado.

La inspección de las rutas de producción encontró `sign_in_with_password` y `sign_out` en el servicio; no se encontraron otras llamadas directas a `get_session`, `set_session` o `refresh_session` en los módulos de aplicación. `get_session` puede renovar por demanda, `set_session` renueva si el token expiró, y `refresh_session` sin argumento puede llamar a `get_session`. El cierre global del SDK llama a `get_session` y por tanto puede renovar implícitamente, pero se ejecuta bajo el bloqueo del coordinador, después de intentar invalidar y eliminar la credencial local. La aplicación no ejecuta `set_session` ni restaura al arrancar. Una llamada futura al SDK que eluda el coordinador podría renovar fuera de él y debe revisarse antes de activar restauración.

Si la escritura posterior a una rotación falla, la sesión y el refresh token nuevos permanecen en memoria y se muestra un aviso; la pareja anterior almacenada puede estar obsoleta. No se promete recuperación tras reiniciar. Un error de red reintenta transcurridos 60 segundos; una respuesta de autenticación inválida inicia el cierre. La invalidación por generación impide publicar un resultado de renovación anterior al cierre o a otro login. El cierre espera el fin de la operación que mantiene el bloqueo antes de eliminar la clave.

## Marca y límite de seguridad

Antes de eliminar la clave, el cierre intenta sustituirla por `{"estado":"cerrada"}` y verifica su lectura. Si la marca se escribe y la eliminación falla, una nueva instancia de `AlmacenSesion` reconoce ese valor como ausencia de sesión. Si fallan tanto la escritura de marca como la eliminación, los tokens anteriores pueden seguir presentes; no existe garantía duradera. También existe una ventana entre solicitar el cierre y completar la escritura de la marca, por ejemplo si termina el proceso mientras se espera otra operación. La restauración sigue deshabilitada y no debe habilitarse hasta resolver estos casos y validar la semántica del almacenamiento nativo.

El SDK dispone de `sign_out({"scope": "local"})`, pero también invoca `get_session` y realiza una petición de revocación; no equivale a un descarte puramente local. Se conserva la política global y el recurso a `_remove_session` y `_notify_all_subscribers` si falla, con su dependencia de API privada. Es necesario revisarla al cambiar de versión.

## Validación

- `python -m unittest discover -s tests -p 'test_coordinador_sesiones.py' -v`: 11 pruebas aprobadas con objetos simulados, incluidas rotación, escritura fallida, peticiones simultáneas, cierre y login durante renovación, red, revocación, identidad, marca, fallo doble y reinicio simulado.
- `python -m unittest discover -s tests -v`: 145 pruebas, 144 aprobadas y un error preexistente por ausencia de `docs/VF_02_1_SIMULACION_SOLO_LECTURA.sql`.
- Compilación de sintaxis y `python -m pip check`: correctos con `.venv`.

No se ha probado una rotación real ni el almacenamiento nativo de Windows o Android; no se ha generado APK ni se han realizado escrituras de prueba contra Supabase. La coordinación depende de que las operaciones de autenticación futuras respeten este servicio y de que las tareas en curso no se cancelen abruptamente; una cancelación mientras trabaja un hilo o una operación nativa requiere tratamiento adicional antes de habilitar restauración.
