package cl.familia.salud.alarmas

import android.app.AlarmManager
import android.app.PendingIntent
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.os.Build
import cl.familia.salud.contenedor

/**
 * Sin push, WorkManager se posterga mientras el teléfono está en reposo (Doze), aunque la app no tenga
 * restricciones de batería. Una alarma "aun en reposo" cada 15 minutos lanza una sincronización urgente
 * para que los avisos entre familiares no se atrasen horas.
 */
object Despertador {
    const val INTERVALO_MS = 15 * 60 * 1000L
    private const val CODIGO = 7_000_001

    private fun intento(contexto: Context, crear: Boolean): PendingIntent? = PendingIntent.getBroadcast(
        contexto, CODIGO, Intent(contexto, ReceptorDespertador::class.java),
        PendingIntent.FLAG_IMMUTABLE or if (crear) PendingIntent.FLAG_UPDATE_CURRENT else PendingIntent.FLAG_NO_CREATE)

    fun programar(contexto: Context, ahora: Long = System.currentTimeMillis()) {
        val alarmas = contexto.getSystemService(AlarmManager::class.java)
        val cuando = ahora + INTERVALO_MS
        val pi = intento(contexto, true)!!
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.S || alarmas.canScheduleExactAlarms()) {
            alarmas.setExactAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, cuando, pi)
        } else {
            alarmas.setAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, cuando, pi)
        }
    }

    fun cancelar(contexto: Context) {
        intento(contexto, false)?.let { contexto.getSystemService(AlarmManager::class.java).cancel(it); it.cancel() }
    }
}

class ReceptorDespertador : BroadcastReceiver() {
    override fun onReceive(contexto: Context, intent: Intent) {
        if (!contexto.contenedor.gestor.activa.value) return
        TrabajoSincronizacion.urgente(contexto)
        Despertador.programar(contexto)
    }
}
