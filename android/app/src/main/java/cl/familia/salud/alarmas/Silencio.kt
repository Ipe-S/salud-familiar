package cl.familia.salud.alarmas

import android.app.NotificationChannel
import android.app.NotificationManager
import android.content.Context
import cl.familia.salud.api.models.PreferenciasAvisos
import java.time.Instant
import java.time.LocalTime
import java.time.ZoneId

const val CANAL_TOMAS_SILENCIO = "tomas_silencio"

/**
 * Horario de silencio de la persona (spec notifications). Las tomas suenan igual durante el silencio, salvo que
 * haya desactivado expresamente "criticos_en_silencio". Se guarda fuera de la base cifrada porque la alarma
 * lo necesita al instante; no contiene datos de salud.
 */
data class Silencio(val desde: LocalTime?, val hasta: LocalTime?, val zona: String, val tomasSuenan: Boolean) {
    fun activo(instante: Instant): Boolean {
        if (desde == null || hasta == null || desde == hasta) return false
        val hora = instante.atZone(ZoneId.of(zona)).toLocalTime()
        return if (desde < hasta) hora >= desde && hora < hasta else hora >= desde || hora < hasta
    }

    /** La alarma de una toma va sin sonido solo si está en silencio y la persona eligió no oírlas. */
    fun silenciarToma(instante: Instant) = !tomasSuenan && activo(instante)

    companion object {
        private const val ARCHIVO = "silencio"

        fun leer(contexto: Context): Silencio = contexto.getSharedPreferences(ARCHIVO, Context.MODE_PRIVATE).run {
            Silencio(getString("desde", null)?.let(LocalTime::parse), getString("hasta", null)?.let(LocalTime::parse),
                getString("zona", null) ?: "America/Santiago", getBoolean("tomas", true))
        }

        fun guardar(contexto: Context, p: PreferenciasAvisos) {
            contexto.getSharedPreferences(ARCHIVO, Context.MODE_PRIVATE).edit()
                .putString("desde", p.silencioDesde).putString("hasta", p.silencioHasta)
                .putString("zona", p.zonaHoraria).putBoolean("tomas", p.criticosEnSilencio ?: true).apply()
        }
    }
}

fun crearCanalSilencio(contexto: Context) {
    contexto.getSystemService(NotificationManager::class.java).createNotificationChannel(
        NotificationChannel(CANAL_TOMAS_SILENCIO, "Tomas durante el silencio", NotificationManager.IMPORTANCE_LOW).apply {
            description = "Solo si elegiste que las tomas no suenen en tu horario de silencio"
        })
}
