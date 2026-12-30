package cl.familia.salud

import android.app.Application
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.semantics.SemanticsProperties
import androidx.compose.ui.semantics.getOrNull
import androidx.compose.ui.test.SemanticsMatcher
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
import cl.familia.salud.api.infrastructure.Serializer
import cl.familia.salud.api.models.Atencion
import cl.familia.salud.datos.Resultado
import cl.familia.salud.datos.local.AtencionLocal
import cl.familia.salud.datos.local.BaseLocal
import cl.familia.salud.datos.local.EnvioPendiente
import cl.familia.salud.datos.local.IntegranteLocal
import cl.familia.salud.datos.local.MedicamentoLocal
import cl.familia.salud.ui.TemaSalud
import cl.familia.salud.ui.agenda.PantallaAgenda
import cl.familia.salud.ui.agenda.PantallaNuevaAtencion
import cl.familia.salud.ui.agenda.armarAtencion
import cl.familia.salud.ui.medicamentos.PantallaMedicamentos
import cl.familia.salud.ui.medicamentos.PantallaNuevoTratamiento
import cl.familia.salud.ui.medicamentos.armarTratamiento
import cl.familia.salud.ui.pendientes.PantallaPendientes
import cl.familia.salud.ui.pendientes.conservarMio
import cl.familia.salud.ui.pendientes.diferencias
import java.time.ZoneId
import kotlinx.coroutines.runBlocking
import kotlinx.serialization.encodeToString
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.jsonObject
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.annotation.Config

private const val ABUELA = "11111111-1111-4111-8111-111111111111"
private const val ATENCION = "aaaaaaaa-0000-4000-8000-000000000001"
private val FECHA = java.time.Instant.now().plus(2, java.time.temporal.ChronoUnit.DAYS).truncatedTo(java.time.temporal.ChronoUnit.MINUTES)

/** Frases que sugerirían dosis o conducta clínica (spec medications: sin recomendaciones clínicas). */
val PROHIBIDAS = listOf("dosis doble", "duplica", "dupliques", "toma ahora", "tómala", "sáltate", "salta la", "aumenta",
    "disminuye", "reduce la", "recomendamos", "deberías", "debes tomar", "siguiente dosis", "suspende", "no te preocupes")

private fun atencionJson() = """{"id":"$ATENCION","integrante_id":"$ABUELA","integrante":"Abuela Ficticia","tipo":"examen",
 "estado":"agendada","especialidad":"laboratorio","centro_id":null,"fecha":"$FECHA","duracion_minutos":60,
 "zona_horaria":"America/Santiago","modalidad":"presencial","profesional":null,"requiere_acompanante":true,
 "acompanante_id":null,"acompanante":null,"preparacion":"ayuno desde las 22:00","preparacion_desde":null,"llevar":"orden médica",
 "emitida":null,"dias_en_espera":null,"sugerida":null,"recordatorios_minutos":null,"serie_id":null,"notas":null,
 "resultado_esperado":null,"resultado_recibido":null,"privado":false,"version":3,"actualizada":"2030-03-01T12:00:00Z"}"""

@RunWith(AndroidJUnit4::class)
@Config(application = Application::class, qualifiers = "w360dp-h640dp")
class PantallasAgendaTest {
    @get:Rule val compose = createComposeRule()
    private lateinit var base: BaseLocal
    private val dao get() = base.dao()

    @Before
    fun preparar() = runBlocking {
        base = Room.inMemoryDatabaseBuilder(ApplicationProvider.getApplicationContext(), BaseLocal::class.java)
            .allowMainThreadQueries().build()
        dao.guardarIntegrantes(listOf(IntegranteLocal(ABUELA, "Abuela Ficticia", "abuela", "gestionar")))
        val a = Serializer.kotlinxSerializationJson.decodeFromString<Atencion>(atencionJson())
        dao.guardarAtenciones(listOf(AtencionLocal(ATENCION, ABUELA, a.fecha!!.toInstant().toEpochMilli(), "agendada", 3, atencionJson())))
        val t = tratamiento()
        dao.guardarMedicamentos(listOf(MedicamentoLocal(t.id.toString(), ABUELA, "activo", 1,
            Serializer.kotlinxSerializationJson.encodeToString(t))))
    }

    @After fun cerrar() = base.close()

    /** Captura PNG en app/build/capturas para revisar el diseño sin teléfono (gráficos nativos de Robolectric). */
    private fun capturar(nombre: String, oscuro: Boolean, contenido: @Composable () -> Unit) {
        compose.setContent { cl.familia.salud.ui.TemaSalud(oscuro) { androidx.compose.material3.Surface { contenido() } } }
        compose.waitForIdle()
        val vista = (compose as androidx.compose.ui.test.junit4.AndroidComposeTestRule<*, *>).activity.window.decorView
        val imagen = android.graphics.Bitmap.createBitmap(vista.width, vista.height, android.graphics.Bitmap.Config.ARGB_8888)
        compose.runOnUiThread { vista.draw(android.graphics.Canvas(imagen)) }
        val archivo = java.io.File("build/capturas").apply { mkdirs() }.resolve("$nombre.png")
        archivo.outputStream().use { imagen.compress(android.graphics.Bitmap.CompressFormat.PNG, 100, it) }
    }

    @Test @org.robolectric.annotation.GraphicsMode(org.robolectric.annotation.GraphicsMode.Mode.NATIVE)
    fun `captura agenda clara`() = capturar("agenda-clara", false) { PantallaAgenda(dao, { null }, {}, {}, {}) }

