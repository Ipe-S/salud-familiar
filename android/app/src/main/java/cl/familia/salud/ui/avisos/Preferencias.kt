package cl.familia.salud.ui.avisos

import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import cl.familia.salud.api.models.PreferenciasAvisos
import cl.familia.salud.datos.Resultado
import cl.familia.salud.ui.BotonSecundario
import cl.familia.salud.ui.Campo
import cl.familia.salud.ui.Casilla
import cl.familia.salud.ui.MensajeError
import cl.familia.salud.ui.Subtitulo
import java.time.LocalTime
import kotlinx.coroutines.launch

/** Avisos que la persona puede dejar de recibir. Los de tomas críticas, teléfonos sin contacto y respaldos no. */
val AVISOS_OPCIONALES = listOf(
    "atencion_recordatorio" to "Recordatorios de horas", "atencion_por_agendar" to "Controles por agendar",
    "stock_bajo" to "Stock bajo", "receta_por_vencer" to "Recetas por vencer", "retiro_sin_encargado" to "Retiros sin encargado",
    "ficha_sin_revisar" to "Ficha de emergencia sin revisar",
)

fun armarPreferencias(desde: String, hasta: String, tomasSuenan: Boolean, desactivados: Set<String>): Result<PreferenciasAvisos> =
    runCatching {
        fun hora(t: String) = t.trim().takeIf { it.isNotEmpty() }?.let {
            runCatching { LocalTime.parse(it.padStart(5, '0')) }.getOrNull() ?: throw IllegalArgumentException("Escribe las horas como 22:00.")
        }
        val d = hora(desde)
        val h = hora(hasta)
        require((d == null) == (h == null)) { "Indica el inicio y el fin del silencio, o deja ambos vacíos." }
        PreferenciasAvisos(d?.toString(), h?.toString(), "America/Santiago", tomasSuenan, desactivados.sorted())
    }

@Composable
fun SeccionPreferencias(cargar: suspend () -> Resultado<PreferenciasAvisos>, guardar: suspend (PreferenciasAvisos) -> Resultado<*>) {
    val alcance = rememberCoroutineScope()
    var desde by rememberSaveable { mutableStateOf("") }
    var hasta by rememberSaveable { mutableStateOf("") }
    var tomasSuenan by rememberSaveable { mutableStateOf(true) }
    var desactivados by rememberSaveable { mutableStateOf(setOf<String>()) }
    var mensaje by rememberSaveable { mutableStateOf<String?>(null) }
    LaunchedEffect(Unit) {
        (cargar() as? Resultado.Ok)?.valor?.let { p ->
            desde = p.silencioDesde?.take(5).orEmpty(); hasta = p.silencioHasta?.take(5).orEmpty()
            tomasSuenan = p.criticosEnSilencio ?: true; desactivados = p.tiposDesactivados.orEmpty().toSet()
        }
    }
    Subtitulo("Horario de silencio")
    Text("Los avisos que no son urgentes se entregan al terminar el silencio.")
    Campo(desde, { desde = it }, "Desde", "Por ejemplo 22:00")
    Campo(hasta, { hasta = it }, "Hasta", "Por ejemplo 07:00", ultimo = true)
    Casilla("Que las tomas y los avisos de tomas críticas suenen igual durante el silencio", tomasSuenan) { tomasSuenan = it }
    if (!tomasSuenan) Text("Atención: las alarmas de tus tomas no sonarán en ese horario.")
    Subtitulo("Avisos que quiero recibir")
    AVISOS_OPCIONALES.forEach { (tipo, texto) ->
        Casilla(texto, tipo !in desactivados) { desactivados = if (it) desactivados - tipo else desactivados + tipo }
    }
    MensajeError(mensaje)
    BotonSecundario("Guardar preferencias", {
        armarPreferencias(desde, hasta, tomasSuenan, desactivados).onFailure { mensaje = it.message }.onSuccess { p ->
            alcance.launch { mensaje = if (guardar(p) is Resultado.Ok) "Preferencias guardadas." else "No se pudieron guardar. Revisa la conexión." }
        }
    })
}
