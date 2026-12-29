package cl.familia.salud

import android.app.Application
import android.app.NotificationManager
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import cl.familia.salud.alarmas.CANAL_TOMAS
import cl.familia.salud.alarmas.Notificador
import cl.familia.salud.alarmas.TEXTO_PUSH
import cl.familia.salud.alarmas.crearCanales
import cl.familia.salud.api.models.Aviso
import java.time.OffsetDateTime
import java.util.UUID
import org.junit.Assert.assertEquals
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.Shadows.shadowOf
import org.robolectric.annotation.Config

@RunWith(AndroidJUnit4::class)
@Config(application = Application::class)
class NotificadorTest {
    private val app = ApplicationProvider.getApplicationContext<Application>()

    private fun aviso(mensaje: String, critico: Boolean) =
        Aviso(UUID.randomUUID(), "x", null, mensaje, false, OffsetDateTime.now(), critico)

    @Test
    fun `cada aviso nuevo se notifica una vez y con texto generico en la pantalla bloqueada`() {
        shadowOf(app).grantPermissions(android.Manifest.permission.POST_NOTIFICATIONS)
        crearCanales(app)
        val critico = aviso("Abuela Ficticia: la toma de Insulina de las 08:00 está sin confirmación.", true)
        val comun = aviso("Se acerca la fecha del próximo control.", false)
        Notificador.mostrar(app, listOf(critico, comun))
        Notificador.mostrar(app, listOf(critico, comun))
        val enviadas = shadowOf(app.getSystemService(NotificationManager::class.java)).allNotifications
        assertEquals(2, enviadas.size)
        enviadas.forEach { assertEquals(TEXTO_PUSH, it.publicVersion.extras.getString("android.title")) }
        assertEquals(CANAL_TOMAS, enviadas.first { it.extras.getString("android.text")!!.contains("Insulina") }.channelId)
    }
}
