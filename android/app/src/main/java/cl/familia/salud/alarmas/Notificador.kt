package cl.familia.salud.alarmas

import android.Manifest
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.os.Build
import androidx.core.app.NotificationCompat
import androidx.core.app.NotificationManagerCompat
import androidx.core.content.ContextCompat
import cl.familia.salud.MainActivity
import cl.familia.salud.R
import cl.familia.salud.api.models.Aviso

/**
 * Sin push, los avisos del servidor llegan con la sincronización y se muestran como notificación local.
 * En la pantalla bloqueada solo se ve "Hay un aviso familiar"; el texto completo, al desbloquear.
 */
object Notificador {
    private const val ARCHIVO = "avisos_vistos"

    fun nuevos(contexto: Context, avisos: List<Aviso>): List<Aviso> {
        val prefs = contexto.getSharedPreferences(ARCHIVO, Context.MODE_PRIVATE)
        val vistos = prefs.getStringSet("ids", emptySet())!!
        val nuevos = avisos.filter { it.id.toString() !in vistos }
        prefs.edit().putStringSet("ids", (vistos + nuevos.map { it.id.toString() }).toList().takeLast(300).toSet()).apply()
        return nuevos
    }

    fun mostrar(contexto: Context, avisos: List<Aviso>) {
        val nuevos = nuevos(contexto, avisos)
        if (nuevos.isEmpty()) return
        crearCanalAvisos(contexto)
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU &&
            ContextCompat.checkSelfPermission(contexto, Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) return
        val abrir = PendingIntent.getActivity(contexto, 2, Intent(contexto, MainActivity::class.java), PendingIntent.FLAG_IMMUTABLE)
        val publica = NotificationCompat.Builder(contexto, CANAL_AVISOS).setSmallIcon(R.drawable.ic_aviso).setContentTitle(TEXTO_PUSH).build()
        nuevos.forEach { a ->
            val n = NotificationCompat.Builder(contexto, if (a.critico == true) CANAL_TOMAS else CANAL_AVISOS)
                .setSmallIcon(R.drawable.ic_aviso).setContentTitle("Aviso familiar").setContentText(a.mensaje)
                .setStyle(NotificationCompat.BigTextStyle().bigText(a.mensaje))
                .setVisibility(NotificationCompat.VISIBILITY_PRIVATE).setPublicVersion(publica)
                .setContentIntent(abrir).setAutoCancel(true).build()
            NotificationManagerCompat.from(contexto).notify(a.id.hashCode(), n)
        }
    }
}
