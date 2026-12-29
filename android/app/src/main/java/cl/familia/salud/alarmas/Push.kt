package cl.familia.salud.alarmas

import android.Manifest
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.os.Build
import androidx.core.app.NotificationCompat
import androidx.core.app.NotificationManagerCompat
import androidx.core.content.ContextCompat
import cl.familia.salud.BuildConfig
import cl.familia.salud.MainActivity
import cl.familia.salud.R
import cl.familia.salud.api.models.TokenPush
import cl.familia.salud.contenedor
import cl.familia.salud.datos.llamar
import com.google.firebase.FirebaseApp
import com.google.firebase.FirebaseOptions
import com.google.firebase.messaging.FirebaseMessaging
import com.google.firebase.messaging.FirebaseMessagingService
import com.google.firebase.messaging.RemoteMessage
import kotlin.coroutines.resume
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.launch
import kotlinx.coroutines.suspendCancellableCoroutine

const val CANAL_AVISOS = "avisos"
const val TEXTO_PUSH = "Hay un aviso familiar"
const val DETALLE_PUSH = "Conéctate a la red privada de la casa para ver el detalle."

/** Push opcional (design D1). Sin los datos de Firebase la app sigue funcionando con la sincronización periódica. */
object Push {
    fun configurado(): Boolean = BuildConfig.FCM_PROYECTO.isNotBlank() && BuildConfig.FCM_APPID.isNotBlank() &&
        BuildConfig.FCM_APIKEY.isNotBlank() && BuildConfig.FCM_REMITENTE.isNotBlank()

    fun iniciar(contexto: Context): Boolean {
        if (!configurado()) return false
        if (FirebaseApp.getApps(contexto).isEmpty()) {
            FirebaseApp.initializeApp(contexto, FirebaseOptions.Builder().setProjectId(BuildConfig.FCM_PROYECTO)
                .setApplicationId(BuildConfig.FCM_APPID).setApiKey(BuildConfig.FCM_APIKEY)
                .setGcmSenderId(BuildConfig.FCM_REMITENTE).build())
        }
        return true
    }

    /** Envía al servidor el token de este teléfono; el servidor nunca manda datos de salud por FCM. */
    suspend fun registrar(contexto: Context) {
        if (!iniciar(contexto)) return
        val token = suspendCancellableCoroutine<String?> { c ->
            FirebaseMessaging.getInstance().token.addOnCompleteListener { t -> c.resume(t.result.takeIf { t.isSuccessful }) }
        } ?: return
        llamar { contexto.contenedor.repositorio.cuentas.registrarPush(TokenPush(token)) }
    }
}

fun crearCanalAvisos(contexto: Context) {
    contexto.getSystemService(NotificationManager::class.java).createNotificationChannel(
        NotificationChannel(CANAL_AVISOS, "Avisos familiares", NotificationManager.IMPORTANCE_HIGH).apply {
            description = "Cambios de otros familiares y tomas sin confirmación"
            lockscreenVisibility = NotificationCompat.VISIBILITY_PRIVATE
        })
}

/** El push solo dice que hay un aviso: el detalle se trae del servidor por la red privada. */
fun mostrarAvisoGenerico(contexto: Context) {
    crearCanalAvisos(contexto)
    val abrir = PendingIntent.getActivity(contexto, 1, Intent(contexto, MainActivity::class.java), PendingIntent.FLAG_IMMUTABLE)
    val n = NotificationCompat.Builder(contexto, CANAL_AVISOS).setSmallIcon(R.drawable.ic_aviso)
        .setContentTitle(TEXTO_PUSH).setContentText(DETALLE_PUSH).setContentIntent(abrir).setAutoCancel(true)
        .setVisibility(NotificationCompat.VISIBILITY_PUBLIC).build()
    if (Build.VERSION.SDK_INT < Build.VERSION_CODES.TIRAMISU ||
        ContextCompat.checkSelfPermission(contexto, Manifest.permission.POST_NOTIFICATIONS) == PackageManager.PERMISSION_GRANTED) {
        NotificationManagerCompat.from(contexto).notify(AVISO_ID, n)
    }
}

private const val AVISO_ID = 4242

class ServicioPush : FirebaseMessagingService() {
    override fun onMessageReceived(mensaje: RemoteMessage) {
        mostrarAvisoGenerico(this)
        TrabajoSincronizacion.ahora(this)
    }

    override fun onNewToken(token: String) {
        val contexto = applicationContext
        if (contexto.contenedor.gestor.activa.value) CoroutineScope(SupervisorJob() + Dispatchers.IO).launch { Push.registrar(contexto) }
    }
}
