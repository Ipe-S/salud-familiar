# Restauración completa

Objetivo: el servicio funcionando en un equipo limpio en **menos de 2 horas**, con los mismos integrantes, registros y documentos que el respaldo. Imprime esta guía y guárdala junto a las claves.

## Lo que necesitas

| Qué | Dónde está |
| --- | --- |
| Contraseña de restic | Fuera del servidor (papel y gestor de contraseñas) |
| Acceso al repositorio | Disco de respaldo, disco externo o credenciales de B2 |
| Código del proyecto | `https://github.com/Ipe-S/salud-familiar` (o una copia local) |
| Clave de documentos | En el respaldo de claves (`claves/documentos`). Sin ella los documentos restaurados no se pueden abrir |
| Clave de firma de Android | En el respaldo de claves (solo para publicar versiones nuevas de la app) |

## Pasos

Anota la hora de inicio.

### 1. Preparar el equipo (≈ 30 min)

Debian 13 con git y Docker Engine con el plugin Compose, según la guía oficial: https://docs.docker.com/engine/install/debian/

```bash
sudo apt update && sudo apt install -y git
sudo mkdir -p /mnt/datos/salud-familiar && cd /mnt/datos/salud-familiar
sudo git clone https://github.com/Ipe-S/salud-familiar.git repo
```

Si el equipo guardará datos reales, la carpeta de datos debe estar en una partición cifrada (LUKS).

### 2. Configurar el stack (≈ 10 min)

Sigue "Primera instalación en el servidor" de `deploy/README.md`: `.env`, contraseña nueva de la base y carpeta de PostgreSQL vacía. **No** ejecutes `docker compose up` todavía.

### 3. Conectar el respaldo (≈ 10 min)

```bash
cd /mnt/datos/salud-familiar/repo/deploy/respaldo
cp respaldo.env.ejemplo respaldo.env && chmod 600 respaldo.env
# RESTIC_REPOSITORY: el disco de respaldo o el repositorio externo
# RESTIC_PASSWORD_FILE: archivo con la contraseña de restic
# DOCUMENTOS=/mnt/datos/salud-familiar/documentos y CLAVES=/mnt/datos/salud-familiar/claves
sudo mkdir -p /root/.config/salud-familiar
sudo nano /root/.config/salud-familiar/restic.pass   # pegar la contraseña
sudo chmod 600 /root/.config/salud-familiar/restic.pass
```

Comprueba el acceso: `docker run --rm -v <repositorio>:/repo -v /root/.config/salud-familiar/restic.pass:/p:ro -e RESTIC_REPOSITORY=/repo -e RESTIC_PASSWORD_FILE=/p restic/restic:0.17.3 snapshots`

Si el repositorio es B2, agrega `--env-file /root/.config/salud-familiar/b2.env` y usa `RESTIC_REPOSITORY=b2:<bucket>:salud-familiar`. En `respaldo.env` pon ese mismo valor en `RESTIC_REPOSITORY` y la ruta del archivo en `RESTIC_ENV_EXTERNO`.

### 4. Restaurar (≈ 10 min)

```bash
sudo ./restaurar.sh            # o: sudo ./restaurar.sh <id-de-snapshot>
```

El script inicia PostgreSQL, recupera el último volcado y lo carga, recupera los documentos cifrados y las claves (incluida la de documentos, que deja en `deploy/secrets/documentos_clave.txt`), inicia la API y compara la cantidad de filas de cada tabla y de documentos con la registrada al momento del respaldo. Debe terminar con **"Restauración correcta"** y con **"Páginas de documentos verificadas: N correctas, 0 dañadas"**: esa línea comprueba que cada documento restaurado se descifra y coincide con su huella. Se niega a continuar si la base ya tiene tablas.

Para abrir un documento a mano: ingresa en `http://127.0.0.1:8090/docs` y usa `GET /integrantes/{id}/documentos/{documento}/paginas/1`.

### 5. Acceso desde los teléfonos (≈ 20 min)

1. Instala Tailscale, ingresa y renombra el equipo con el mismo nombre neutro que tenía (`nodo-casa`).
2. Actualiza la IP 100.x de `servidor-casa` en la política del tailnet (`deploy/tailscale/politica.hujson`).
3. `sudo tailscale serve --bg --https=8443 http://127.0.0.1:8090`
4. Desde un teléfono, abre la app: debe pedir desbloqueo y mostrar la familia sin volver a ingresar.

### 6. Respaldos en el equipo nuevo (≈ 10 min)

Sigue "Instalación en el servidor" de `deploy/respaldo/README.md` (sin `iniciar` si reutilizas el mismo repositorio) y ejecuta un respaldo manual.

Anota la hora de término. Si pasaron más de 2 horas, anota qué paso tardó y mejora esta guía.

## Simulacro

Cada 6 meses, repite los pasos en otro equipo o en una máquina virtual, sin tocar el servidor en uso. Omite el paso 5 mientras el servidor original siga activo, para no duplicar `nodo-casa` en el tailnet. El resultado esperado es "Restauración correcta" e ingresar con una cuenta en `http://127.0.0.1:8090/docs` del equipo nuevo.

| Fecha | Origen | Duración | Resultado |
| --- | --- | --- | --- |
| 2026-12-28 | Backblaze B2, VM limpia en Proxmox | 5 min 11 s (pasos 1 a 4) | Conteos correctos en 17 tablas; ingreso y fichas correctas |

## Si los conteos no coinciden

No borres nada. Prueba con un snapshot anterior (`restic snapshots --tag postgres` muestra la lista) y revisa el registro del respaldo de ese día (`journalctl -u salud-respaldo`).
