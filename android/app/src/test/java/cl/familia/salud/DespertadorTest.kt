package cl.familia.salud

import android.app.AlarmManager
import android.content.Intent
import androidx.room.Room
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.work.WorkManager
import androidx.work.testing.WorkManagerTestInitHelper
import cl.familia.salud.alarmas.Despertador
import cl.familia.salud.alarmas.ReceptorDespertador
import cl.familia.salud.datos.local.BaseLocal
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.Shadows.shadowOf
import org.robolectric.annotation.Config

@RunWith(AndroidJUnit4::class)
@Config(application = SaludApp::class)
class DespertadorTest {
    private val app = ApplicationProvider.getApplicationContext<SaludApp>()
    private val alarmas = shadowOf(app.getSystemService(AlarmManager::class.java))

    private fun preparar(sesion: Boolean) {
        WorkManagerTestInitHelper.initializeTestWorkManager(app)
        val base = Room.inMemoryDatabaseBuilder(app, BaseLocal::class.java).allowMainThreadQueries().build()
        app.reemplazarContenedor(Contenedor(app, "http://127.0.0.1:9/", almacen = cl.familia.salud.sesion.AlmacenEnMemoria(), abrirBase = { base }))
        if (sesion) app.contenedor.gestor.iniciar(cl.familia.salud.sesion.Tokens("a", "r", "d"))
    }

    @Test
    fun `programa una alarma que despierta al telefono en 15 minutos`() {
        preparar(true)
        Despertador.programar(app, ahora = 1_000_000L)
        val alarma = alarmas.scheduledAlarms.single()
        assertEquals(1_000_000L + Despertador.INTERVALO_MS, alarma.triggerAtTime)
        assertTrue(alarma.allowWhileIdle)
        Despertador.cancelar(app)
        assertTrue(alarmas.scheduledAlarms.isEmpty())
    }

    @Test
    fun `al sonar lanza una sincronizacion urgente y se vuelve a programar`() {
        preparar(true)
        ReceptorDespertador().onReceive(app, Intent())
        val trabajos = WorkManager.getInstance(app).getWorkInfosForUniqueWork("sincronizacion_inmediata").get()
        assertEquals(1, trabajos.size)
        assertEquals(1, alarmas.scheduledAlarms.size)
    }

    @Test
    fun `sin sesion no sincroniza ni se reprograma`() {
        preparar(false)
        ReceptorDespertador().onReceive(app, Intent())
        assertTrue(WorkManager.getInstance(app).getWorkInfosForUniqueWork("sincronizacion_inmediata").get().isEmpty())
        assertNull(alarmas.nextScheduledAlarm)
    }
}
