package cl.familia.salud

import androidx.room.Room
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import cl.familia.salud.datos.local.BaseLocal
import cl.familia.salud.datos.local.EnvioPendiente
import cl.familia.salud.datos.local.ResultadoSincronizacion
import cl.familia.salud.datos.local.Sincronizador
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.test.runTest
import okhttp3.OkHttpClient
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import okhttp3.mockwebserver.SocketPolicy
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.annotation.Config

private const val ABUELA = "11111111-1111-4111-8111-111111111111"
private const val NIETO = "22222222-2222-4222-8222-222222222222"

private fun atencion(id: String, integrante: String, version: Int = 1) = """{"id":"$id","integrante_id":"$integrante",
 "integrante":"Ficticia","tipo":"control","estado":"agendada","especialidad":null,"centro_id":null,
 "fecha":"2026-03-10T11:30:00Z","duracion_minutos":60,"zona_horaria":"America/Santiago","modalidad":"presencial",
 "profesional":null,"requiere_acompanante":false,"acompanante_id":null,"acompanante":null,"preparacion":null,
 "preparacion_desde":null,"llevar":null,"emitida":null,"dias_en_espera":null,"sugerida":null,
 "recordatorios_minutos":null,"serie_id":null,"notas":null,"resultado_esperado":null,"resultado_recibido":null,
 "privado":false,"version":$version,"actualizada":"2026-03-01T12:00:00Z"}"""

private fun integrante(id: String, nombre: String) = """{"id":"$id","nombre":"$nombre","parentesco":"abuela","acceso":"gestionar"}"""

private fun cambios(completa: Boolean, integrantes: List<String>, atenciones: List<String>, ocultas: List<String> = emptyList()) =
    """{"cursor":"2026-03-01T11:58:00Z","completa":$completa,"integrantes":[${integrantes.joinToString()}],
 "atenciones":[${atenciones.joinToString()}],"atenciones_ocultas":[${ocultas.joinToString { "\"$it\"" }}],
 "medicamentos":[],"tomas":[],"retiros":[],"retiros_encargado":[],"fichas":[],"fichas_pantalla_bloqueada":[],
 "preferencias":{"silencio_desde":null,"silencio_hasta":null,"zona_horaria":"America/Santiago","criticos_en_silencio":true,"tipos_desactivados":[]}}"""

@RunWith(AndroidJUnit4::class)
@Config(sdk = [34])
class SincronizadorTest {
    private val servidor = MockWebServer()
    private lateinit var base: BaseLocal
    private lateinit var sync: Sincronizador

    @Before
    fun preparar() {
        servidor.start()
        base = Room.inMemoryDatabaseBuilder(ApplicationProvider.getApplicationContext(), BaseLocal::class.java)
            .allowMainThreadQueries().build()
        sync = Sincronizador(base, servidor.url("/").toString(), OkHttpClient())
    }

    @After
    fun cerrar() {
        base.close()
        servidor.shutdown()
    }

    private fun ok(cuerpo: String = "{}") = MockResponse().setResponseCode(200).setBody(cuerpo)

    @Test
    fun `un corte a mitad de envio se reintenta con la misma clave`() = runTest {
        sync.encolar("PUT", "/integrantes/$ABUELA/medicamentos/m/tomas/m:2026-03-01T08:00", """{"estado":"tomada"}""", "Toma")
        servidor.enqueue(MockResponse().setSocketPolicy(SocketPolicy.DISCONNECT_AFTER_REQUEST))
        assertEquals(ResultadoSincronizacion.SinConexion, sync.sincronizar())
        assertEquals(1, base.dao().pendientes().single().intentos)

        servidor.enqueue(ok())
        servidor.enqueue(ok(cambios(true, listOf(integrante(ABUELA, "Abuela")), emptyList())))
        assertEquals(ResultadoSincronizacion.Lista(0), sync.sincronizar())
        val primera = servidor.takeRequest()
        val segunda = servidor.takeRequest()
        assertEquals(primera.getHeader("Idempotency-Key"), segunda.getHeader("Idempotency-Key"))
        assertEquals("PUT", segunda.method)
        assertEquals(0, base.dao().cantidadEnvios())
    }

    @Test
    fun `un conflicto de version queda para que la persona elija`() = runTest {
        sync.encolar("PATCH", "/integrantes/$ABUELA/atenciones/a1", """{"version":1}""", "Cambio de hora")
        servidor.enqueue(MockResponse().setResponseCode(409).setBody("""{"detail":"Otra persona cambió","actual":{}}"""))
        servidor.enqueue(ok(cambios(true, listOf(integrante(ABUELA, "Abuela")), emptyList())))
        assertEquals(ResultadoSincronizacion.Lista(1), sync.sincronizar())
        val envio = base.dao().envios().first().single()
        assertEquals(EnvioPendiente.CONFLICTO, envio.estado)
        assertTrue(envio.respuesta!!.contains("actual"))
    }

    @Test
    fun `una solicitud en curso en el servidor se reintenta mas tarde`() = runTest {
        sync.encolar("POST", "/integrantes/$ABUELA/atenciones", """{"tipo":"control"}""", "Nueva atención")
        servidor.enqueue(MockResponse().setResponseCode(409).setHeader("Retry-After", "5").setBody("{}"))
        assertEquals(ResultadoSincronizacion.SinConexion, sync.sincronizar())
        assertEquals(EnvioPendiente.PENDIENTE, base.dao().pendientes().single().estado)
    }

    @Test
    fun `aplica cambios y borra lo que ya no es accesible`() = runTest {
        servidor.enqueue(ok(cambios(true, listOf(integrante(ABUELA, "Abuela"), integrante(NIETO, "Nieto")),
            listOf(atencion("aaaaaaaa-0000-4000-8000-000000000001", ABUELA), atencion("aaaaaaaa-0000-4000-8000-000000000002", NIETO), atencion("aaaaaaaa-0000-4000-8000-000000000003", ABUELA)))))
        sync.sincronizar()
        assertEquals(3, base.dao().atenciones().size)
        assertNull(servidor.takeRequest().requestUrl!!.queryParameter("desde"))

        servidor.enqueue(ok(cambios(false, listOf(integrante(ABUELA, "Abuela")), listOf(atencion("aaaaaaaa-0000-4000-8000-000000000001", ABUELA, 2)), listOf("aaaaaaaa-0000-4000-8000-000000000003"))))
        sync.sincronizar()
        assertEquals("2026-03-01T11:58Z", servidor.takeRequest().requestUrl!!.queryParameter("desde"))
        assertEquals(listOf("aaaaaaaa-0000-4000-8000-000000000001" to 2), base.dao().atenciones().map { it.id to it.version })
        assertEquals(listOf("Abuela"), base.dao().listaIntegrantes().map { it.nombre })
    }
}
