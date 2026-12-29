package cl.familia.salud.ui.agenda

import android.content.Intent
import android.provider.CalendarContract
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.platform.LocalContext
import cl.familia.salud.api.models.Atencion
import cl.familia.salud.ui.BotonSecundario
import cl.familia.salud.ui.Confirmar

/** Título inicial genérico: el calendario del teléfono puede sincronizarse con Google u otros (spec data-export). */
const val TITULO_CALENDARIO = "Compromiso familiar"
const val AVISO_CALENDARIO = "El calendario del teléfono puede sincronizarse con Google u otros servicios. " +
    "Se propondrá el título «$TITULO_CALENDARIO», sin lugar ni detalles de salud. Puedes cambiarlo antes de guardar."

/** Sin lugar ni descripción: solo título genérico y horario. La persona lo edita en su calendario antes de guardar. */
fun intentCalendario(a: Atencion): Intent {
    val inicio = a.fecha!!.toInstant().toEpochMilli()
    return Intent(Intent.ACTION_INSERT, CalendarContract.Events.CONTENT_URI)
        .putExtra(CalendarContract.Events.TITLE, TITULO_CALENDARIO)
        .putExtra(CalendarContract.EXTRA_EVENT_BEGIN_TIME, inicio)
        .putExtra(CalendarContract.EXTRA_EVENT_END_TIME, inicio + a.duracionMinutos * 60_000L)
}

@Composable
fun BotonCalendario(a: Atencion) {
    if (a.fecha == null) return
    val contexto = LocalContext.current
    var preguntar by rememberSaveable { mutableStateOf(false) }
    BotonSecundario("Agregar a mi calendario", { preguntar = true })
    if (preguntar) {
        Confirmar(AVISO_CALENDARIO, "Continuar", {
            preguntar = false
            contexto.startActivity(intentCalendario(a))
        }, { preguntar = false })
    }
}
