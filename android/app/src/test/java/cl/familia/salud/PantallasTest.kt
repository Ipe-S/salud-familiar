package cl.familia.salud

import android.app.Application
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.semantics.SemanticsActions
import androidx.compose.ui.semantics.SemanticsProperties
import androidx.compose.ui.semantics.getOrNull
import androidx.compose.ui.test.SemanticsMatcher
import androidx.compose.ui.test.assert
import androidx.compose.ui.test.assertCountEquals
import androidx.compose.ui.test.hasClickAction
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onAllNodesWithText
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollTo
import androidx.compose.ui.unit.Density
import androidx.compose.ui.unit.dp
import androidx.test.ext.junit.runners.AndroidJUnit4
import cl.familia.salud.api.models.Centro
import cl.familia.salud.api.models.CuentaFamilia
import cl.familia.salud.api.models.Dispositivo
import cl.familia.salud.api.models.Ficha
import cl.familia.salud.api.models.IntegranteBasico
import cl.familia.salud.api.models.Permiso
import cl.familia.salud.api.models.Prevision
import cl.familia.salud.datos.Resultado
import cl.familia.salud.ui.CargaViewModel
import cl.familia.salud.ui.TemaSalud
import cl.familia.salud.ui.familia.PantallaDispositivos
import cl.familia.salud.ui.familia.PantallaFamilia
import cl.familia.salud.ui.familia.PantallaIntegrante
import cl.familia.salud.ui.familia.PantallaPermisos
import cl.familia.salud.ui.familia.Permisos
import java.time.LocalDate
import java.time.OffsetDateTime
import java.util.UUID
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.annotation.Config

private val ABUELA = UUID.randomUUID()
private val integrantes = listOf(
    IntegranteBasico(ABUELA, "Abuela Ficticia", "abuela", IntegranteBasico.Acceso.gestionar, false),
    IntegranteBasico(UUID.randomUUID(), "Tío Ficticio", "tío", IntegranteBasico.Acceso.basico, false),
)

private fun ficha(acceso: Ficha.Acceso) = Ficha(
    id = ABUELA, nombre = "Abuela Ficticia", parentesco = "abuela", acceso = acceso, archivado = false,
    nacimiento = if (acceso == Ficha.Acceso.basico) null else LocalDate.of(1945, 2, 10),
    run = if (acceso == Ficha.Acceso.basico) null else "10000013-K",
    zonaHoraria = null, tieneCuenta = null,
    prevision = Prevision(Prevision.Tipo.fonasa, LocalDate.of(2020, 1, 1), UUID.randomUUID(), Prevision.Tramo.B)
        .takeIf { acceso != Ficha.Acceso.basico },
    seguros = emptyList(),
    centros = listOf(Centro("CESFAM Ficticio", Centro.Tipo.cesfam, UUID.randomUUID(), "Calle Falsa 123", "+56 2 2000 0000"))
        .takeIf { acceso != Ficha.Acceso.basico },
)

private val dispositivos = listOf(
    Dispositivo(UUID.randomUUID(), "Teléfono de Ana", OffsetDateTime.now(), OffsetDateTime.now(), true),
    Dispositivo(UUID.randomUUID(), "Teléfono antiguo", null, OffsetDateTime.now(), false),
)

private val permisos = Permisos(
    listOf(Permiso(UUID.randomUUID(), "hija.prueba", "Hija Ficticia", Permiso.Nivel.gestionar)),
    listOf(CuentaFamilia(UUID.randomUUID(), "primo.prueba", "Primo Ficticio")),
)

private fun <T> vm(datos: T) = CargaViewModel { Resultado.Ok(datos) }

@RunWith(AndroidJUnit4::class)
@Config(application = Application::class, qualifiers = "w360dp-h640dp")
class PantallasTest {
    @get:Rule
    val compose = createComposeRule()

    private fun mostrar(escala: Float = 1f, contenido: @Composable () -> Unit) = compose.setContent {
        val base = LocalDensity.current
        CompositionLocalProvider(LocalDensity provides Density(base.density, escala)) { TemaSalud(contenido) }
    }

