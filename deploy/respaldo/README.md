# Respaldo

`respaldar.sh` hace, cada día:

1. Volcado de PostgreSQL (`pg_dump`) y conteo de filas por tabla, en una carpeta temporal que se borra al terminar.
2. Respaldo cifrado con restic del volcado y de los documentos.
3. Retención: 7 diarios, 4 semanales y 12 mensuales.
4. `restic check` con lectura de un 5 % de los datos.
5. Copia al destino externo, con la misma retención y verificación.
6. Registro del resultado en la app. Si algo falla, los administradores reciben un aviso. El worker además avisa si no hay respaldo local correcto en 36 horas o copia externa en 7 días.

restic corre en Docker (`restic/restic`); no hay que instalarlo en el servidor.

## Instalación en el servidor

```bash
cd /mnt/datos/salud-familiar/repo/deploy/respaldo
cp respaldo.env.ejemplo respaldo.env && chmod 600 respaldo.env     # ajustar rutas

sudo mkdir -p /root/.config/salud-familiar
openssl rand -base64 32 | sudo tee /root/.config/salud-familiar/restic.pass >/dev/null
sudo chmod 600 /root/.config/salud-familiar/restic.pass

sudo ./respaldar.sh iniciar        # crea el repositorio principal y el externo
sudo ./respaldar.sh respaldar      # primera ejecución manual

sudo cp salud-respaldo.service salud-respaldo.timer /etc/systemd/system/
sudo systemctl daemon-reload && sudo systemctl enable --now salud-respaldo.timer
systemctl list-timers salud-respaldo.timer
```

Ajusta la ruta de `ExecStart` en `salud-respaldo.service` si el repositorio no está en `/mnt/datos/salud-familiar/repo`.

**Guarda la contraseña de restic fuera del servidor** (papel en un lugar seguro y un gestor de contraseñas). Sin ella los respaldos no se pueden leer.

## Destino externo

Cualquier repositorio de restic sirve. Opciones gratuitas:

| Opción | `RESTIC_REPOSITORY_EXTERNO` | Notas |
| --- | --- | --- |
| Disco USB que rota con un familiar | `/mnt/usb-externo/salud-familiar` | Llevar el disco al menos cada 7 días |
| Backblaze B2 | `b2:bucket:salud-familiar` | 10 GB gratis. Clave de aplicación limitada a ese bucket; `B2_ACCOUNT_ID` y `B2_ACCOUNT_KEY` en el archivo de `RESTIC_ENV_EXTERNO` (permisos 600) |

Si el disco no está montado, restic no encuentra el repositorio y el respaldo falla con aviso; nunca escribe en el disco del sistema por error.

## Revisar

```bash
journalctl -u salud-respaldo --since today
docker compose -f ../docker-compose.yml exec db psql -U salud -d salud -c \
  "SELECT destination, finished_at, ok, size_bytes, integrity_ok, error FROM backup_run ORDER BY id DESC LIMIT 6"
```

Para probar el aviso de falla: desmonta el disco externo (o cambia `RESTIC_REPOSITORY_EXTERNO` a una ruta vacía) y ejecuta `sudo ./respaldar.sh respaldar`. Debe terminar con estado 1 y los administradores deben ver en la app "Falló el último respaldo".
