# Sprint 9.1: sesión persistente

Estado: dependencia instalada; implementación y validación pendientes.

La aplicación inicia sesión mediante `ServicioAutenticacion` y conserva la sesión del SDK en memoria durante la ejecución. Al arrancar muestra el formulario; el cierre usa `sign_out`. No hay persistencia de tokens integrada.

En el respaldo `MisVictorias_6.2.5_estable/docs/ADR_001_persistencia_sesiones.md` se encontró un informe de un prototipo anterior: prueba local de SecureStorage en Windows y pruebas simuladas de un coordinador, sin validación de integración ni Android. El directorio temporal del experimento existe, pero los archivos fuente y ejecutable de su entorno no están presentes; no se ha reutilizado código.

Se instaló y declaró `flet-secure-storage==1.1.2`, tras autorización. La documentación de Flet describe SecureStorage para Android y Windows, pero todavía hay que verificar su funcionamiento empaquetado. Sus métodos son asíncronos. El SDK instalado ofrece `set_session`, que verifica el usuario cuando el token es vigente y renueva si expiró; también ofrece `refresh_session`, `get_session` y eventos. Sus opciones actuales usan almacenamiento en memoria y renovación automática. La coordinación de eventos, rotación, persistencia, cierre y concurrencia requiere implementación y pruebas antes de usarla con datos reales.

La inspección del SDK confirma que `get_session` puede renovar por demanda incluso con el temporizador desactivado, y que los callbacks de eventos son síncronos mientras SecureStorage es asíncrono. Es necesario serializar las rutas de acceso y coordinar los callbacks sin bloquear el bucle de Flet; también deben tratarse los fallos de escritura después de una rotación y de eliminación durante el cierre. No se ha integrado una solución todavía.

No se modificó el flujo, ni se almacenaron tokens, generó un APK o realizaron pruebas de dispositivo. `pip check` pasó. La suite ejecutó 115 pruebas con un error preexistente: falta `docs/VF_02_1_SIMULACION_SOLO_LECTURA.sql`. Continúan pendientes la implementación, las pruebas específicas del sprint, la firma compatible y la validación Windows y Android.

## Avance 9.1B

Se preparó `services/almacen_sesion.py`, adaptador asíncrono para guardar, leer y eliminar exclusivamente las dos credenciales de restauración dentro del servicio SecureStorage, con validación y errores específicos. Su serialización es un valor que se entrega al almacenamiento seguro, no un archivo JSON. Cuatro pruebas simuladas pasan. El adaptador aún no está conectado a la interfaz ni al SDK; no se ha validado en Windows o Android. El texto recibido para 9.1B termina a mitad de la sección de cierre de sesión, por lo que se solicitó el resto antes de completar esa integración.
