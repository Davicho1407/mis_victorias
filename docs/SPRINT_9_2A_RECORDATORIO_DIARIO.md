# Sprint 9.2A: recordatorio diario local

**Estado: implementación integrada con pruebas simuladas; validación nativa y entrega en Android pendientes.**

## Cambios

- `pyproject.toml`: declara `flet-notifications==1.1.2`, instalada con autorización y `--no-deps`; se conserva Flet 1.1.2.
- `services/recordatorio_diario.py`: guarda la preferencia por usuario mediante `SharedPreferences`, usa el identificador estable `913001` y programa o cancela únicamente ese aviso. La notificación no incluye datos privados.
- `main.py`: incorpora Ajustes, interruptor, selector y campo de hora, estado del permiso y mensajes de error. Conserva referencias a los servicios Flet. Al iniciar sesión se intenta recuperar la programación sin solicitar permisos; al cerrar se intenta cancelar.
- `tests/test_recordatorio_diario.py`: pruebas simuladas de valor inicial, usuarios, persistencia, activación, cambio de hora, identificador estable, cancelación, denegación, error de programación y limitación de Windows.

La API instalada 1.1.2 dispone de `request_permissions`, `schedule`, `cancel` y `DateTimeComponents.TIME`. La hora se calcula según el reloj local y la programación usa el modo inexacto predeterminado, sin permiso de alarmas exactas ni proceso Python permanente. Al denegarse el permiso, se cancela el aviso y se guarda la preferencia desactivada. Las operaciones se serializan con un bloqueo. La preferencia contiene hora y activación; la clave se deriva del identificador del usuario. El título y mensaje son genéricos, sin payload privado. Ante un error la interfaz indica que no se confirmó el cambio y que puede seguir activa una programación anterior.

La [documentación oficial](https://flet.dev/docs/services/notifications/) indica que Android puede retrasar las notificaciones, que se reciben con la aplicación cerrada y que Windows solo admite programación puntual. No se ofrece una falsa recurrencia diaria en Windows. La restauración silenciosa no solicita permisos, y si falla no queda confirmada la programación. Si el sistema falla al cancelar durante el cierre de sesión, puede subsistir un aviso genérico; no contiene datos privados. La persistencia de la preferencia y la programación nativa no forman una transacción atómica ante terminación abrupta.

## Pruebas y validación

- Cinco pruebas nuevas simuladas aprobadas.
- Suite: 174 pruebas ejecutadas, 173 aprobadas y un error documental preexistente por ausencia de `docs/VF_02_1_SIMULACION_SOLO_LECTURA.sql`.
- `pip check`, `prueba_logica.py` y compilación de sintaxis: correctos.
- La sesión autenticada conserva sus pruebas de regresión; no se modificaron servicios de autenticación ni tablas.
- No se ha validado el servicio nativo de Windows ni la interacción con una cuenta real. En Windows la documentación no ofrece repetición diaria.
- Android: permiso, aviso, entrega con la app cerrada, cambio de hora, cancelación y reapertura siguen pendientes de comprobación en dispositivo. No se ha instalado ni desinstalado ninguna aplicación ni borrado datos.

Antes de instalar cualquier APK, comparar paquete, certificado de firma y código de versión con la aplicación instalada; no desinstalar ni borrar datos para forzar una actualización. Tras instalar manualmente un APK compatible, probar permiso, aviso con hora cercana, entrega con la app cerrada, cambio de hora, desactivación y reapertura sin duplicados. La optimización de batería puede retrasar la entrega.

Se intentó preparar el APK con código de versión 3 y salida separada; la compilación no produjo salida ni terminó durante la comprobación y se interrumpió. No hay APK de este sprint confirmado ni compatibilidad con la instalación existente verificada.
