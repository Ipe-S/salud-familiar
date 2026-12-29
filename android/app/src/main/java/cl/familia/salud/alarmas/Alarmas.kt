package cl.familia.salud.alarmas

import android.Manifest
import android.app.AlarmManager
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.media.AudioAttributes
import android.media.RingtoneManager
import android.os.Build
import androidx.core.app.NotificationCompat
import androidx.core.app.NotificationManagerCompat
import androidx.core.content.ContextCompat
import cl.familia.salud.MainActivity
import cl.familia.salud.R
import java.time.Duration
import java.time.Instant

const val CANAL_TOMAS = "tomas"
const val TEXTO_GENERICO = "Hay un aviso familiar"
private const val EXTRA_TOMA = "toma"
private const val EXTRA_MED = "medicamento"
private const val EXTRA_INTEGRANTE = "integrante"
private const val EXTRA_TITULO = "titulo"
private const val EXTRA_DETALLE = "detalle"
private const val EXTRA_CRITICA = "critica"
const val ACCION_TOMADA = "cl.familia.salud.TOMADA"
const val ACCION_POSPONER = "cl.familia.salud.POSPONER"
val POSPOSICION: Duration = Duration.ofMinutes(15)

/** Programa las alarmas con AlarmManager y recuerda cuáles quedaron activas para poder cancelarlas. */
class ProgramadorAlarmas(private val contexto: Context) {
    private val alarmManager = contexto.getSystemService(AlarmManager::class.java)
    private val prefs = contexto.getSharedPreferences("alarmas", Context.MODE_PRIVATE)

    fun puedeSerExacta(): Boolean = Build.VERSION.SDK_INT < Build.VERSION_CODES.S || alarmManager.canScheduleExactAlarms()

    fun programar(alarmas: List<Alarma>) {
        val nuevas = alarmas.map { it.codigo }.toSet()
        prefs.getStringSet(CLAVE, emptySet())!!.map(String::toInt).filterNot { it in nuevas }.forEach { cancelar(it) }
        alarmas.forEach { programar(it) }
        prefs.edit().putStringSet(CLAVE, nuevas.map(Int::toString).toSet()).apply()
    }

    fun programar(a: Alarma) {
        val pi = PendingIntent.getBroadcast(contexto, a.codigo, intentAlarma(contexto, a),
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE)
        val cuando = a.cuando.toEpochMilli()
        if (puedeSerExacta()) {
            alarmManager.setExactAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, cuando, pi)
        } else {
            alarmManager.setWindow(AlarmManager.RTC_WAKEUP, cuando, Duration.ofMinutes(10).toMillis(), pi)
        }
    }

    private fun cancelar(codigo: Int) {
        PendingIntent.getBroadcast(contexto, codigo, Intent(contexto, ReceptorAlarma::class.java),
            PendingIntent.FLAG_NO_CREATE or PendingIntent.FLAG_IMMUTABLE)?.let { alarmManager.cancel(it); it.cancel() }
    }

    fun cancelarTodas() {
        prefs.getStringSet(CLAVE, emptySet())!!.map(String::toInt).forEach { cancelar(it) }
        prefs.edit().clear().apply()
        NotificationManagerCompat.from(contexto).cancelAll()
    }

    private companion object {
        const val CLAVE = "programadas"
    }
}

fun intentAlarma(contexto: Context, a: Alarma): Intent = Intent(contexto, ReceptorAlarma::class.java)
    .putExtra(EXTRA_TOMA, a.tomaId).putExtra(EXTRA_MED, a.medicamentoId).putExtra(EXTRA_INTEGRANTE, a.integranteId)
    .putExtra(EXTRA_TITULO, a.titulo).putExtra(EXTRA_DETALLE, a.detalle).putExtra(EXTRA_CRITICA, a.critica)

fun alarmaDe(intent: Intent): Alarma? {
    val toma = intent.getStringExtra(EXTRA_TOMA) ?: return null
    return Alarma(toma, intent.getStringExtra(EXTRA_MED) ?: return null, intent.getStringExtra(EXTRA_INTEGRANTE) ?: return null,
        Instant.now(), intent.getStringExtra(EXTRA_TITULO).orEmpty(), intent.getStringExtra(EXTRA_DETALLE).orEmpty(),
        intent.getBooleanExtra(EXTRA_CRITICA, false))
}

fun crearCanales(contexto: Context) {
    val canal = NotificationChannel(CANAL_TOMAS, "Tomas de medicamentos", NotificationManager.IMPORTANCE_HIGH).apply {
        description = "Alarmas de las tomas, también sin conexión"
        setSound(RingtoneManager.getDefaultUri(RingtoneManager.TYPE_ALARM),
            AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_ALARM).build())
        enableVibration(true)
        lockscreenVisibility = NotificationCompat.VISIBILITY_PRIVATE
    }
    contexto.getSystemService(NotificationManager::class.java).createNotificationChannel(canal)
    crearCanalSilencio(contexto)
}

/** Suena aunque no haya red: todo lo necesario viaja en el intent de la alarma. */
class ReceptorAlarma : BroadcastReceiver() {
    override fun onReceive(contexto: Context, intent: Intent) {
        val toma = intent.getStringExtra(EXTRA_TOMA) ?: return
        crearCanales(contexto)
        val canal = if (Silencio.leer(contexto).silenciarToma(Instant.now())) CANAL_TOMAS_SILENCIO else CANAL_TOMAS
        fun accion(nombre: String, etiqueta: String) = NotificationCompat.Action(0, etiqueta,
            PendingIntent.getBroadcast(contexto, (toma + nombre).hashCode(),
                Intent(contexto, ReceptorAccion::class.java).setAction(nombre).putExtras(intent),
                PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE))
        val abrir = PendingIntent.getActivity(contexto, 0, Intent(contexto, MainActivity::class.java),
            PendingIntent.FLAG_IMMUTABLE)
        val publica = NotificationCompat.Builder(contexto, CANAL_TOMAS)
            .setSmallIcon(R.drawable.ic_aviso).setContentTitle(TEXTO_GENERICO).build()
        val notificacion = NotificationCompat.Builder(contexto, canal)
            .setSmallIcon(R.drawable.ic_aviso)
            .setContentTitle(intent.getStringExtra(EXTRA_TITULO))
            .setContentText(intent.getStringExtra(EXTRA_DETALLE))
            .setStyle(NotificationCompat.BigTextStyle().bigText(intent.getStringExtra(EXTRA_DETALLE)))
            .setCategory(NotificationCompat.CATEGORY_ALARM)
            .setPriority(NotificationCompat.PRIORITY_MAX)
            .setVisibility(NotificationCompat.VISIBILITY_PRIVATE)
            .setPublicVersion(publica)
            .setContentIntent(abrir)
            .setAutoCancel(true)
            .addAction(accion(ACCION_TOMADA, "Tomada"))
            .addAction(accion(ACCION_POSPONER, "Posponer 15 min"))
            .build()
        if (ContextCompat.checkSelfPermission(contexto, Manifest.permission.POST_NOTIFICATIONS) == PackageManager.PERMISSION_GRANTED ||
            Build.VERSION.SDK_INT < Build.VERSION_CODES.TIRAMISU) {
            NotificationManagerCompat.from(contexto).notify(toma.hashCode(), notificacion)
        }
    }
}
