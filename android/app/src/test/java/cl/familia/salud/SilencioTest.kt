package cl.familia.salud

import cl.familia.salud.alarmas.Silencio
import cl.familia.salud.ui.avisos.armarPreferencias
import java.time.LocalTime
import java.time.ZoneId
import java.time.ZonedDateTime
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class SilencioTest {
    private fun a(h: Int, m: Int = 0) = ZonedDateTime.of(2026, 3, 2, h, m, 0, 0, ZoneId.of("America/Santiago")).toInstant()

    @Test
    fun `por defecto las tomas suenan aunque sea horario de silencio`() {
        val s = Silencio(LocalTime.of(22, 0), LocalTime.of(7, 0), "America/Santiago", tomasSuenan = true)
        assertTrue(s.activo(a(23)) && s.activo(a(6, 59)))
        assertFalse(s.activo(a(7)) || s.activo(a(21, 59)))
        assertFalse(s.silenciarToma(a(23)))
    }

    @Test
    fun `solo si la persona lo desactiva expresamente la toma va sin sonido`() {
        val s = Silencio(LocalTime.of(22, 0), LocalTime.of(7, 0), "America/Santiago", tomasSuenan = false)
        assertTrue(s.silenciarToma(a(23)))
        assertFalse(s.silenciarToma(a(12)))
        assertFalse(Silencio(null, null, "America/Santiago", false).silenciarToma(a(23)))
    }

    @Test
    fun `preferencias validan el horario`() {
        val p = armarPreferencias("22:00", "7:00", true, setOf("stock_bajo")).getOrThrow()
        assertEquals(listOf("22:00", "07:00", "stock_bajo"), listOf(p.silencioDesde, p.silencioHasta) + p.tiposDesactivados!!)
        assertTrue(armarPreferencias("22:00", "", true, emptySet()).isFailure)
        assertTrue(armarPreferencias("25:00", "07:00", true, emptySet()).isFailure)
    }
}