    private val pantallas: Map<String, @Composable () -> Unit> = mapOf(
        "familia" to { PantallaFamilia(vm(integrantes), {}, {}, {}) },
        "integrante" to { PantallaIntegrante(vm(ficha(Ficha.Acceso.gestionar)), {}, {}) },
        "permisos" to { PantallaPermisos(vm(permisos), { _, _ -> Resultado.Ok(Unit) }, { Resultado.Ok(Unit) }, {}) },
        "dispositivos" to { PantallaDispositivos(vm(dispositivos), { Resultado.Ok(Unit) }, {}, {}) },
    )

    private val esperado = mapOf(
        "familia" to listOf("Abuela Ficticia", "Mis dispositivos", "Cerrar sesión"),
        "integrante" to listOf("10000013-K", "Fonasa tramo B, desde el 01-01-2020", "CESFAM Ficticio", "Quién puede ver esta información"),
        "permisos" to listOf("Hija Ficticia", "Quitar acceso", "Primo Ficticio", "Dar acceso"),
        "dispositivos" to listOf("Este teléfono", "Teléfono antiguo"),
    )

    private fun revisarAccesibilidad(nombre: String, escala: Float) {
        mostrar(escala, pantallas.getValue(nombre))
        esperado.getValue(nombre).forEach { compose.onAllNodesWithText(it, substring = true)[0].performScrollTo().assertExists() }
        val tocables = compose.onAllNodes(hasClickAction()).fetchSemanticsNodes()
        assertTrue("$nombre sin elementos tocables", tocables.isNotEmpty())
        tocables.forEach { nodo ->
            val alto = with(compose.density) { nodo.size.height.toDp() }
            assertTrue("$nombre al ${(escala * 100).toInt()} %: elemento tocable de $alto de alto", alto >= 48.dp)
        }
        assertTrue("$nombre sin encabezado", compose.onAllNodes(SemanticsMatcher.keyIsDefined(SemanticsProperties.Heading)).fetchSemanticsNodes().isNotEmpty())
    }

    @Test fun `familia al 100 por ciento`() { revisarAccesibilidad("familia", 1f) }
    @Test fun `familia al 200 por ciento`() { revisarAccesibilidad("familia", 2f) }
    @Test fun `integrante al 200 por ciento`() { revisarAccesibilidad("integrante", 2f) }
    @Test fun `permisos al 200 por ciento`() { revisarAccesibilidad("permisos", 2f) }
    @Test fun `dispositivos al 200 por ciento`() { revisarAccesibilidad("dispositivos", 2f) }

    @Test
    fun `la tarjeta de un integrante anuncia su accion y abre la ficha`() {
        var abierto: UUID? = null
        mostrar { PantallaFamilia(vm(integrantes), { abierto = it }, {}, {}) }
        compose.onNodeWithText("Abuela Ficticia", substring = true)
            .assert(SemanticsMatcher("anuncia Ver ficha") { it.config.getOrNull(SemanticsActions.OnClick)?.label == "Ver ficha" })
            .performClick()
        assertEquals(ABUELA, abierto)
    }

    @Test
    fun `sin acceso clinico no muestra datos de salud`() {
        mostrar { PantallaIntegrante(vm(ficha(Ficha.Acceso.basico)), {}, {}) }
        compose.onNodeWithText("No tienes acceso a la información de salud", substring = true).assertExists()
        compose.onAllNodesWithText("Fonasa", substring = true).assertCountEquals(0)
    }

    @Test
    fun `cerrar sesion en otro dispositivo pide confirmacion`() {
        val revocados = mutableListOf<UUID>()
        mostrar { PantallaDispositivos(vm(dispositivos), { revocados += it; Resultado.Ok(Unit) }, {}, {}) }
        compose.onAllNodesWithText("Cerrar sesión en este dispositivo")[1].performScrollTo().performClick()
        compose.onNodeWithText("¿Cerrar la sesión en Teléfono antiguo?").assertExists()
        compose.onNodeWithText("Cerrar sesión").performClick()
        compose.waitForIdle()
        assertEquals(listOf(dispositivos[1].id), revocados)
    }
}
