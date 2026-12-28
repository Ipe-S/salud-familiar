# Publicación con Tailscale

La API escucha solo en `127.0.0.1:8090`. `tailscale serve` la publica con HTTPS en el puerto 8443 del tailnet, sin abrir puertos del router.

## 1. Preparar el tailnet (una vez)

En la consola de administración de Tailscale:

1. **DNS**: activar MagicDNS y **HTTPS Certificates**.
2. **Machines**: cambiar el nombre del servidor a uno neutro, sin "salud" ni apellidos (por ejemplo `nodo-casa`). El nombre queda en los registros públicos de certificados.
3. **Machines**: anotar la IP 100.x del servidor.

## 2. Limitar el acceso

Abrir **Access controls** y combinar `politica.hujson` con la política actual:

- Reemplazar los correos de `group:familia` y `group:admin-casa`, y la IP de `servidor-casa`.
- Quitar la regla por defecto que permite todo (`"src": ["*"], "dst": ["*"]` en `grants`, o `"*:*"` en `acls`). Si queda, la restricción no sirve.
- Si la familia usa otros servicios del servidor, como los juegos, agregar una regla para cada puerto.
- No agregar a `group:familia` en la sección `ssh`.

Al guardar, Tailscale ejecuta la sección `tests` y rechaza la política si la familia puede llegar a SSH, Cockpit, Portainer o al puerto 8090.

## 3. Publicar la API (en el servidor)

```bash
cd /mnt/datos/salud-familiar/repo/deploy
docker compose up -d --wait
sudo tailscale serve --bg --https=8443 http://127.0.0.1:8090
tailscale serve status
```

La configuración se mantiene al reiniciar. Para quitarla: `sudo tailscale serve --https=8443 off`.

## 4. Verificar desde un teléfono

Con la app de Tailscale conectada y una cuenta de `group:familia`:

| Prueba | Resultado esperado |
| --- | --- |
| Abrir `https://nodo-casa.<tailnet>.ts.net:8443/health` en el navegador | `{"status":"ok"}` con candado válido |
| SSH a `nodo-casa:22` (por ejemplo con Termius o `nc -zv nodo-casa 22` en Termux) | No conecta |
| Abrir `http://nodo-casa:9090` (Cockpit) | No carga |
| Abrir `http://nodo-casa:9000` y `https://nodo-casa:9443` (Portainer) | No carga |
| Abrir `http://nodo-casa:8090/health` | No carga |
| Con Tailscale desconectado, abrir la URL de `/health` | No carga |

Repetir la primera fila con el wifi apagado (datos móviles) para comprobar que funciona fuera de casa.
