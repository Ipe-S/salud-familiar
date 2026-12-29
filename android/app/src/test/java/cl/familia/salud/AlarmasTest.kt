package cl.familia.salud

import android.app.AlarmManager
import android.app.Application
import android.app.NotificationManager
import android.content.Intent
import androidx.room.Room
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import cl.familia.salud.alarmas.ACCION_TOMADA
import cl.familia.salud.alarmas.Alarma
import cl.familia.salud.alarmas.ProgramadorAlarmas
import cl.familia.salud.alarmas.procesarAccion
import cl.familia.salud.alarmas.ReceptorAlarma
import cl.familia.salud.alarmas.TEXTO_GENERICO
import cl.familia.salud.alarmas.intentAlarma
import cl.familia.salud.alarmas.planificar
import cl.familia.salud.api.infrastructure.Serializer
import cl.familia.salud.api.models.Tratamiento
import cl.familia.salud.datos.local.BaseLocal
import cl.familia.salud.datos.local.TomaLocal
import java.time.Instant
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.Shadows.shadowOf
import org.robolectric.annotation.Config
import org.robolectric.shadows.ShadowLooper

private const val MED = "00000000-0000-4000-8000-000000000001"
private const val ABUELA = "11111111-1111-4111-8111-111111111111"

fun tratamiento(horas: String = "\"08:00\",\"20:00\"", estado: String = "activo") = Serializer.kotlinxSerializationJson
    .decodeFromString<Tratamiento>("""{"id":"$MED","integrante_id":"$ABUELA","nombre":"Losartán","principio_activo":null,
 "presentacion":null,"dosis":"1 comprimido","unidades_por_toma":"1","via":null,"critico":true,"indicaciones":"con agua",
 "horario":{"tipo":"horas","horas":[$horas]},"zona_horaria":"America/Santiago","inicio":"2026-03-01","termino":null,
 "permanente":true,"aviso_stock_dias":7,"escalar_minutos":30,"escalar_siguiente_minutos":60,"estado":"$estado",
 "motivo_estado":null,"resumen":"","stock":"0","dias_restantes":null,"version":1,"actualizado":"2026-03-01T12:00:00Z"}""")

@RunWith(AndroidJUnit4::class)
@Config(sdk = [34])
class AlarmasTest {
    private val app = ApplicationProvider.getApplicationContext<Application>()
    private val ahora = Instant.parse("2026-03-01T12:00:00Z") // 09:00 en Santiago

    @Test
    fun `planifica 14 dias sin las tomas registradas y con las pospuestas`() {
        val registradas = mapOf("$MED:2026-03-01T20:00" to TomaLocal("$MED:2026-03-01T20:00", MED, "tomada", null, 0, false))
        val pospuesta = Instant.parse("2026-03-02T11:30:00Z")
        val plan = planificar(listOf(tratamiento()), registradas, mapOf("$MED:2026-03-02T08:00" to pospuesta), ahora,
            mapOf(ABUELA to "Abuela Ficticia"))
        assertEquals("$MED:2026-03-02T08:00", plan.first().tomaId)
        assertEquals(pospuesta, plan.first().cuando)
        assertEquals(27, plan.size) // 28 tomas en 14 días, menos la registrada; la de las 08:00 de hoy ya pasó
        assertEquals("Abuela Ficticia: toma de Losartán", plan.first().titulo)
        assertTrue(planificar(listOf(tratamiento(estado = "suspendido")), emptyMap(), emptyMap(), ahora, emptyMap()).isEmpty())
    }

    @Test
    fun `programa alarmas exactas y cancela las que sobran`() {
        val programador = ProgramadorAlarmas(app)
        val plan = planificar(listOf(tratamiento()), emptyMap(), emptyMap(), ahora, emptyMap())
        programador.programar(plan)
        val shadow = shadowOf(app.getSystemService(AlarmManager::class.java))
        assertEquals(plan.size, shadow.scheduledAlarms.size)
        assertEquals(plan.first().cuando.toEpochMilli(), shadow.scheduledAlarms.minOf { it.triggerAtTime })
        programador.programar(plan.take(3))
        assertEquals(3, shadow.scheduledAlarms.size)
    }

