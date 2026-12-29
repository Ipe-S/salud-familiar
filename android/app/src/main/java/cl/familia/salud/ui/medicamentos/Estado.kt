package cl.familia.salud.ui.medicamentos

import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import cl.familia.salud.ui.BotonPrincipal
import cl.familia.salud.ui.BotonSecundario
import cl.familia.salud.ui.Campo
import cl.familia.salud.ui.MensajeError
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.put

/** Suspender o terminar guarda una versión nueva con fecha y motivo; las alarmas se cancelan en todos los teléfonos al sincronizar. */
fun cuerpoEstado(estado: String, motivo: String): Result<String> = runCatching {
    require(estado == "activo" || motivo.isNotBlank()) { "Escribe el motivo, por ejemplo «lo indicó el médico en el control»." }
    buildJsonObject { put("estado", estado); motivo.trim().takeIf { it.isNotEmpty() }?.let { put("motivo", it) } }.toString()
}

@Composable
fun CambiarEstado(nombre: String, enviar: (cuerpo: String, descripcion: String) -> Unit) {
    var accion by rememberSaveable { mutableStateOf<String?>(null) }
    var motivo by rememberSaveable { mutableStateOf("") }
    var error by rememberSaveable { mutableStateOf<String?>(null) }
    when (val a = accion) {
        null -> {
            BotonSecundario("Suspender $nombre", { accion = "suspendido" })
            BotonSecundario("Terminar $nombre", { accion = "terminado" })
        }
        else -> {
            Campo(motivo, { motivo = it }, "Motivo", "Por ejemplo: lo indicó el médico en el control", ultimo = true)
            MensajeError(error)
            BotonPrincipal(if (a == "suspendido") "Suspender y cancelar sus alarmas" else "Terminar y cancelar sus alarmas", {
                cuerpoEstado(a, motivo).onFailure { error = it.message }.onSuccess {
                    enviar(it, (if (a == "suspendido") "Suspender " else "Terminar ") + nombre); accion = null; motivo = ""
                }
            })
            BotonSecundario("Cancelar", { accion = null; error = null })
        }
    }
}
