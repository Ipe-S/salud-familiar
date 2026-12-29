package cl.familia.salud

import android.app.Application
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.test.hasClickAction
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onAllNodesWithText
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollTo
import androidx.compose.ui.unit.Density
import androidx.compose.ui.unit.dp
import androidx.room.Room
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import cl.familia.salud.api.models.ItemRetiro
import cl.familia.salud.datos.local.BaseLocal
import cl.familia.salud.datos.local.RetiroLocal
import cl.familia.salud.ui.TemaSalud
import cl.familia.salud.ui.agenda.cuerpoCierre
import cl.familia.salud.ui.agenda.cuerpoReprogramar
import cl.familia.salud.ui.retiros.PantallaRetiros
import cl.familia.salud.ui.retiros.cuerpoResultado
import java.util.UUID
import kotlinx.coroutines.runBlocking
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.jsonObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.annotation.Config

private const val MED = "00000000-0000-4000-8000-000000000001"
private const val RETIRO = """{"id":"cccccccc-0000-4000-8000-000000000001","integrante":"Abuela Ficticia","fecha":"2030-03-10",
 "ventana":"08:00 a 12:00","lugar":"cesfam","centro":{"nombre":"CESFAM Ficticio","direccion":"Calle 1","telefono":"+56 2 2000 0000"},
 "medicamentos":[{"medicamento_id":"$MED","nombre":"Losartán","esperado":"60.00","recibido":null}],
 "llevar":"carnet de la abuela","estado":"programado"}"""

@RunWith(AndroidJUnit4::class)
@Config(application = Application::class, qualifiers = "w360dp-h640dp")
class RetirosAppTest {
    @get:Rule val compose = createComposeRule()

    @Test
    fun `resultado del retiro valida cantidades de una entrega parcial`() {
        val items = listOf(ItemRetiro(UUID.fromString(MED), "Losartán", "60.00", null))
        val parcial = Json.parseToJsonElement(cuerpoResultado("parcial", items, mapOf(MED to "30")).getOrThrow()).jsonObject
        assertEquals("\"parcial\"", parcial["estado"].toString())
        assertTrue(parcial["recibidos"].toString().contains("\"cantidad\":\"30\""))
        assertTrue(cuerpoResultado("parcial", items, mapOf(MED to "61")).isFailure)
        assertTrue(cuerpoResultado("parcial", items, emptyMap()).isFailure)
        assertEquals("[]", Json.parseToJsonElement(cuerpoResultado("sin_stock", items, emptyMap()).getOrThrow()).jsonObject["recibidos"].toString())
    }

    @Test
    fun `reprogramar y cerrar arman lo que pide el servidor`() {
        val r = Json.parseToJsonElement(cuerpoReprogramar("17-3-2030", "9:30", "America/Santiago").getOrThrow()).jsonObject
        assertEquals("\"2030-03-17T09:30-03:00\"", r["fecha"].toString())
        assertTrue(cuerpoReprogramar("17/3/2030", "9:30", "America/Santiago").isFailure)
        val c = Json.parseToJsonElement(cuerpoCierre("Control normal", "24-3-2030", "3").getOrThrow()).jsonObject
        assertEquals(listOf("\"Control normal\"", "\"2030-03-24\"", "3"), listOf(c["notas"], c["resultado_esperado"], c["proximo_control_meses"]).map { it.toString() })
        assertTrue(cuerpoCierre("", "", "40").isFailure)
    }

    @Test
    fun `el encargado ve su retiro sin conexion y registra el resultado`() {
        val base = Room.inMemoryDatabaseBuilder(ApplicationProvider.getApplicationContext(), BaseLocal::class.java).allowMainThreadQueries().build()
        runBlocking { base.dao().guardarRetiros(listOf(RetiroLocal("cccccccc-0000-4000-8000-000000000001", null, true, RETIRO))) }
        val enviados = mutableListOf<Pair<String, String>>()
        compose.setContent {
            CompositionLocalProvider(LocalDensity provides Density(LocalDensity.current.density, 2f)) {
                TemaSalud { PantallaRetiros(base.dao()) { _, ruta, cuerpo, _ -> enviados += ruta to cuerpo } }
            }
        }
        compose.waitUntil(5000) { compose.onAllNodesWithText("Me toca retirar").fetchSemanticsNodes().isNotEmpty() }
        compose.onNodeWithText("carnet de la abuela").performScrollTo().assertExists()
        compose.onNodeWithText("Losartán (60)").performScrollTo().assertExists()
        compose.onAllNodes(hasClickAction()).fetchSemanticsNodes().forEach { n ->
            assertTrue(with(compose.density) { n.size.height.toDp() } >= 48.dp)
        }
        compose.onNodeWithText("Retiré todo").performScrollTo().performClick()
        compose.waitUntil(5000) { enviados.isNotEmpty() }
        assertEquals("/retiros/cccccccc-0000-4000-8000-000000000001/resultado", enviados.single().first)
        base.close()
    }
}

