# Aplicación Android

Kotlin y Jetpack Compose. `minSdk` 26 (Android 8.0), `targetSdk` 35.

## Compilar con Android Studio

Abre la carpeta `android/` y ejecuta la configuración `app`.

## Compilar sin Android Studio (Docker)

La imagen `docker/Dockerfile` trae JDK 17 y el SDK de Android. Desde la raíz del repositorio, en PowerShell:

```powershell
docker build -t salud-familiar-android-build android/docker
docker run --rm -v "${PWD}/android:/proyecto" -v salud-familiar-gradle:/root/.gradle salud-familiar-android-build sh ./gradlew --no-daemon clean assembleDebug testDebugUnitTest
```

El APK queda en `app/build/outputs/apk/debug/app-debug.apk`. El volumen `salud-familiar-gradle` guarda las dependencias descargadas entre compilaciones.

El identificador del paquete es `cl.familia.salud`. Revisarlo antes de registrar la app y firmar el primer APK, porque después no se puede cambiar.
