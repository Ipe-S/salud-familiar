package cl.familia.salud.alarmas

import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import androidx.core.app.NotificationManagerCompat
import cl.familia.salud.contenedor
import java.time.Instant
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.launch

/** "Tomada" o "Posponer" desde la notificación: queda en la cola local y se envía al recuperar conexión. */
class ReceptorAccion : BroadcastReceiver() {
    override fun onReceive(contexto: Context, intent: Intent) {
        val alarma = alarmaDe(intent) ?: return
        if (alarma.tomaId.startsWith("prueba:")) {
            NotificationManagerCompat.from(contexto).cancel(alarma.tomaId.hashCode())
            return
        }
        val pendiente = goAsync()
        NotificationManagerCompat.from(contexto).cancel(alarma.tomaId.hashCode())
        CoroutineScope(SupervisorJob() + Dispatchers.IO).launch {
            try {
                procesarAccion(contexto, intent.action, alarma)
            } finally {
                pendiente.finish()
            }
        }
    }
}

/** Reprograma al reiniciar el teléfono, cambiar la hora o la zona horaria, o actualizar la app. */
class ReceptorArranque : BroadcastReceiver() {
    override fun onReceive(contexto: Context, intent: Intent) {
        val pendiente = goAsync()
        CoroutineScope(SupervisorJob() + Dispatchers.IO).launch {
            try {
                contexto.contenedor.reprogramarAlarmas()
                if (contexto.contenedor.gestor.activa.value) Despertador.programar(contexto)
            } finally {
                pendiente.finish()
            }
        }
    }
}
/** Registra "Tomada" o "Posponer": queda en la cola local y se envía al recuperar conexión. */
suspend fun procesarAccion(contexto: Context, accion: String?, alarma: Alarma) {
    val c = contexto.contenedor
    if (accion == ACCION_TOMADA) {
        c.tomas.registrar(alarma.integranteId, alarma.medicamentoId, alarma.tomaId, "tomada", null)
    } else {
        val hasta = Instant.now().plus(POSPOSICION)
        c.tomas.registrar(alarma.integranteId, alarma.medicamentoId, alarma.tomaId, "pospuesta", hasta)
        ProgramadorAlarmas(contexto).programar(alarma.copy(cuando = hasta))
    }
    TrabajoSincronizacion.ahora(contexto)
}

