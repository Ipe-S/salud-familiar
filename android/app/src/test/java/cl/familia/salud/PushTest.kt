package cl.familia.salud

import android.app.Application
import android.app.NotificationManager
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import cl.familia.salud.alarmas.DETALLE_PUSH
import cl.familia.salud.alarmas.Push
import cl.familia.salud.alarmas.TEXTO_PUSH
import cl.familia.salud.alarmas.mostrarAvisoGenerico
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.Shadows.shadowOf
import org.robolectric.annotation.Config

@RunWith(AndroidJUnit4::class)
@Config(application = Application::class)
class PushTest {
    private val app = ApplicationProvider.getApplicationContext<Application>()

    @Test
    fun `sin datos de Firebase la app no inicia push y sigue con la sincronizacion periodica`() {
        assertFalse(Push.configurado())
        assertFalse(Push.iniciar(app))
    }

    @Test
    fun `el aviso por push es generico e indica conectarse a la red privada`() {
        shadowOf(app).grantPermissions(android.Manifest.permission.POST_NOTIFICATIONS)
        mostrarAvisoGenerico(app)
        val n = shadowOf(app.getSystemService(NotificationManager::class.java)).allNotifications.single()
        assertEquals(TEXTO_PUSH, n.extras.getString("android.title"))
        assertEquals(DETALLE_PUSH, n.extras.getString("android.text"))
        assertEquals("Hay un aviso familiar", TEXTO_PUSH)
    }
}
