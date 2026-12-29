package cl.familia.salud

import android.app.Application
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.semantics.SemanticsProperties
import androidx.compose.ui.test.SemanticsMatcher
import androidx.compose.ui.test.hasClickAction
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onAllNodesWithText
import androidx.compose.ui.unit.Density
import androidx.compose.ui.unit.dp
import androidx.test.ext.junit.runners.AndroidJUnit4
import cl.familia.salud.api.infrastructure.Serializer
import cl.familia.salud.api.models.CasoGes
import cl.familia.salud.api.models.FichaEmergencia
import cl.familia.salud.api.models.PreferenciasAvisos
import cl.familia.salud.api.models.Serie
import cl.familia.salud.datos.Resultado
import cl.familia.salud.ui.TemaSalud
import cl.familia.salud.ui.agenda.PantallaSeries
import cl.familia.salud.ui.avisos.SeccionPreferencias
import cl.familia.salud.ui.emergencia.PantallaEditarFicha
import cl.familia.salud.ui.ges.PantallaCasosGes
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.annotation.Config

private const val ABUELA = "11111111-1111-4111-8111-111111111111"
private val FICHA = """{"integrante_id":"$ABUELA","nombre":"Abuela Ficticia","campos":[{"clave":"alergias","etiqueta":"Alergias","valor":"Sin información"}],
 "contactos":[],"revisada":null,"sin_revisar":true,"pantalla_bloqueada":false,"campos_pantalla_bloqueada":[],
 "puede_cambiar_pantalla_bloqueada":true,"version":1,"actualizada":"2030-03-01T12:00:00Z"}"""
private val CASO = """{"id":"aaaaaaaa-0000-4000-8000-000000000001","integrante_id":"$ABUELA",
 "problema":{"numero":7,"nombre":"Diabetes mellitus tipo 2","enlace":"https://auge.minsal.cl/problemasdesalud/lep/7"},
 "version_catalogo":"2025-12","notificado":null,"aseguradora":"Fonasa","prestador":null,"inicio":null,"sin_constancia":true,
 "advertencia":"Información orientativa.","estado":"activo","notas":null,
 "etapas":[{"id":"bbbbbbbb-0000-4000-8000-000000000001","tipo":"tratamiento","descripcion":null,"fecha_limite":"2030-04-01",
 "origen_fecha":"constancia GES","cumplida":null}],"actualizado":"2030-03-01T12:00:00Z"}"""
private val SERIE = """{"id":"cccccccc-0000-4000-8000-000000000001","tipo":"kinesiologia","sesiones":10,"realizadas":4,"pendientes":6,"notas":null}"""

@RunWith(AndroidJUnit4::class)
@Config(application = Application::class, qualifiers = "w360dp-h640dp")
class PantallasNuevasTest {
    @get:Rule val compose = createComposeRule()
    private val json = Serializer.kotlinxSerializationJson

    private fun alDoble(nombre: String, esperar: String, contenido: @Composable () -> Unit) {
        compose.setContent {
            CompositionLocalProvider(LocalDensity provides Density(LocalDensity.current.density, 2f)) { TemaSalud(contenido) }
        }
        compose.waitUntil(5000) { compose.onAllNodesWithText(esperar, substring = true).fetchSemanticsNodes().isNotEmpty() }
        val tocables = compose.onAllNodes(hasClickAction()).fetchSemanticsNodes()
        assertTrue("$nombre sin elementos tocables", tocables.isNotEmpty())
        tocables.forEach { n ->
            val alto = with(compose.density) { n.size.height.toDp() }
            assertTrue("$nombre: elemento de $alto", alto >= 48.dp)
        }
        assertTrue("$nombre sin encabezado",
            compose.onAllNodes(SemanticsMatcher.keyIsDefined(SemanticsProperties.Heading)).fetchSemanticsNodes().isNotEmpty())
    }

    @Test
    fun `editar ficha de emergencia al 200 por ciento`() = alDoble("ficha", "Grupo sanguíneo") {
        PantallaEditarFicha({ Resultado.Ok(json.decodeFromString<FichaEmergencia>(FICHA)) }, { Resultado.Ok(Unit) },
            { Resultado.Ok(Unit) }, { Resultado.Ok(Unit) }) {}
    }

    @Test
    fun `casos GES al 200 por ciento`() = alDoble("ges", "Diabetes mellitus tipo 2") {
        PantallaCasosGes({ Resultado.Ok(listOf(json.decodeFromString<CasoGes>(CASO))) }, "Abuela", true, {},
            { _, _ -> Resultado.Ok(Unit) }, { _, _ -> Resultado.Ok(Unit) }) {}
    }

    @Test
    fun `series de terapia al 200 por ciento`() = alDoble("series", "4 de 10 sesiones") {
        PantallaSeries("Abuela", true, { Resultado.Ok(listOf(json.decodeFromString<Serie>(SERIE))) }, { Resultado.Ok(Unit) }) {}
    }

    @Test
    fun `preferencias de aviso al 200 por ciento`() = alDoble("preferencias", "Horario de silencio") {
        cl.familia.salud.ui.Pantalla {
            cl.familia.salud.ui.Titulo("Avisos")
            SeccionPreferencias({ Resultado.Ok(PreferenciasAvisos("22:00:00", "07:00:00")) }, { Resultado.Ok(Unit) })
        }
    }
}
