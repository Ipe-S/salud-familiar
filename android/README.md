# Aplicación Android

Kotlin y Jetpack Compose. `minSdk` 26 (Android 8.0), `targetSdk` 35.

| Módulo | Contenido |
| --- | --- |
| `api/` | Cliente generado desde `api/openapi.json` (Retrofit y kotlinx.serialization) |
| `app/` | Aplicación: sesión, bloqueo y pantallas |

El contrato `api/openapi.json` se exporta del servidor con `scripts/exportar-openapi.sh`. `scripts/pruebas.sh contrato` falla si quedó desactualizado.

## Compilar y probar sin Android Studio

```powershell
docker build -t salud-familiar-android-build android/docker
docker run --rm -v "${PWD}/android:/proyecto" -v salud-familiar-gradle:/root/.gradle -v salud-familiar-m2:/root/.m2 `
  salud-familiar-android-build sh ./gradlew --no-daemon testDebugUnitTest assembleDebug
```

Las pruebas de pantallas usan Robolectric, que descarga el sistema Android la primera vez; el volumen `salud-familiar-m2` lo conserva.

Dirección del servidor, firma y pruebas en teléfono: ver `../docs/android.md`.
