# Sprint 9.1B.3R: robustez de sesiones

**Estado: NO APTO para activar restauración automática.** Se corrigió el manejo de cancelación en operaciones coordinadas y se añadieron estados persistentes y pruebas simuladas. La prueba real de renovación sigue pendiente, al igual que la resolución de fallos simultáneos y terminación abrupta.

## Cambios

- `services/autenticacion.py`: `_esperar_operacion_critica` ejecuta cada operación coordinada en una tarea retenida y la espera con `shield`. Ante una o varias cancelaciones del llamador sigue esperando el resultado real antes de propagar `CancelledError`. El bloqueo se mantiene dentro de esa operación durante el hilo de Supabase y las llamadas de almacenamiento. Login, renovación, cierre y reintento de limpieza usan este mecanismo; las generaciones continúan invalidando resultados anteriores.
- `services/almacen_sesion.py`: `leer_estado` distingue `sesion`, `cerrada`, `renovacion_pendiente` y `ausente`; rechaza contenido incompleto, claves duplicadas y tokens vacíos. `sesion` significa únicamente pareja estructuralmente completa, no que Supabase la haya validado. Los estados cerrada y pendiente no devuelven credenciales mediante `leer`.
- `main.py`: ante un resultado de renovación de red incierto informa al usuario y deja de reintentar el mismo token. Incorpora un diagnóstico opcional que solicita una renovación mediante el coordinador y comprueba la pareja guardada sin mostrarla.
- `tests/test_robustez_sesiones.py`: pruebas deterministas con eventos para cancelaciones durante hilos y almacenamiento, estados tras reinicio y el diagnóstico. `tests/test_coordinador_sesiones.py` se adaptó al protocolo previo a la rotación.

## Cancelaciones y rotación

Una cancelación del llamador no detiene el hilo síncrono ni libera anticipadamente el bloqueo: la operación interna llega a su conclusión y después se propaga la cancelación. Si se solicita cierre o login nuevo durante esa espera, la generación anterior no publica resultados y la siguiente operación espera el bloqueo. La aplicación conserva el mismo cliente Supabase. Esto cubre cancelación cooperativa de la tarea llamadora mientras el bucle continúa funcionando; no garantiza la conclusión frente a terminación del proceso, cierre forzado del bucle o cancelación independiente de todas sus tareas.

Antes de llamar a `refresh_session`, se sobrescribe la pareja anterior con `{"estado":"renovacion_pendiente"}` y se confirma la lectura. Si no se puede confirmar esa marca, no se solicita la rotación. Tras una renovación correcta se guarda la pareja nueva; si la escritura falla, la sesión nueva permanece en memoria, se informa del fallo y la marca pendiente impide interpretar la pareja antigua como recuperable. Un fallo de red durante la petición puede dejar incierto si el servidor rotó el token: no se vuelve a enviar ciegamente ese refresh token durante la misma sesión; el aviso pide cerrar e iniciar sesión de nuevo. La marca pendiente puede persistir incluso si la red falló antes de que el servidor rotara: se prefiere requerir un nuevo login.

## Cierre y recuperación

El cierre intenta escribir y verificar la marca `cerrada`, elimina la clave y verifica su ausencia antes de afirmar que se limpió el almacenamiento. Si la eliminación falla después de confirmar la marca, un reinicio reconoce `cerrada`. Si fallan ambas operaciones, el proceso mantiene bloqueado el acceso y ofrece reintentar la limpieza; no puede garantizarse un cierre duradero. Si se cerró el proceso en ese estado, la restauración permanece deshabilitada: volver a abrir, iniciar sesión manualmente y cerrar sesión de nuevo permite reintentar la limpieza, siempre que el almacenamiento funcione. Si el problema persiste, no activar restauración; revisar el almacenamiento seguro del sistema y la conectividad, sin borrar indiscriminadamente datos personales. La revocación remota fallida se informa por separado.

Sigue existiendo una ventana entre solicitar cierre y confirmar la marca, especialmente mientras termina una operación anterior. Tampoco puede garantizarse una escritura cuando falla el almacenamiento o el proceso termina abruptamente. El cierre remoto conserva la dependencia documentada de métodos internos del SDK en el manejo de fallos. No hay restauración automática ni se promete una garantía absoluta frente a esos fallos.

## Pruebas

- `python -m unittest discover -s tests -p 'test_robustez_sesiones.py' -v`: 9 pruebas aprobadas. Incluyen cancelación durante login, renovación, cierre y guardado; conservación de la pareja rotada; estados corruptos; error incierto de red; y diagnóstico sin secretos.
- La suite también incluye las 11 pruebas existentes del coordinador y las pruebas de cierre: concurrencia, dos renovaciones, reemplazo de identidad, reinicio con marca, fallo doble y fallo remoto.
- `python -m unittest discover -s tests -v`: 154 pruebas, 153 aprobadas y un error preexistente por ausencia de `docs/VF_02_1_SIMULACION_SOLO_LECTURA.sql`.
- `python prueba_logica.py`, `python -m pip check` y compilación de sintaxis: correctos con `.venv`.

El usuario informó que en Windows el diagnóstico anterior mostró `tras_guardar_existe=True` y `tras_eliminar_existe=False`. La renovación real de este sprint **no se ha realizado**.

## Prueba manual de renovación en Windows

Desde PowerShell en la raíz del proyecto:

```powershell
$env:MIS_VICTORIAS_DIAGNOSTICO_RENOVACION = '1'
.\.venv\Scripts\python.exe main.py
```

1. Introducir manualmente la cuenta en Login. El modo de diagnóstico fuerza una sola renovación después del login mediante el coordinador, sin cambiar la expiración del proyecto ni modificar tablas de productividad.
2. Comprobar en la consola `AUTH_RENOVACION confirmada=True verificada=True`. La verificación lee SecureStorage y compara en memoria ambas credenciales con la sesión activa; solo imprime booleanos. Si aparece `False`, un aviso o ninguna línea, la prueba no está confirmada.
3. Cerrar sesión desde la aplicación. Cerrar el proceso y deshabilitar el diagnóstico con `Remove-Item Env:MIS_VICTORIAS_DIAGNOSTICO_RENOVACION`.

No se usan contraseñas en scripts ni se imprimen tokens. No se generó APK ni se probó Android.