    @Test @org.robolectric.annotation.GraphicsMode(org.robolectric.annotation.GraphicsMode.Mode.NATIVE)
    fun `captura agenda oscura`() = capturar("agenda-oscura", true) { PantallaAgenda(dao, { null }, {}, {}, {}) }

    @Test @org.robolectric.annotation.GraphicsMode(org.robolectric.annotation.GraphicsMode.Mode.NATIVE)
    fun `captura medicamentos clara`() = capturar("medicamentos-clara", false) {
        PantallaMedicamentos(dao, ABUELA, "Abuela Ficticia", true, { _, _, _ -> }, {}, {})
    }

    private fun mostrar(escala: Float, contenido: @Composable () -> Unit) = compose.setContent {
        CompositionLocalProvider(LocalDensity provides Density(LocalDensity.current.density, escala)) { TemaSalud(contenido) }
    }

    private fun tamanosYEncabezado(nombre: String) {
        compose.waitForIdle()
        val tocables = compose.onAllNodes(hasClickAction()).fetchSemanticsNodes()
        assertTrue("$nombre sin elementos tocables", tocables.isNotEmpty())
        tocables.forEach { n -> assertTrue("$nombre: elemento de ${with(compose.density) { n.size.height.toDp() }}",
            with(compose.density) { n.size.height.toDp() } >= 48.dp) }
        assertTrue(compose.onAllNodes(SemanticsMatcher.keyIsDefined(SemanticsProperties.Heading)).fetchSemanticsNodes().isNotEmpty())
    }

    private fun textos(): String = compose.onAllNodes(SemanticsMatcher.keyIsDefined(SemanticsProperties.Text), useUnmergedTree = true)
        .fetchSemanticsNodes().flatMap { it.config.getOrNull(SemanticsProperties.Text).orEmpty() }.joinToString("\n") { it.text }

    @Test
    fun `agenda al 200 por ciento muestra la atencion y la falta de acompanante`() {
        mostrar(2f) { PantallaAgenda(dao, { null }, {}, {}, {}) }
        compose.waitUntil(5000) { compose.onAllNodesWithText("Examen de Abuela", substring = true).fetchSemanticsNodes().isNotEmpty() }
        compose.onNodeWithText("Necesita acompañante").performScrollTo().assertExists()
        compose.onNodeWithText("Preparación: ayuno desde las 22:00").assertExists()
        tamanosYEncabezado("agenda")
    }

    @Test
    fun `registrar una hora pide solo lo esencial`() {
        var guardada: String? = null
        mostrar(2f) { PantallaNuevaAtencion(listOf(IntegranteLocal(ABUELA, "Abuela Ficticia", "abuela", "gestionar")), { guardada = it.cuerpo }, {}) }
        tamanosYEncabezado("nueva atención")
        val r = armarAtencion(IntegranteLocal(ABUELA, "Abuela", "abuela", "gestionar"), Atencion.Tipo.examen, "10-3-2030", "8:30",
            "", "ayuno desde las 22:00", "", true, ZoneId.of("America/Santiago")).getOrThrow()
        val json = Json.parseToJsonElement(r.cuerpo).jsonObject
        assertEquals("\"2030-03-10T08:30-03:00\"", json["fecha"].toString())
        assertTrue(armarAtencion(null, Atencion.Tipo.control, "10-3-2030", "", "", "", "", false).isFailure)
        assertTrue(armarAtencion(IntegranteLocal(ABUELA, "A", "a", "gestionar"), Atencion.Tipo.control, "2030/03/10", "", "", "", "", false).isFailure)
        assertEquals(null, guardada)
    }

    @Test
    fun `medicamentos al 200 por ciento sin sugerir dosis y con la omision orientando a consultar`() {
        mostrar(2f) { PantallaMedicamentos(dao, ABUELA, "Abuela Ficticia", true, { _, _, _ -> }, {}, {}) }
        compose.waitUntil(5000) { compose.onAllNodesWithText("Losartán", substring = true).fetchSemanticsNodes().isNotEmpty() }
        tamanosYEncabezado("medicamentos")
        compose.onAllNodesWithText("No se tomó")[0].performScrollTo().performClick()
        compose.waitUntil(5000) { compose.onAllNodesWithText("consulta al profesional", substring = true).fetchSemanticsNodes().isNotEmpty() }
        val todo = textos().lowercase()
        assertTrue(todo.contains("químico farmacéutico"))
        assertEquals(emptyList<String>(), PROHIBIDAS.filter { it in todo })
    }

    @Test
    fun `un tratamiento se guarda solo despues de revisar el resumen`() {
        var guardado = false
        mostrar(2f) {
            PantallaNuevoTratamiento("Abuela", { Resultado.Ok("Losartán: 1 comprimido, a las 08:00, todos los días.") },
                { guardado = true; Resultado.Ok(Unit) }, {})
        }
        tamanosYEncabezado("nuevo tratamiento")
        assertEquals(0, compose.onAllNodesWithText("Confirmar y guardar").fetchSemanticsNodes().size)
        assertTrue(armarTratamiento("Losartán", "", "", "08:00", "1-3-2027", "", "", false, false, false).isFailure)
        val d = armarTratamiento("Losartán", "", "1 comprimido", "8:00, 20:00", "1-3-2027", "", "", true, false, false).getOrThrow()
        assertEquals(listOf("08:00", "20:00"), d.horario.horas)
        assertEquals("1 comprimido", d.dosis)
        assertEquals(emptyList<String>(), PROHIBIDAS.filter { it in textos().lowercase() })
        assertEquals(false, guardado)
    }
}
