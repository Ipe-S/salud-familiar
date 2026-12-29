# App Android: pruebas en teléfono y distribución

Guía para las verificaciones que requieren un teléfono real (tareas 5.1 a 5.4 de `fundacion-familiar`).

## Teléfono de referencia

La app se prueba en un **Samsung Galaxy S26 Ultra** (Android 16, One UI 8). Por eso apunta a la API 36 y sus bibliotecas nativas (SQLCipher) están alineadas a 16 KB; la verificación es `zipalign -c -P 16 -v 4 app-release.apk`. Funciona desde Android 8 (API 26).

En el Samsung, después de instalar:

1. En la pestaña **Avisos** de la app deja los tres permisos en "Listo". Android 14 o superior no concede de inicio el permiso de alarmas exactas.
2. Ajustes > Batería > Límites de uso en segundo plano > **Apps que nunca se suspenden**: agrega Salud Familiar.
3. Ajustes > Apps > Salud Familiar > Batería: **Sin restricciones**.
4. Ajustes > Notificaciones > Notificaciones en pantalla de bloqueo: deja "Ocultar contenido" o el valor por defecto. La app ya muestra solo "Hay un aviso familiar" con el teléfono bloqueado.

## Compilar el APK

Desde la raíz del repositorio, en PowerShell. La primera vez descarga el SDK y las dependencias.

```powershell
docker build -t salud-familiar-android-build android/docker
docker run --rm -v "${PWD}/android:/proyecto" -v salud-familiar-gradle:/root/.gradle -v salud-familiar-m2:/root/.m2 `
  salud-familiar-android-build sh ./gradlew --no-daemon assembleDebug "-PsaludFamiliar.apiUrl=https://nodo-casa.<tailnet>.ts.net:8443/"
```

El APK queda en `android/app/build/outputs/apk/debug/app-debug.apk`. Sin `saludFamiliar.apiUrl`, la versión de depuración usa `http://10.0.2.2:8090/`, que es el PC visto desde el emulador de Android Studio.

La dirección también se puede dejar en `android/local.properties`, que está fuera de git:

```properties
saludFamiliar.apiUrl=https://nodo-casa.<tailnet>.ts.net:8443/
```

## 5.1 Ingreso a través de Tailscale

Requiere la tarea 1.4 (API publicada con `tailscale serve`).

1. En el teléfono, instala Tailscale e ingresa con una cuenta de `group:familia`.
2. Instala el APK compilado con la dirección del tailnet.
3. Abre la app e ingresa con una cuenta de prueba (ver `docs/cuentas.md`). Debe aparecer la lista **Familia**.
4. Prueba también **Tengo un código de invitación** con un código recién generado: crea la cuenta y entra directo.
5. Con Tailscale desconectado, intenta ingresar: debe decir que no hay conexión y que revises Tailscale.
6. Deja la app abierta más de 15 minutos y vuelve a una pantalla: debe cargar sin pedir la contraseña (renovación automática).
7. Desde otro dispositivo, cierra la sesión de este teléfono en **Mis dispositivos**. Al volver a usar la app, debe pedir ingresar de nuevo con el aviso "Tu sesión se cerró".

## 5.2 Bloqueo con huella o PIN

1. Con la sesión iniciada, cierra la app por completo y ábrela: debe pedir huella o PIN antes de mostrar datos.
2. Desbloquea, pasa la app a segundo plano **4 minutos** y vuelve: no debe pedir desbloqueo.
3. Pasa la app a segundo plano **5 minutos o más** y vuelve: debe pedir desbloqueo.
4. En un teléfono sin bloqueo de pantalla, la app debe explicar que hay que configurarlo y ofrecer abrir los ajustes.
5. Revisa que la sesión siga guardada tras reiniciar el teléfono: debe pedir desbloqueo, no contraseña.

## 5.3 Texto al 200 % y TalkBack

1. En **Ajustes > Accesibilidad > Tamaño de la fuente**, elige el máximo (o 200 % en Android 14 o superior).
2. Recorre Familia, la ficha de un integrante, **Quién puede ver esta información** y **Mis dispositivos**. Nada debe quedar cortado: todo se alcanza desplazando la pantalla.
3. Activa **TalkBack** y recorre las mismas pantallas deslizando el dedo:
   - Cada tarjeta de integrante se lee como un solo elemento y anuncia "Ver ficha".
   - Los títulos se anuncian como encabezados.
   - Los errores se leen solos al aparecer.
   - Los botones dicen su acción en texto ("Quitar acceso", "Cerrar sesión en este dispositivo").

## 5.4 Firma y distribución limitada

### Identificador del paquete

El paquete actual es `cl.familia.salud`. Decide el definitivo **antes** de registrarlo: no se puede cambiar después sin reinstalar la app en todos los teléfonos. Se define en `android/app/build.gradle.kts` (`applicationId`).

### Clave de firma

Genera la clave una sola vez y guárdala para siempre: sin ella no se pueden publicar actualizaciones.

```powershell
mkdir android/firma
docker run --rm -it -v "${PWD}/android:/proyecto" salud-familiar-android-build `
  keytool -genkeypair -keystore firma/salud-familiar.jks -alias salud-familiar -keyalg RSA -keysize 4096 -validity 10000
```

Crea `android/keystore.properties`; tanto este archivo como la carpeta `firma/` están fuera de git:

```properties
storeFile=firma/salud-familiar.jks
storePassword=<contraseña del almacén>
keyAlias=salud-familiar
keyPassword=<contraseña de la clave>
```

Compila y verifica la versión firmada:

```powershell
docker run --rm -v "${PWD}/android:/proyecto" -v salud-familiar-gradle:/root/.gradle -v salud-familiar-m2:/root/.m2 `
  salud-familiar-android-build sh -c "./gradlew --no-daemon assembleRelease -PsaludFamiliar.apiUrl=https://nodo-casa.<tailnet>.ts.net:8443/ && /opt/android-sdk/build-tools/36.0.0/apksigner verify --print-certs app/build/outputs/apk/release/app-release.apk"
```

Anota el `SHA-256 digest` del certificado: la consola lo pide al registrar el paquete.

**Respaldo de la clave:** copia `salud-familiar.jks` y `keystore.properties` al respaldo cifrado (restic, grupo 6) y a un segundo lugar fuera del servidor, junto con las demás claves de recuperación.

Estado actual: la clave ya existe (`android/firma/salud-familiar.jks`, fuera de git) y su copia está en `/mnt/datos/salud-familiar/claves/android` del servidor, incluida en el respaldo diario (etiqueta `claves`, también en B2). Huella SHA-256 del certificado:

```text
ecd9461c79e53a35916b01bb23bac501abc96fbc92695b3d6eaf1f7679a96bd7
```

### Cuenta de distribución limitada

Es gratuita y permite instalar la app en hasta 50 dispositivos autorizados. Requisitos y pasos actualizados:

- [Cuentas de distribución limitada](https://support.google.com/android-developer-console/answer/17131204)
- [Registro para distribución limitada](https://developer.android.com/developer-verification/guides/limited-distribution)

Resumen: cuenta de Google con verificación en dos pasos, perfil de pagos de Google y correo de contacto. En la consola, registra el paquete con el certificado de firma y autoriza cada teléfono de la familia.

### Verificar

1. Instala `app-release.apk` en un **segundo teléfono** autorizado.
2. Repite el ingreso de la sección 5.1 en ese teléfono.
3. Confirma que la clave está en el respaldo restaurando el archivo desde restic en otra carpeta.
