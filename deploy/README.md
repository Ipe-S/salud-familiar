# Despliegue

Stack de Docker Compose para el servidor Debian 13 de la casa. Ubicación prevista: `/mnt/datos/salud-familiar`.

| Servicio | Imagen | Usuario | Red | Puerto |
| --- | --- | --- | --- | --- |
| `api` | `salud-familiar-server` | 10001 | `interna`, `publicacion` | `127.0.0.1:8090` |
| `worker` | `salud-familiar-server` | 10001 | `interna` | — |
| `db` | `postgres:17` | 999 | `interna` | — |

- La red `interna` no tiene salida a internet. Solo la API está además en `publicacion`, para que se pueda publicar su puerto.
- Ningún contenedor corre como root ni tiene acceso al socket de Docker. Todos usan `cap_drop: ALL` y `no-new-privileges`. La API y el worker tienen además el sistema de archivos de solo lectura.
- El puerto 8090 escucha solo en `127.0.0.1`. Desde la red de la familia se llega a él únicamente a través de `tailscale serve`.

## Primera instalación en el servidor

```bash
cd /mnt/datos/salud-familiar/repo/deploy
cp .env.example .env

# Contraseña de la base. La carpeta queda cerrada para otros usuarios del equipo; el archivo debe ser legible para los contenedores.
chmod 700 secrets
openssl rand -base64 32 | tr -d '\n' > secrets/db_password.txt
chmod 644 secrets/db_password.txt

# Datos de PostgreSQL en la partición cifrada (ver PG_DATA en .env)
sudo mkdir -p /mnt/datos/salud-familiar/postgres
sudo chown 999:999 /mnt/datos/salud-familiar/postgres
sudo chmod 700 /mnt/datos/salud-familiar/postgres

docker compose up -d --build --wait
curl -s http://127.0.0.1:8090/health   # {"status":"ok"}
```

Guarda una copia de `secrets/db_password.txt` fuera del servidor junto con las demás claves de recuperación.

## Prueba en Windows

Sin `.env`, los datos quedan en el volumen `pgdata` de Docker:

```powershell
cd deploy
if (-not (Test-Path secrets/db_password.txt)) {
  $b = New-Object byte[] 32
  [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($b)
  [Convert]::ToBase64String($b) | Set-Content -NoNewline secrets/db_password.txt
}
docker compose up -d --build --wait
curl.exe -s http://127.0.0.1:8090/health
docker compose down
```

## Volver a la versión anterior

```bash
docker compose down
TAG=<etiqueta-anterior> docker compose up -d --wait
```

## Acceso desde los teléfonos

Ver `tailscale/README.md`.

## Cuentas

Altas, bajas y recuperación de acceso: ver `../docs/cuentas.md`.

## Respaldo y restauración

Configuración diaria: `respaldo/README.md`. Restauración completa: `../docs/restauracion.md`.

## Servidor actual (VM en Proxmox)

| Elemento | Valor |
| --- | --- |
| VM | Debian 13, 2 núcleos, 4 GB, `salud-app` (Tailscale: `nodo-casa`) |
| Datos | Disco `sdb` cifrado con LUKS2, montado en `/mnt/datos` (desbloqueo manual) |
| Respaldo local | Disco `sdc` (ext4, sin cifrar: restic ya cifra), montado en `/mnt/respaldo` con `nofail` |
| Respaldo externo | Backblaze B2; credenciales en `/root/.config/salud-familiar/b2.env` |
| Zona horaria | `America/Santiago` (el respaldo corre a las 03:30 hora de Chile) |

Los puntos de montaje vacíos tienen `chattr +i`: si un disco no está montado, nada puede escribir en el disco del sistema por error.

### Después de reiniciar la VM

La app queda detenida hasta abrir el disco cifrado. Por SSH:

```bash
sudo abrir-datos      # pide la frase de paso de LUKS, monta /mnt/datos e inicia el stack
```

El script está en `/usr/local/sbin/abrir-datos`:

```sh
#!/bin/sh
set -e
cryptsetup open /dev/disk/by-uuid/<UUID-de-sdb> datos
mount /dev/mapper/datos /mnt/datos
cd /mnt/datos/salud-familiar/repo/deploy && docker compose up -d --wait
```
