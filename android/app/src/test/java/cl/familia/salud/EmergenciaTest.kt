package cl.familia.salud

import android.app.Application
import android.content.Intent
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onAllNodesWithText
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollTo
import androidx.room.Room
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import cl.familia.salud.datos.local.BaseLocal
import cl.familia.salud.datos.local.FichaLocal
import cl.familia.salud.ui.TemaSalud
import cl.familia.salud.ui.emergencia.PantallaEmergenciaBloqueada
import cl.familia.salud.ui.emergencia.PantallaFichaEmergencia
import kotlinx.coroutines.runBlocking
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Before
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.Shadows.shadowOf
import org.robolectric.annotation.Config

private const val ABUELA = "11111111-1111-4111-8111-111111111111"
private const val CAMPOS = """[{"clave":"edad","etiqueta":"Edad","valor":"80 años"},
 {"clave":"alergias","etiqueta":"Alergias","valor":"Sin información"},
 {"clave":"condiciones","etiqueta":"Condiciones relevantes","valor":"Diabetes"}]"""
private const val CONTACTOS = """[{"nombre":"Hija Ficticia","telefono":"+56 9 1234 5678","relacion":"hija"}]"""
private const val FICHA = """{"integrante_id":"$ABUELA","nombre":"Abuela Ficticia","campos":$CAMPOS,"contactos":$CONTACTOS,
 "revisada":null,"sin_revisar":true,"pantalla_bloqueada":true,"campos_pantalla_bloqueada":["alergias"],
 "puede_cambiar_pantalla_bloqueada":true,"version":1,"actualizada":"2026-03-01T12:00:00Z"}"""
private const val REDUCIDA = """{"integrante_id":"$ABUELA","nombre":"Abuela Ficticia",
 "campos":[{"clave":"alergias","etiqueta":"Alergias","valor":"Sin información"}],"contactos":$CONTACTOS,
 "actualizada":"2026-03-01T12:00:00Z"}"""

@RunWith(AndroidJUnit4::class)
@Config(application = Application::class, qualifiers = "w360dp-h640dp")
class EmergenciaTest {
    @get:Rule val compose = createComposeRule()
    private val app = ApplicationProvider.getApplicationContext<Application>()
    private lateinit var base: BaseLocal

    @Before
    fun preparar() = runBlocking {
        base = Room.inMemoryDatabaseBuilder(app, BaseLocal::class.java).allowMainThreadQueries().build()
        base.dao().guardarFichas(listOf(FichaLocal(ABUELA, FICHA, REDUCIDA)))
    }

    @After fun cerrar() = base.close()

    private fun siguienteMarcado(): Intent = shadowOf(app).nextStartedActivity

    @Test
    fun `la ficha sin conexion muestra sin informacion y llama al 131 abriendo el marcador`() {
        compose.setContent { TemaSalud { PantallaFichaEmergencia(base.dao(), ABUELA, {}) } }
        compose.waitUntil(5000) { compose.onAllNodesWithText("Ficha de emergencia de Abuela Ficticia").fetchSemanticsNodes().isNotEmpty() }
        compose.onNodeWithText("Sin información").assertExists()
        compose.onNodeWithText("Actualizada el", substring = true).assertExists()
        compose.onNodeWithText("sin revisar", substring = true).assertExists()
        compose.onNodeWithText("no reemplaza a los servicios de urgencia", substring = true).performScrollTo().assertExists()

        compose.onNodeWithText("Llamar al 131 (SAMU)").performScrollTo().performClick()
        siguienteMarcado().let { assertEquals(Intent.ACTION_DIAL, it.action); assertEquals("tel:131", it.dataString) }
        compose.onNodeWithText("Llamar al 133 (Carabineros)").performScrollTo().performClick()
        assertEquals("tel:133", siguienteMarcado().dataString)
        compose.onNodeWithText("Llamar a Hija Ficticia (hija)").performScrollTo().performClick()
        assertEquals("tel:%2B56912345678", siguienteMarcado().dataString)
    }

    @Test
    fun `sin desbloquear solo se ven los campos autorizados`() {
        compose.setContent { TemaSalud { PantallaEmergenciaBloqueada(base.dao()) {} } }
        compose.waitUntil(5000) { compose.onAllNodesWithText("Abuela Ficticia").fetchSemanticsNodes().isNotEmpty() }
        compose.onNodeWithText("Alergias").assertExists()
        assertEquals(0, compose.onAllNodesWithText("Diabetes").fetchSemanticsNodes().size)
        assertEquals(0, compose.onAllNodesWithText("80 años").fetchSemanticsNodes().size)
        compose.onNodeWithText("Llamar al 132 (Bomberos)").performScrollTo().performClick()
        assertEquals("tel:132", siguienteMarcado().dataString)
    }
}

class ArmarFichaTest {
    @org.junit.Test
    fun `lo vacio queda vacio para que la ficha diga sin informacion`() {
        val d = cl.familia.salud.ui.emergencia.armarFicha(3, null, " ", "Diabetes", "",
            listOf(Triple("Hija", "+56 9 1234 5678", "hija"), Triple("", "", ""))).getOrThrow()
        org.junit.Assert.assertEquals(listOf(null, null, "Diabetes", null), listOf(d.grupoSanguineo, d.alergias, d.condiciones, d.dispositivos))
        org.junit.Assert.assertEquals(1, d.contactos!!.size)
        org.junit.Assert.assertTrue(cl.familia.salud.ui.emergencia.armarFicha(3, "O+", "", "", "", listOf(Triple("Hija", "llamar", ""))).isFailure)
    }
}
