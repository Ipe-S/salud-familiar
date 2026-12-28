package cl.familia.salud

import android.app.Application
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.test.ext.junit.runners.AndroidJUnit4
import cl.familia.salud.bloqueo.Disponibilidad
import cl.familia.salud.bloqueo.PantallaBloqueo
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.annotation.Config

@RunWith(AndroidJUnit4::class)
@Config(application = Application::class)
class PantallaBloqueoTest {
    @get:Rule
    val compose = createComposeRule()

    @Test
    fun `con bloqueo de pantalla pide desbloquear al mostrarse`() {
        var pedidos = 0
        compose.setContent { PantallaBloqueo(Disponibilidad.DISPONIBLE, { pedidos++ }, {}) }
        compose.onNodeWithText("Desbloquear").assertIsDisplayed().performClick()
        assertEquals(2, pedidos)
    }

    @Test
    fun `sin bloqueo de pantalla explica como configurarlo`() {
        var ajustes = 0
        compose.setContent { PantallaBloqueo(Disponibilidad.SIN_BLOQUEO_DE_PANTALLA, {}, { ajustes++ }) }
        compose.onNodeWithText("Abrir ajustes de seguridad").assertIsDisplayed().performClick()
        assertEquals(1, ajustes)
    }
}
