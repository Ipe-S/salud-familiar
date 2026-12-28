# Cuentas: altas, bajas y recuperación

Guía para quien administra el servidor. Los comandos se ejecutan en la carpeta `deploy/`, en el servidor o en el equipo de desarrollo, con el stack levantado (`docker compose up -d --wait`).

## Reglas

| Regla | Valor |
| --- | --- |
| Largo de la contraseña | Entre 12 y 128 caracteres |
| Intentos fallidos antes del bloqueo | 5 seguidos |
| Duración del bloqueo | 15 minutos (también para usuarios que no existen) |
| Sesión en un teléfono | Se mantiene mientras se use al menos una vez cada 60 días |
| Código de recuperación | Sirve una vez y vence en 1 hora; uno nuevo anula el anterior |

El nombre de usuario no distingue mayúsculas: `Ana.Perez` y `ana.perez` son la misma cuenta.

## 1. Primera cuenta administradora

```bash
docker compose exec api python -m app.cli crear-cuenta --usuario ana.perez --nombre "Ana Pérez" --nacimiento 1980-05-17 --parentesco madre --admin
```

El comando pide la contraseña dos veces y no la muestra en pantalla. Conviene crear **dos** administradores, para que uno pueda recuperar el acceso del otro.

## 2. Alta de un familiar

Con la invitación, el familiar crea su propia cuenta y elige su contraseña. Desde `/docs`, con la sesión de un administrador:

1. **POST /integrantes** registra al integrante: `nombre`, `nacimiento`, `parentesco` y, si quieres, `run`. Un menor de 18 años necesita `responsable_id`, que es la cuenta adulta que lo gestionará (búscala en **GET /cuentas**).
2. **POST /integrantes/{integrante_id}/invitacion** genera un código que sirve una vez y vence en 48 horas. Entrégalo en persona o por llamada.
3. El familiar ejecuta **POST /invitaciones/usar** con el código, el usuario y la contraseña que elija. Queda con sesión abierta en ese dispositivo.

Generar una invitación nueva anula la anterior. Un integrante que no usa la app, como un abuelo sin celular, no necesita invitación: queda como integrante gestionado y se le asignan cuidadores con **PUT /integrantes/{integrante_id}/permisos/{cuenta_id}**.

Si no puedes usar `/docs`, crea la cuenta con el comando, sin `--admin`, y entrega en persona una contraseña provisoria:

```bash
docker compose exec api python -m app.cli crear-cuenta --usuario jorge.perez --nombre "Jorge Pérez" --nacimiento 1950-09-03 --parentesco abuelo
```

## 3. Probar el ingreso

1. Abre `http://127.0.0.1:8090/docs` (o `https://<servidor>.<tailnet>.ts.net:8443/docs` desde el tailnet).
2. En **POST /sesiones** presiona *Try it out*, completa `usuario`, `contrasena` y `dispositivo` (por ejemplo "PC de Ana") y presiona *Execute*.
3. Copia el valor de `token_acceso` de la respuesta.
4. Presiona **Authorize** (arriba a la derecha), pega el token y confirma.
5. Ejecuta **GET /cuentas/yo**: debe mostrar el usuario.

El token de acceso dura 15 minutos. Después hay que renovarlo con **POST /sesiones/renovar** o volver a ingresar.

## 4. Dispositivos y teléfono perdido

- **GET /dispositivos** muestra los dispositivos con sesión abierta de la cuenta.
- **DELETE /dispositivos/{dispositivo_id}** cierra la sesión de uno de ellos. Ese teléfono queda fuera en su siguiente solicitud.
- **DELETE /sesiones/actual** cierra la sesión del dispositivo que hace la solicitud.

Si un teléfono usa un token de renovación que ya había usado (por ejemplo, porque alguien lo copió), el servidor cierra la sesión de ese teléfono y hay que volver a ingresar.

## 5. Recuperar el acceso

**Con otro administrador disponible:**

1. El administrador ingresa y ejecuta **POST /recuperaciones** con `{"usuario": "jorge.perez"}`.
2. La respuesta trae un código como `K7QM-3XPA-W9RT`. Entrégalo en persona o por llamada; no lo envíes por un grupo.
3. El familiar (o tú, a su lado) ejecuta **POST /recuperaciones/usar** con su usuario, el código y la contraseña nueva.
4. Se cierran todas sus sesiones y debe ingresar de nuevo con la contraseña nueva.

Un administrador no puede generar un código para su propia cuenta desde la API.

**Sin administrador disponible (emergencia, en el servidor):**

```bash
docker compose exec api python -m app.cli codigo-recuperacion --usuario ana.perez
```

El comando muestra el código en la pantalla. Se usa igual que en el paso 3 anterior. También quita el bloqueo por intentos fallidos al usarlo.

## 6. Baja de una cuenta

```bash
docker compose exec api python -m app.cli desactivar-cuenta --usuario jorge.perez
```

La cuenta no puede ingresar y se cierran sus sesiones en todos los dispositivos. El integrante y su información se mantienen. Para deshacerlo:

```bash
docker compose exec api python -m app.cli reactivar-cuenta --usuario jorge.perez
```

Archivar a un integrante (**POST /integrantes/{integrante_id}/archivar**) conserva su historial. La eliminación definitiva tiene dos pasos: **POST /integrantes/{integrante_id}/eliminacion** entrega un código de 10 minutos y **.../eliminacion/confirmar** borra al integrante, su cuenta y su información. Los respaldos anteriores la conservan hasta su vencimiento.
