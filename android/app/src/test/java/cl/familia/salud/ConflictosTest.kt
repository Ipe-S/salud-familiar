package cl.familia.salud

import android.app.Application
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onAllNodesWithText
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performScrollTo
import androidx.room.Room
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import cl.familia.salud.datos.local.BaseLocal
import cl.familia.salud.datos.local.EnvioPendiente
import cl.familia.salud.ui.TemaSalud
import cl.familia.salud.ui.pendientes.PantallaPendientes
import cl.familia.salud.ui.pendientes.conservarMio
import cl.familia.salud.ui.pendientes.diferencias
import kotlinx.coroutines.runBlocking
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.jsonObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.annotation.Config

@RunWith(AndroidJUnit4::class)
@Config(application = Application::class, qualifiers = "w360dp-h640dp")
class ConflictosTest {
    @get:Rule val compose = createComposeRule()

    @Test
    fun `un conflicto muestra ambas versiones y conservar el mio usa la version guardada`() = runBlocking {
        val actual = """{"fecha":"2030-03-10T11:30:00Z","version":3,"actualizada":"2030-03-01T12:00:00Z"}"""
        val envio = EnvioPendiente(id = 1, clave = "k", metodo = "PATCH", ruta = "/x",
            cuerpo = """{"fecha":"2030-03-17T10:00:00-03:00","version":2}""", descripcion = "Cambio de hora del examen",
            creado = 0, estado = EnvioPendiente.CONFLICTO, respuesta = """{"detail":"x","actual":$actual}""")
        val (lista, guardado) = diferencias(envio)
        assertEquals("Fecha y hora", lista.single().campo)
        assertTrue(lista.single().mio != lista.single().guardado)
        assertEquals("3", Json.parseToJsonElement(conservarMio(envio, guardado!!)).jsonObject["version"].toString())

        val base = Room.inMemoryDatabaseBuilder(ApplicationProvider.getApplicationContext(), BaseLocal::class.java)
            .allowMainThreadQueries().build()
        base.dao().encolar(envio)
        compose.setContent { TemaSalud { PantallaPendientes(base.dao(), { _, _ -> }, {}, {}) } }
        compose.waitUntil(5000) { compose.onAllNodesWithText("Conservar mi cambio").fetchSemanticsNodes().isNotEmpty() }
        compose.onNodeWithText("Fecha y hora: tu cambio").performScrollTo().assertExists()
        compose.onNodeWithText("Fecha y hora: ya guardado").performScrollTo().assertExists()
        compose.onNodeWithText("Conservar lo ya guardado").performScrollTo().assertExists()
        base.close()
    }
}
