package cl.familia.salud

import cl.familia.salud.datos.Repositorio
import cl.familia.salud.datos.Resultado
import cl.familia.salud.datos.llamar
import cl.familia.salud.red.renovadorRemoto
import cl.familia.salud.sesion.AlmacenEnMemoria
import cl.familia.salud.sesion.GestorSesion
import cl.familia.salud.sesion.Tokens
import kotlinx.coroutines.test.runTest
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class AutenticadorTest {
    private val servidor = MockWebServer().apply { start() }
    private val url = servidor.url("/").toString()
    private val dispositivo = "6f1c2a3e-0000-4000-8000-000000000001"

    private fun json(codigo: Int, cuerpo: String) =
        MockResponse().setResponseCode(codigo).setHeader("Content-Type", "application/json").setBody(cuerpo)

    private fun sesion(n: Int) =
        """{"token_acceso":"acceso-$n","token_renovacion":"renovacion-$n","expira_en":900,"dispositivo_id":"$dispositivo"}"""

    private val cuenta = """{"id":"$dispositivo","usuario":"ana.prueba","administrador":false,"integrante_id":"$dispositivo"}"""

    private fun repositorio(): Repositorio {
        val gestor = GestorSesion(AlmacenEnMemoria(Tokens("acceso-1", "renovacion-1", dispositivo)), renovadorRemoto(url))
        return Repositorio(url, gestor)
    }

    @After
    fun cerrar() = servidor.shutdown()

    @Test
    fun `token vencido se renueva y la solicitud se repite`() = runTest {
        servidor.enqueue(json(401, """{"detail":"Sesión no válida."}"""))
        servidor.enqueue(json(200, sesion(2)))
        servidor.enqueue(json(200, cuenta))
        val repo = repositorio()

        val r = llamar { repo.cuentas.cuentaActual() }

        assertTrue(r is Resultado.Ok)
        assertEquals("Bearer acceso-1", servidor.takeRequest().getHeader("Authorization"))
        assertEquals("/sesiones/renovar", servidor.takeRequest().path)
        assertEquals("Bearer acceso-2", servidor.takeRequest().getHeader("Authorization"))
        assertEquals("acceso-2", repo.gestor.tokenAcceso())
    }

    @Test
    fun `dispositivo revocado cierra la sesion`() = runTest {
        servidor.enqueue(json(401, """{"detail":"Sesión no válida."}"""))
        servidor.enqueue(json(401, """{"detail":"Sesión no válida."}"""))
        val repo = repositorio()

        val r = llamar { repo.cuentas.cuentaActual() }

        assertEquals(401, (r as Resultado.Error).codigo)
        assertFalse(repo.gestor.activa.value)
        assertEquals(null, repo.gestor.tokenAcceso())
    }

    @Test
    fun `ingreso guarda la sesion y muestra el mensaje del servidor si falla`() = runTest {
        servidor.enqueue(json(401, """{"detail":"Usuario o contraseña incorrectos."}"""))
        servidor.enqueue(json(200, sesion(5)))
        val repo = Repositorio(url, GestorSesion(AlmacenEnMemoria(), renovadorRemoto(url)))

        val malo = repo.ingresar("ana.prueba", "equivocada", "Teléfono")
        assertEquals("Usuario o contraseña incorrectos.", (malo as Resultado.Error).mensaje)
        assertFalse(repo.gestor.activa.value)

        assertTrue(repo.ingresar("ana.prueba", "contraseña-correcta", "Teléfono") is Resultado.Ok)
        assertEquals("acceso-5", repo.gestor.tokenAcceso())
        assertEquals(null, servidor.takeRequest().getHeader("Authorization"))
    }

    @Test
    fun `sin servidor se informa la falta de conexion`() = runTest {
        servidor.shutdown()
        val r = repositorio().ingresar("ana.prueba", "contraseña-correcta", "Teléfono")
        assertTrue((r as Resultado.Error).mensaje.contains("Tailscale"))
    }
}
