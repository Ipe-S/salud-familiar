package cl.familia.salud

import android.app.Application
import androidx.compose.material3.ColorScheme
import androidx.compose.material3.Text
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.luminance
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithText
import androidx.navigation.NavDestination.Companion.hasRoute
import androidx.navigation.compose.ComposeNavigator
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.testing.TestNavHostController
import androidx.navigation.toRoute
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import cl.familia.salud.ui.ColoresClaros
import cl.familia.salud.ui.ColoresOscuros
import cl.familia.salud.ui.Ruta
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.annotation.Config

class ContrasteTest {
    private fun contraste(a: Color, b: Color): Double {
        val (claro, oscuro) = listOf(a.luminance(), b.luminance()).sortedDescending()
        return (claro + 0.05) / (oscuro + 0.05)
    }

    private fun revisar(nombre: String, c: ColorScheme) = listOf(
        "texto" to (c.onSurface to c.surface), "texto secundario" to (c.onSurfaceVariant to c.surface),
        "texto en tarjeta" to (c.onSurfaceVariant to c.surfaceContainerLow), "botón" to (c.onPrimary to c.primary),
        "botón tonal" to (c.onSecondaryContainer to c.secondaryContainer), "aviso" to (c.error to c.surface),
        "aviso en tarjeta" to (c.error to c.surfaceContainerLow),
    ).forEach { (que, par) ->
        val r = contraste(par.first, par.second)
        assertTrue("$nombre, $que: contraste $r", r >= 4.5)
    }

    @Test fun `contraste suficiente en el tema claro`() = revisar("claro", ColoresClaros)
    @Test fun `contraste suficiente en el tema oscuro`() = revisar("oscuro", ColoresOscuros)
}

@RunWith(AndroidJUnit4::class)
@Config(application = Application::class)
class RutasConTiposTest {
    @get:Rule val compose = createComposeRule()

    @Test
    fun `cada destino recibe su argumento con tipo`() {
        val nav = TestNavHostController(ApplicationProvider.getApplicationContext())
        compose.setContent {
            nav.navigatorProvider.addNavigator(ComposeNavigator())
            NavHost(nav, startDestination = Ruta.Agenda) {
                composable<Ruta.Agenda> { Text("agenda") }
                composable<Ruta.Medicamentos> { e -> Text("medicamentos de ${e.toRoute<Ruta.Medicamentos>().id}") }
            }
        }
        compose.runOnUiThread { nav.navigate(Ruta.Medicamentos("abuela-1")) }
        compose.onNodeWithText("medicamentos de abuela-1").assertExists()
        assertTrue(nav.currentDestination!!.hasRoute(Ruta.Medicamentos::class))
        compose.runOnUiThread { nav.popBackStack() }
        assertEquals(true, nav.currentDestination?.hasRoute(Ruta.Agenda::class))
    }
}
