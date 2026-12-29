package cl.familia.salud

import android.app.Application
import android.content.Intent
import android.provider.CalendarContract
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollTo
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import cl.familia.salud.datos.local.AtencionLocal
import cl.familia.salud.ui.TemaSalud
import cl.familia.salud.ui.agenda.PantallaAtencion
import cl.familia.salud.ui.agenda.TITULO_CALENDARIO
import cl.familia.salud.ui.documentos.cuerpoResumen
import cl.familia.salud.ui.ges.armarEtapa
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.Shadows.shadowOf
import org.robolectric.annotation.Config

private const val ABUELA = "11111111-1111-4111-8111-111111111111"
private const val ID = "aaaaaaaa-0000-4000-8000-000000000009"
private const val JSON = """{"id":"$ID","integrante_id":"$ABUELA","integrante":"Abuela Ficticia","tipo":"control",
 "estado":"agendada","especialidad":"cardiología","centro_id":null,"fecha":"2030-03-10T11:30:00Z","duracion_minutos":45,
 "zona_horaria":"America/Santiago","modalidad":"presencial","profesional":"Dra. Ficticia","requiere_acompanante":false,
 "acompanante_id":null,"acompanante":null,"preparacion":null,"preparacion_desde":null,"llevar":null,"emitida":null,
 "dias_en_espera":null,"sugerida":null,"recordatorios_minutos":null,"serie_id":null,"notas":null,"resultado_esperado":null,
 "resultado_recibido":null,"privado":false,"version":1,"actualizada":"2030-03-01T12:00:00Z"}"""

@RunWith(AndroidJUnit4::class)
@Config(application = Application::class, qualifiers = "w360dp-h640dp")
class DocumentosAppTest {
    @get:Rule val compose = createComposeRule()
    private val app = ApplicationProvider.getApplicationContext<Application>()

    @Test
    fun `el calendario se propone con titulo generico despues de advertir`() {
        compose.setContent { TemaSalud { PantallaAtencion(AtencionLocal(ID, ABUELA, 0, "agendada", 1, JSON), true, { _, _, _, _ -> }, {}) } }
        compose.onNodeWithText("Agregar a mi calendario").performScrollTo().performClick()
        compose.onNodeWithText("puede sincronizarse con Google u otros servicios", substring = true).assertExists()
        assertNull(shadowOf(app).nextStartedActivity)
        compose.onNodeWithText("Continuar").performClick()
        val intent = shadowOf(app).nextStartedActivity
        assertEquals(Intent.ACTION_INSERT, intent.action)
        assertEquals(CalendarContract.Events.CONTENT_URI, intent.data)
        assertEquals(TITULO_CALENDARIO, intent.getStringExtra(CalendarContract.Events.TITLE))
        assertEquals("Compromiso familiar", TITULO_CALENDARIO)
        assertEquals(45 * 60_000L, intent.getLongExtra(CalendarContract.EXTRA_EVENT_END_TIME, 0) -
            intent.getLongExtra(CalendarContract.EXTRA_EVENT_BEGIN_TIME, 0))
        assertFalse(intent.hasExtra(CalendarContract.Events.EVENT_LOCATION))
        assertFalse(intent.hasExtra(CalendarContract.Events.DESCRIPTION))
        assertFalse(intent.extras!!.keySet().any { intent.extras!!.get(it).toString().contains("cardiología") })
    }

    @Test
    fun `la fecha limite gES exige su origen y no se calcula`() {
        assertTrue(armarEtapa("tratamiento", "30-4-2027", "", "").isFailure)
        val etapa = armarEtapa("tratamiento", "30-4-2027", "constancia GES", "").getOrThrow()
        assertEquals("2027-04-30", etapa.fechaLimite.toString())
        assertNull(armarEtapa("sospecha", "", "", "").getOrThrow().fechaLimite)
    }

    @Test
    fun `el resumen pide solo las secciones elegidas`() {
        val cuerpo = Json.parseToJsonElement(cuerpoResumen(setOf("preguntas", "medicamentos"), "¿Ejercicio?")).jsonObject
        assertEquals(listOf("\"medicamentos\"", "\"preguntas\""), cuerpo["secciones"]!!.jsonArray.map { it.toString() })
    }
}
