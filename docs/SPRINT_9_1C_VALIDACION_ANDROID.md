# Sprint 9.1C: preparación de sesión persistente en Android

Estado: APK universal generado e inspeccionado; **no instalado y no validado en Android**. La firma coincide con la del APK anterior conservado, pero no se ha comprobado la firma ni el código de versión de la aplicación instalada en un teléfono. No debe instalarse hasta comprobar ambos.

## APK generado

- Archivo: `build/apk/mis-victorias-9.1c.apk`.
- Tamaño: 176.069.960 bytes (167,91 MiB).
- Fecha de modificación informada por Windows: 7 de diciembre de 2026, 13:39:33.
- SHA-256: `C6DE58FE81713FBC5B7EEABC12E3221D40054764BB8557A8F76840E5C559130D`.
- Paquete: `com.misvictorias.app`; `versionCode=2`, `versionName=0.1.0`; minSdk 24, targetSdk 36.
- Universal para `arm64-v8a`, `armeabi-v7a` y `x86_64`; no se usó `--split-per-abi`.
- `apksigner` verificó la firma v2. Certificado: `C=US, O=Android, CN=Android Debug`; SHA-256 `BFE40413B2A0195CF1C49666AB76360EC118D38975E6633379DCB3F23ED4DA75`.

El APK anterior, localizado en `build/apk/mis-victorias.apk`, se conserva también en `.respaldos_apk/sprint_9_1c/mis-victorias-anterior.apk`. El original y la copia tienen SHA-256 `D8841F9761B02BBDDA21932D16CD2C7FB1EBFF97A8C8EF0EC41D245E8DC7B3DD`; el archivo anterior tiene `versionCode=1` y el mismo certificado debug. El hash difiere del anotado en un informe anterior para otro estado del archivo. Esta copia protege el archivo APK, no los datos privados instalados en el dispositivo.

## Compilación e inspección

Se usó Flet 1.1.2 y el SDK de Flutter existente, con el identificador y la firma debug anteriores. El primer intento encontró un error de permisos de enlaces simbólicos de plugins; el segundo continuó sin cambiar el Modo de desarrollador. Gradle terminó `assembleRelease` con código 0 y generó `app-release.apk`. Posteriormente Flet falló al intentar imprimir el símbolo Unicode de éxito en la consola con codificación cp1252; por eso no copió el artefacto automáticamente. Se copió el resultado de Gradle con otro nombre y se verificaron su hash, integridad ZIP, metadatos y firma de nuevo.

Flet configuró globalmente la ruta de JDK `C:\Users\david\java\17.0.13+11` durante la preparación. Ese directorio ya existía antes de esta compilación. Flutter advirtió que la versión actual del Android Gradle Plugin dejará de ser compatible en una versión futura; no se actualizó el plugin.

La primera preparación intentó usar `idna` 3.21. Se añadió `idna==3.20` a `pyproject.toml` para conservar la versión transitiva ya incluida en el APK anterior y en `.venv`, sin añadir una biblioteca nueva. La comparación de metadatos de las tres arquitecturas preparadas encontró las mismas versiones Python que en el APK anterior y, como único paquete adicional, `flet-secure-storage==1.1.2`. El empaquetado usa CPython Android 3.13.18; el intérprete de desarrollo es Python 3.13.14.

La inspección del APK confirma `main.pyc` con el arranque de restauración, el coordinador de autenticación, `AlmacenSesion`, los componentes del carrusel, recursos visuales, `flet-secure-storage==1.1.2`, `supabase==2.34.1` y clases Android de `flutter_secure_storage` en el DEX. La configuración pública empaquetada coincide byte a byte con `config_publica.json`; el diagnóstico local confirma que coincide con la configuración usada en Windows sin mostrar valores. No se encontró `.env` en el APK ni en sus ZIP de aplicación, paquetes o extracción. Las pruebas y respaldos no están en `app.zip`. La presencia de archivos y clases no demuestra el funcionamiento del almacenamiento nativo.

## Pruebas y dispositivo

- `python -m unittest discover -s tests -v`: 169 pruebas; 168 aprobadas y un error preexistente por ausencia de `docs/VF_02_1_SIMULACION_SOLO_LECTURA.sql`.
- `python prueba_logica.py`, `python -m pip check` y compilación de sintaxis: correctos en `.venv`.
- ADB se ejecutó con acceso a sus herramientas, pero `adb devices -l` no mostró dispositivos. No se comprobó el paquete instalado ni se ejecutó instalación, desinstalación o limpieza de datos.
- El usuario informó que la restauración, el almacenamiento y la renovación funcionaron en Windows. No se ha validado el flujo de sesión en Android.

## Comprobación previa a una instalación manual

Conectar y autorizar el teléfono y ejecutar `adb devices -l`. Consultar `adb shell pm path com.misvictorias.app` y `adb shell dumpsys package com.misvictorias.app` para confirmar paquete y `versionCode`. Obtener el APK base instalado a partir de la ruta indicada por `pm path`, cuando ADB permita leerlo, y verificar su certificado con `apksigner verify --print-certs`. Comparar su SHA-256 de certificado con `BFE40413B2A0195CF1C49666AB76360EC118D38975E6633379DCB3F23ED4DA75` y confirmar que el código de versión instalado permite actualizar a 2.

Solo si esas comprobaciones confirman la compatibilidad, el comando de actualización que conserva los datos de la instalación es:

```powershell
adb install -r "build\apk\mis-victorias-9.1c.apk"
```

No se ha ejecutado. Si Android rechaza la actualización, conservar el error exacto y no desinstalar ni borrar datos para forzarla. Si no puede comprobarse la firma instalada, detener la instalación.

## Pruebas reales Android pendientes

1. Abrir, iniciar sesión manualmente y comprobar Inicio y los datos.
2. Cerrar completamente la app sin cerrar sesión, volver a abrir y verificar acceso automático, victorias y hábitos.
3. Cerrar sesión, cerrar y volver a abrir; debe aparecer Login.
4. Con sesión iniciada, cerrar la app, desconectar Internet y abrir; no debe mostrar información privada y debe ofrecer Reintentar. Reconectar y comprobar la recuperación.
5. Verificar que permanecen las frases e imágenes personalizadas y que no se mezclan cuentas.
6. Comprobar con un procedimiento de diagnóstico seguro que la renovación real se persiste en SecureStorage Android y sobrevive al cierre y reapertura. El diagnóstico de Windows mediante variable de entorno no está habilitado automáticamente en el APK; la validación Android de renovación sigue pendiente.

No se han mostrado tokens ni contraseñas. La funcionalidad solo podrá declararse validada en Android tras completar el recorrido real. Se mantiene el riesgo documentado en 9.1B.4: si la marca y eliminación de cierre fallan simultáneamente o el proceso termina antes de persistir la marca, una credencial residual podría restaurarse posteriormente.
