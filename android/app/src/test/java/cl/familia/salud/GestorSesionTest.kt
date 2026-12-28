package cl.familia.salud

import cl.familia.salud.sesion.AlmacenEnMemoria
import cl.familia.salud.sesion.GestorSesion
import cl.familia.salud.sesion.Renovacion
import cl.familia.salud.sesion.SESION_CERRADA
import cl.familia.salud.sesion.Tokens
import java.util.concurrent.atomic.AtomicInteger
import kotlinx.coroutines.async
import kotlinx.coroutines.awaitAll
import kotlinx.coroutines.delay
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class GestorSesionTest {
    private val inicial = Tokens("acceso-1", "renovacion-1", "dispositivo")

    @Test
    fun `renovaciones simultaneas llaman una sola vez al servidor`() = runTest {
        val llamadas = AtomicInteger()
        val gestor = GestorSesion(AlmacenEnMemoria(inicial), {
            llamadas.incrementAndGet()
            delay(100)
            Renovacion.Nueva(Tokens("acceso-2", "renovacion-2", "dispositivo"))
        })
        val tokens = (1..5).map { async { gestor.renovar("acceso-1") } }.awaitAll()
        assertEquals(1, llamadas.get())
        assertEquals(List(5) { "acceso-2" }, tokens)
    }

    @Test
    fun `sesion rechazada borra tokens y datos locales`() = runTest {
        var datosBorrados = false
        val almacen = AlmacenEnMemoria(inicial)
        val gestor = GestorSesion(almacen, { Renovacion.Rechazada }, alCerrar = { datosBorrados = true })
        assertNull(gestor.renovar("acceso-1"))
        assertNull(almacen.leer())
        assertTrue(datosBorrados)
        assertFalse(gestor.activa.value)
        assertEquals(SESION_CERRADA, gestor.aviso.value)
    }

    @Test
    fun `sin conexion conserva la sesion`() = runTest {
        val gestor = GestorSesion(AlmacenEnMemoria(inicial), { Renovacion.SinConexion })
        assertNull(gestor.renovar("acceso-1"))
        assertTrue(gestor.activa.value)
        assertEquals("acceso-1", gestor.tokenAcceso())
    }

    @Test
    fun `cerrar sesion borra los tokens`() {
        val almacen = AlmacenEnMemoria(inicial)
        GestorSesion(almacen, { Renovacion.SinConexion }).cerrar()
        assertNull(almacen.leer())
    }
}
