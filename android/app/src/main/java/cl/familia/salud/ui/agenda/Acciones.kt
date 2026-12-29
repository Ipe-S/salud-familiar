package cl.familia.salud.ui.agenda

import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.text.input.KeyboardType
import cl.familia.salud.api.models.Atencion
import cl.familia.salud.ui.BotonPrincipal
import cl.familia.salud.ui.BotonSecundario
import cl.familia.salud.ui.Campo
import cl.familia.salud.ui.Confirmar
import cl.familia.salud.ui.MensajeError
import cl.familia.salud.ui.Subtitulo
import java.time.LocalDate
import java.time.LocalTime
import java.time.ZoneId
import java.time.format.DateTimeFormatter
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.put

private val DIA = DateTimeFormatter.ofPattern("d-M-yyyy")

/** Cuerpo para reprogramar; la nueva fecha usa la zona de la atención. */
fun cuerpoReprogramar(fecha: String, hora: String, zona: String): Result<String> = runCatching {
    val dia = runCatching { LocalDate.parse(fecha.trim(), DIA) }.getOrNull() ?: throw IllegalArgumentException("Escribe la fecha como día-mes-año.")
    val momento = runCatching { LocalTime.parse(hora.trim().padStart(5, '0')) }.getOrNull() ?: throw IllegalArgumentException("Escribe la hora como 08:30.")
    buildJsonObject {
        put("estado", "reprogramada")
        put("fecha", dia.atTime(momento).atZone(ZoneId.of(zona)).toOffsetDateTime().toString())
    }.toString()
}

/** Cierre de la atención: notas, resultado pendiente y próximo control. No interpreta resultados. */
fun cuerpoCierre(notas: String, resultado: String, meses: String): Result<String> = runCatching {
    val fecha = resultado.trim().takeIf { it.isNotEmpty() }?.let {
        runCatching { LocalDate.parse(it, DIA) }.getOrNull() ?: throw IllegalArgumentException("Escribe la fecha del resultado como día-mes-año.")
    }
    val proximo = meses.trim().takeIf { it.isNotEmpty() }?.let {
        it.toIntOrNull()?.takeIf { n -> n in 1..36 } ?: throw IllegalArgumentException("El próximo control va de 1 a 36 meses.")
    }
    buildJsonObject {
        notas.trim().takeIf { it.isNotEmpty() }?.let { put("notas", it) }
        fecha?.let { put("resultado_esperado", it.toString()) }
        proximo?.let { put("proximo_control_meses", it) }
    }.toString()
}

@Composable
fun AccionesAtencion(a: Atencion, enviar: (metodo: String, ruta: String, cuerpo: String, descripcion: String) -> Unit) {
    val base = "/integrantes/${a.integranteId}/atenciones/${a.id}"
    var abierta by rememberSaveable { mutableStateOf<String?>(null) }
    var fecha by rememberSaveable { mutableStateOf("") }
    var hora by rememberSaveable { mutableStateOf("") }
    var notas by rememberSaveable { mutableStateOf("") }
    var resultado by rememberSaveable { mutableStateOf("") }
    var meses by rememberSaveable { mutableStateOf("") }
    var error by rememberSaveable { mutableStateOf<String?>(null) }
    val activa = a.estado in setOf(Atencion.Estado.agendada, Atencion.Estado.confirmada, Atencion.Estado.reprogramada)
    if (!activa) return
    when (abierta) {
        "reprogramar" -> {
            Subtitulo("Nueva fecha")
            Campo(fecha, { fecha = it }, "Fecha", "Día-mes-año", KeyboardType.Number)
            Campo(hora, { hora = it }, "Hora", "Por ejemplo 08:30", KeyboardType.Number, ultimo = true)
            MensajeError(error)
            BotonPrincipal("Guardar la nueva fecha", {
                cuerpoReprogramar(fecha, hora, a.zonaHoraria).onFailure { error = it.message }
                    .onSuccess { enviar("POST", "$base/estado", it, "Reprogramar atención"); abierta = null }
            })
        }
        "cerrar" -> {
            Subtitulo("Se realizó")
            Campo(notas, { notas = it }, "Notas (opcional)", "Lo que indicaron en la atención")
            Campo(resultado, { resultado = it }, "Fecha estimada del resultado (opcional)", "Día-mes-año")
            Campo(meses, { meses = it }, "Próximo control en meses (opcional)", "Por ejemplo 3", KeyboardType.Number, ultimo = true)
            MensajeError(error)
            BotonPrincipal("Guardar", {
                cuerpoCierre(notas, resultado, meses).onFailure { error = it.message }
                    .onSuccess { enviar("POST", "$base/cerrar", it, "Atención realizada"); abierta = null }
            })
        }
        "cancelar" -> Confirmar("¿Cancelar esta atención? Se dejarán de enviar sus recordatorios.", "Cancelar atención", {
            enviar("POST", "$base/estado", """{"estado":"cancelada"}""", "Cancelar atención"); abierta = null
        }, { abierta = null })
        "inasistencia" -> Confirmar("¿Registrar que no se asistió? Después puedes agendar una nueva hora.", "Registrar", {
            enviar("POST", "$base/estado", """{"estado":"inasistencia"}""", "Inasistencia"); abierta = null
        }, { abierta = null })
    }
    if (abierta == null || abierta == "cancelar" || abierta == "inasistencia") {
        Text("Otras acciones")
        BotonSecundario("Se realizó", { abierta = "cerrar"; error = null })
        BotonSecundario("Cambiar la fecha", { abierta = "reprogramar"; error = null })
        BotonSecundario("No se asistió", { abierta = "inasistencia" })
        BotonSecundario("Cancelar la atención", { abierta = "cancelar" })
    }
}
