package cl.familia.salud.ui.agenda

import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.produceState
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import cl.familia.salud.api.models.Atencion
import cl.familia.salud.api.models.CuentaFamilia
import cl.familia.salud.datos.Resultado
import cl.familia.salud.ui.BotonSecundario
import cl.familia.salud.ui.Confirmar
import cl.familia.salud.ui.MensajeError
import cl.familia.salud.ui.Opcion
import cl.familia.salud.ui.Subtitulo
import kotlinx.coroutines.launch

fun cuerpoAcompanante(cuenta: String?, forzar: Boolean) = if (cuenta == null) """{"cuenta_id":null,"forzar":$forzar}"""
    else """{"cuenta_id":"$cuenta","forzar":$forzar}"""

/** Elegir quién acompaña. Si la persona ya tiene otra atención a esa hora, el servidor lo advierte y se puede seguir igual. */
@Composable
fun ElegirAcompanante(
    a: Atencion,
    cuentas: suspend () -> Resultado<List<CuentaFamilia>>,
    asignar: suspend (cuerpo: String) -> Resultado<*>,
    listo: () -> Unit,
) {
    var abierto by rememberSaveable { mutableStateOf(false) }
    var choque by rememberSaveable { mutableStateOf<Pair<String, String>?>(null) }
    var mensaje by rememberSaveable { mutableStateOf<String?>(null) }
    val alcance = rememberCoroutineScope()
    if (!abierto) {
        BotonSecundario(if (a.acompananteId == null) "Elegir acompañante" else "Cambiar acompañante", { abierto = true })
        return
    }
    val lista by produceState<Resultado<List<CuentaFamilia>>?>(null) { value = cuentas() }
    fun enviar(cuenta: String?, forzar: Boolean) = alcance.launch {
        when (val r = asignar(cuerpoAcompanante(cuenta, forzar))) {
            is Resultado.Ok -> { abierto = false; mensaje = null; listo() }
            is Resultado.Error -> if (cuenta != null && !forzar && r.mensaje.contains("otra atención", ignoreCase = true)) {
                choque = cuenta to r.mensaje
            } else mensaje = r.mensaje
        }
    }
    Subtitulo("¿Quién acompaña?")
    when (val r = lista) {
        null -> Text("Cargando…")
        is Resultado.Error -> MensajeError(r.mensaje)
        is Resultado.Ok -> r.valor.forEach { c -> Opcion(c.nombre, a.acompananteId == c.id) { enviar(c.id.toString(), false) } }
    }
    if (a.acompananteId != null) BotonSecundario("Quitar acompañante", { enviar(null, false) })
    BotonSecundario("Cancelar", { abierto = false })
    MensajeError(mensaje)
    choque?.let { (cuenta, texto) ->
        Confirmar("$texto ¿Asignarla igual?", "Asignar igual", { choque = null; enviar(cuenta, true) }, { choque = null })
    }
}
