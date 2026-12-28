package cl.familia.salud

import cl.familia.salud.bloqueo.PoliticaBloqueo
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class PoliticaBloqueoTest {
    private var ahora = 1_000_000L
    private val politica = PoliticaBloqueo(ahora = { ahora })

    private fun enFondo(ms: Long) {
        politica.alIrAlFondo()
        ahora += ms
        politica.alVolver()
    }

    @Test
    fun `parte bloqueada al abrir la app`() = assertTrue(politica.bloqueada.value)

    @Test
    fun `menos de 5 minutos en segundo plano no bloquea`() {
        politica.desbloquear()
        enFondo(4 * 60_000L + 59_999L)
        assertFalse(politica.bloqueada.value)
    }

    @Test
    fun `5 minutos en segundo plano bloquea`() {
        politica.desbloquear()
        enFondo(5 * 60_000L)
        assertTrue(politica.bloqueada.value)
    }

    @Test
    fun `cada salida al fondo cuenta por separado`() {
        politica.desbloquear()
        repeat(3) { enFondo(4 * 60_000L) }
        assertFalse(politica.bloqueada.value)
    }

    @Test
    fun `volver sin haber salido no cambia nada`() {
        politica.desbloquear()
        ahora += 60 * 60_000L
        politica.alVolver()
        assertFalse(politica.bloqueada.value)
    }
}