    @Test
    fun `la alarma suena sin red y en pantalla bloqueada muestra un texto generico`() {
        shadowOf(app).grantPermissions(android.Manifest.permission.POST_NOTIFICATIONS)
        val alarma = Alarma("$MED:2026-03-01T20:00", MED, ABUELA, ahora, "Abuela Ficticia: toma de Losartán", "1 comprimido", true)
        ReceptorAlarma().onReceive(app, intentAlarma(app, alarma))
        val n = shadowOf(app.getSystemService(NotificationManager::class.java)).allNotifications.single()
        assertEquals("Abuela Ficticia: toma de Losartán", n.extras.getString("android.title"))
        assertEquals(TEXTO_GENERICO, n.publicVersion.extras.getString("android.title"))
        assertEquals(2, n.actions.size)
    }

    @Test
    fun `tomada desde la notificacion queda en la cola local`() = runTest {
        val base = Room.inMemoryDatabaseBuilder(app, BaseLocal::class.java).allowMainThreadQueries().build()
        androidx.work.testing.WorkManagerTestInitHelper.initializeTestWorkManager(app)
        (app as SaludApp).reemplazarContenedor(Contenedor(app, "http://127.0.0.1:9/",
            almacen = cl.familia.salud.sesion.AlmacenEnMemoria(), abrirBase = { base }))
        app.contenedor.gestor.iniciar(cl.familia.salud.sesion.Tokens("a", "r", "d"))
        val alarma = Alarma("$MED:2026-03-01T20:00", MED, ABUELA, ahora, "t", "d", true)
        procesarAccion(app, ACCION_TOMADA, alarma)
        val envio = base.dao().pendientes().single()
        assertEquals("/integrantes/$ABUELA/medicamentos/$MED/tomas/$MED:2026-03-01T20:00", envio.ruta)
        assertEquals("""{"estado":"tomada"}""", envio.cuerpo)
        assertEquals("tomada", base.dao().toma("$MED:2026-03-01T20:00")!!.estado)
    }
}

@org.junit.runner.RunWith(androidx.test.ext.junit.runners.AndroidJUnit4::class)
@org.robolectric.annotation.Config(application = SaludApp::class)
class CierreSesionTest {
    @org.junit.Test
    fun `cerrar sesion borra el resumen compartido y las preferencias locales`() = kotlinx.coroutines.test.runTest {
        val app = androidx.test.core.app.ApplicationProvider.getApplicationContext<android.app.Application>()
        val base = androidx.room.Room.inMemoryDatabaseBuilder(app, cl.familia.salud.datos.local.BaseLocal::class.java).allowMainThreadQueries().build()
        androidx.work.testing.WorkManagerTestInitHelper.initializeTestWorkManager(app)
        (app as SaludApp).reemplazarContenedor(Contenedor(app, "http://127.0.0.1:9/",
            almacen = cl.familia.salud.sesion.AlmacenEnMemoria(), abrirBase = { base }))
        app.contenedor.gestor.iniciar(cl.familia.salud.sesion.Tokens("a", "r", "d"))
        app.contenedor.base
        val resumen = java.io.File(app.cacheDir, "compartidos").apply { mkdirs() }.resolve("resumen.pdf").apply { writeText("pdf") }
        app.getSharedPreferences("avisos_vistos", android.content.Context.MODE_PRIVATE).edit().putStringSet("ids", setOf("x")).commit()
        app.contenedor.gestor.cerrar()
        org.junit.Assert.assertFalse(resumen.exists())
        org.junit.Assert.assertTrue(app.getSharedPreferences("avisos_vistos", android.content.Context.MODE_PRIVATE).all.isEmpty())
    }
}
