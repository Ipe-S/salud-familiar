package cl.familia.salud.alarmas

import android.content.Context
import androidx.work.Constraints
import androidx.work.CoroutineWorker
import androidx.work.ExistingPeriodicWorkPolicy
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.OutOfQuotaPolicy
import androidx.work.ForegroundInfo
import androidx.work.PeriodicWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.WorkerParameters
import cl.familia.salud.contenedor
import cl.familia.salud.datos.local.ResultadoSincronizacion
import java.util.concurrent.TimeUnit

/**
 * Sincronización de respaldo cada 15 minutos (design D1): funciona aunque FCM no llegue o el teléfono
 * no tenga servicios de Google. Después de sincronizar reprograma las alarmas.
 */
class TrabajoSincronizacion(contexto: Context, parametros: WorkerParameters) : CoroutineWorker(contexto, parametros) {
    /** Antes de Android 12, un trabajo urgente necesita una notificación mientras corre. */
    override suspend fun getForegroundInfo(): ForegroundInfo {
        crearCanalSilencio(applicationContext)
        return ForegroundInfo(7_000_002, androidx.core.app.NotificationCompat.Builder(applicationContext, CANAL_TOMAS_SILENCIO)
            .setSmallIcon(cl.familia.salud.R.drawable.ic_aviso).setContentTitle("Actualizando Salud Familiar").build())
    }

    override suspend fun doWork(): Result {
        val c = applicationContext.contenedor
        if (!c.gestor.activa.value) return Result.success()
        val r = try {
            c.sincronizar()
        } catch (e: Exception) {
            Diagnostico.anotar(applicationContext, "falló: ${e.javaClass.simpleName}")
            return Result.retry()
        }
        Diagnostico.anotar(applicationContext, when (r) {
            is ResultadoSincronizacion.Lista -> "correcta"
            ResultadoSincronizacion.SinConexion -> "sin conexión con el servidor"
            ResultadoSincronizacion.SesionCerrada -> "sesión cerrada"
        })
        return if (r == ResultadoSincronizacion.SinConexion) Result.retry() else Result.success()
    }

    companion object {
        private const val PERIODICA = "sincronizacion"
        private const val INMEDIATA = "sincronizacion_inmediata"
        private val conRed = Constraints.Builder().setRequiredNetworkType(NetworkType.CONNECTED).build()

        fun programar(contexto: Context) {
            WorkManager.getInstance(contexto).enqueueUniquePeriodicWork(PERIODICA, ExistingPeriodicWorkPolicy.KEEP,
                PeriodicWorkRequestBuilder<TrabajoSincronizacion>(15, TimeUnit.MINUTES).setConstraints(conRed).build())
        }

        /** Desde el despertador: corre aunque el teléfono esté en reposo, dentro de la cuota del sistema. */
        fun urgente(contexto: Context) {
            WorkManager.getInstance(contexto).enqueueUniqueWork(INMEDIATA, ExistingWorkPolicy.REPLACE,
                OneTimeWorkRequestBuilder<TrabajoSincronizacion>().setConstraints(conRed)
                    .setExpedited(OutOfQuotaPolicy.RUN_AS_NON_EXPEDITED_WORK_REQUEST).build())
        }

        fun ahora(contexto: Context) {
            WorkManager.getInstance(contexto).enqueueUniqueWork(INMEDIATA, ExistingWorkPolicy.REPLACE,
                OneTimeWorkRequestBuilder<TrabajoSincronizacion>().setConstraints(conRed).build())
        }

        fun cancelar(contexto: Context) = WorkManager.getInstance(contexto).cancelAllWork()
    }
}
