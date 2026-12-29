# Avisos y alarmas: configuración por marca

Guía de la tarea 5.6 de `atenciones-y-medicamentos`. Síguela en cada teléfono recién instalado: muchas marcas detienen las apps en segundo plano y, sin estos ajustes, una alarma de medicamento puede no sonar.

## Estado actual

**Sin push** (decisión del 29-12-2026). Las alarmas de medicamentos suenan igual, porque son locales. Los avisos entre familiares, incluido el de una toma crítica "sin confirmación", llegan cuando el teléfono del cuidador sincroniza: cada 15 minutos o más, y Android puede atrasarlo con el teléfono en reposo. La app lo advierte al marcar un medicamento como crítico. Para activar el push más adelante, sigue la sección "Push con Firebase (administrador)".

Para que esa sincronización no se atrase horas con el teléfono en reposo, la app programa una alarma "aun en reposo" cada 15 minutos que lanza una sincronización urgente (WorkManager por sí solo se posterga en Doze, aunque la app no tenga restricciones de batería). Requiere el permiso de alarmas exactas, el mismo de las tomas. En la pestaña Avisos se ve la hora y el resultado de la última sincronización automática.

## Cómo funcionan los avisos

| Capa | Necesita red | Para qué |
| --- | --- | --- |
| Alarma local | No | Tomas de medicamentos ya sincronizadas. Suena en modo avión y con el servidor apagado |
| Sincronización cada 15 minutos | Sí (Tailscale) | Trae cambios de otros familiares y reprograma las alarmas |
| Push de Firebase | Sí | Avisos inmediatos (escalamiento, cambios). Solo dice "Hay un aviso familiar"; el detalle se ve en la app |

En la pantalla bloqueada las alarmas muestran "Hay un aviso familiar". El nombre del medicamento aparece al desbloquear.

## Paso 1: permisos de la app (todas las marcas)

1. Abre la app, ve a la pestaña **Avisos** y deja los tres puntos en "Listo": notificaciones, alarmas a la hora exacta y sin restricción de batería.
2. Toca **Probar una alarma**, bloquea el teléfono y espera un minuto. Debe sonar con sonido de alarma.
3. Mientras falte un permiso, la app muestra arriba el aviso "Las alarmas podrían no sonar".

## Paso 2: ahorro de energía de la marca

Los menús cambian según la versión. Si no encuentras una opción, busca "batería" o "inicio automático" en los ajustes.

| Marca | Ajustes |
| --- | --- |
| **Samsung** (One UI) | Ajustes > Batería > Límites de uso en segundo plano: agrega Salud Familiar a **Apps que nunca se suspenden**. Ajustes > Apps > Salud Familiar > Batería: **Sin restricciones** |
| **Xiaomi, Redmi, POCO** (MIUI / HyperOS) | Ajustes > Apps > Administrar apps > Salud Familiar: activa **Inicio automático** y en Ahorro de batería elige **Sin restricciones**. En Recientes, mantén presionada la app y toca el candado |
| **Huawei, Honor** (EMUI / MagicOS) | Ajustes > Batería > Inicio de apps > Salud Familiar: **Administrar manualmente** y activa inicio automático, inicio secundario y ejecución en segundo plano |
| **Motorola** | Ajustes > Apps > Salud Familiar > Batería: **Sin restricciones**. Desactiva la batería adaptable si las alarmas se atrasan |
| **OPPO, realme, OnePlus** (ColorOS / OxygenOS) | Ajustes > Batería > Uso de batería de apps > Salud Familiar: permite **actividad en segundo plano** e **inicio automático** |
| **Google Pixel** y Android sin modificar | Basta el paso 1 |

## Paso 3: comprobar

1. Reinicia el teléfono, desbloquéalo y **no abras la app**. Pide a un familiar que confirme la próxima alarma programada en tu horario o espera una toma: debe sonar.
2. Pon el teléfono en **modo avión** antes de una toma: debe sonar igual.
3. Anota en esta tabla los teléfonos verificados:

| Teléfono | Android | Fecha | Alarma tras reinicio | Modo avión |
| --- | --- | --- | --- | --- |
|  |  |  |  |  |

## Push con Firebase (administrador)

El servidor envía push solo si tiene credenciales de Firebase Cloud Messaging. Sin ellas, la app igual se entera por la sincronización cada 15 minutos.

1. Crea un proyecto gratuito en la consola de Firebase y agrega una app Android con el paquete `cl.familia.salud`.
2. En Configuración del proyecto > Cuentas de servicio, genera una clave privada (archivo JSON).
3. En el servidor, guárdala como secreto, fuera de git:
   ```bash
   install -m 600 clave-firebase.json /mnt/datos/salud-familiar/repo/deploy/secrets/fcm.json
   ```
4. En `deploy/.env` agrega `FCM_PROYECTO=<id del proyecto>` y reinicia el worker. Su registro debe decir "push activado".

### En la app

La app ya trae el cliente de Firebase, pero solo lo activa si se compila con los datos de la app Android del proyecto (Configuración del proyecto > Tus apps). Agrégalos a `android/local.properties`, que está fuera de git:

```properties
saludFamiliar.fcm.proyecto=<ID del proyecto>
saludFamiliar.fcm.appId=<ID de la app, 1:...:android:...>
saludFamiliar.fcm.apiKey=<clave de API web del proyecto>
saludFamiliar.fcm.remitente=<número del remitente (Project number)>
```

Sin esos datos la app no usa Firebase y se entera de los avisos por la sincronización cada 15 minutos. Con ellos, al ingresar registra su token en el servidor y cada push muestra solo "Hay un aviso familiar" con la indicación de conectarse a la red privada para ver el detalle.