class RecetaTest {
    @org.junit.Test
    fun `la receta exige cantidades fechas y entregas validas`() {
        val ok = cl.familia.salud.ui.retiros.cuerpoReceta("simple", "1-3-2030", "31-8-2030", "6", "cesfam", mapOf(MED to "60"))
        org.junit.Assert.assertTrue(ok.getOrThrow().contains("\"entregas\":6") && ok.getOrThrow().contains("\"lugar_retiro\":\"cesfam\""))
        org.junit.Assert.assertTrue(cl.familia.salud.ui.retiros.cuerpoReceta("simple", "1-3-2030", "1-2-2030", "6", null, mapOf(MED to "60")).isFailure)
        org.junit.Assert.assertTrue(cl.familia.salud.ui.retiros.cuerpoReceta("simple", "1-3-2030", "31-8-2030", "6", null, emptyMap()).isFailure)
        org.junit.Assert.assertTrue(cl.familia.salud.ui.retiros.cuerpoReceta("simple", "1-3-2030", "31-8-2030", "30", null, mapOf(MED to "60")).isFailure)
    }
}

class StockTest {
    @org.junit.Test
    fun `el ajuste envia lo contado y los demas una cantidad positiva`() {
        org.junit.Assert.assertEquals("""{"tipo":"ajuste","contada":"0"}""", cl.familia.salud.ui.medicamentos.cuerpoMovimiento("ajuste", "0").getOrThrow())
        org.junit.Assert.assertEquals("""{"tipo":"compra","cantidad":"30"}""", cl.familia.salud.ui.medicamentos.cuerpoMovimiento("compra", "30").getOrThrow())
        org.junit.Assert.assertTrue(cl.familia.salud.ui.medicamentos.cuerpoMovimiento("perdida", "0").isFailure)
        org.junit.Assert.assertTrue(cl.familia.salud.ui.medicamentos.cuerpoMovimiento("compra", "muchas").isFailure)
    }
}

class SerieEnAtencionTest {
    @org.junit.Test
    fun `solo una terapia lleva la serie elegida`() {
        val i = cl.familia.salud.datos.local.IntegranteLocal("11111111-1111-4111-8111-111111111111", "Abuela", "abuela", "gestionar")
        val terapia = cl.familia.salud.ui.agenda.armarAtencion(i, cl.familia.salud.api.models.Atencion.Tipo.terapia, "10-3-2030", "10:00",
            "", "", "", false, serie = "s-1").getOrThrow()
        org.junit.Assert.assertTrue(terapia.cuerpo.contains("\"serie_id\":\"s-1\""))
        val control = cl.familia.salud.ui.agenda.armarAtencion(i, cl.familia.salud.api.models.Atencion.Tipo.control, "10-3-2030", "10:00",
            "", "", "", false, serie = "s-1").getOrThrow()
        org.junit.Assert.assertFalse(control.cuerpo.contains("serie_id"))
    }
}

class AcompananteTest {
    @org.junit.Test
    fun `asignar quitar y forzar el acompanante`() {
        org.junit.Assert.assertEquals("""{"cuenta_id":"c-1","forzar":false}""", cl.familia.salud.ui.agenda.cuerpoAcompanante("c-1", false))
        org.junit.Assert.assertEquals("""{"cuenta_id":null,"forzar":false}""", cl.familia.salud.ui.agenda.cuerpoAcompanante(null, false))
        org.junit.Assert.assertEquals("""{"cuenta_id":"c-1","forzar":true}""", cl.familia.salud.ui.agenda.cuerpoAcompanante("c-1", true))
    }
}

class EstadoTratamientoTest {
    @org.junit.Test
    fun `suspender exige motivo y reactivar no`() {
        org.junit.Assert.assertTrue(cl.familia.salud.ui.medicamentos.cuerpoEstado("suspendido", " ").isFailure)
        org.junit.Assert.assertEquals("""{"estado":"suspendido","motivo":"lo indicó el médico"}""",
            cl.familia.salud.ui.medicamentos.cuerpoEstado("suspendido", "lo indicó el médico").getOrThrow())
        org.junit.Assert.assertEquals("""{"estado":"activo"}""", cl.familia.salud.ui.medicamentos.cuerpoEstado("activo", "").getOrThrow())
    }
}

class RecordatoriosTest {
    @org.junit.Test
    fun `los plazos por defecto no se envian y los cambiados si`() {
        val i = cl.familia.salud.datos.local.IntegranteLocal("11111111-1111-4111-8111-111111111111", "Abuela", "abuela", "gestionar")
        val tipo = cl.familia.salud.api.models.Atencion.Tipo.control
        val porDefecto = cl.familia.salud.ui.agenda.armarAtencion(i, tipo, "10-3-2030", "10:00", "", "", "", false).getOrThrow()
        org.junit.Assert.assertFalse(porDefecto.cuerpo.contains("recordatorios_minutos"))
        val solo3h = cl.familia.salud.ui.agenda.armarAtencion(i, tipo, "10-3-2030", "10:00", "", "", "", false, recordatorios = setOf(180)).getOrThrow()
        org.junit.Assert.assertTrue(solo3h.cuerpo.contains("\"recordatorios_minutos\":[180]"))
    }
}
