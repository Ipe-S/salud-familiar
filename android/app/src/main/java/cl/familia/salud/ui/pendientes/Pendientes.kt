package cl.familia.salud.ui.pendientes

import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.rememberCoroutineScope
import cl.familia.salud.datos.local.DaoLocal
import cl.familia.salud.datos.local.EnvioPendiente
import cl.familia.salud.ui.BotonPrincipal
import cl.familia.salud.ui.BotonSecundario
import cl.familia.salud.ui.BotonVolver
import cl.familia.salud.ui.Dato
import cl.familia.salud.ui.Pantalla
import cl.familia.salud.ui.Tarjeta
import cl.familia.salud.ui.Titulo
import java.time.OffsetDateTime
import java.time.ZoneId
import java.time.format.DateTimeFormatter
import kotlinx.coroutines.launch
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.contentOrNull
import kotlinx.serialization.json.int
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive

private val NOMBRES = mapOf(
    "fecha" to "Fecha y hora", "profesional" to "Profesional", "especialidad" to "Especialidad", "dosis" to "Dosis",
    "horario" to "Horario", "preparacion" to "Preparación", "llevar" to "Qué llevar", "estado" to "Estado",
    "nombre" to "Medicamento", "indicaciones" to "Indicaciones", "termino" to "Hasta", "inicio" to "Desde",
)
private val HORA = DateTimeFormatter.ofPattern("dd-MM-yyyy HH:mm")

/** Una diferencia entre el cambio hecho en este teléfono y lo que otra persona ya guardó. */
data class Diferencia(val campo: String, val mio: String, val guardado: String)

private fun texto(e: JsonElement?): String = when (e) {
    null, JsonNull -> "Sin dato"
    is JsonPrimitive -> e.contentOrNull?.let { v ->
        runCatching { OffsetDateTime.parse(v).atZoneSameInstant(ZoneId.systemDefault()).format(HORA) }.getOrDefault(v)
    } ?: "Sin dato"
    else -> e.toString()
}

/** Compara solo los campos que la persona cambió; nunca se combinan dosis, horarios ni fechas en silencio. */
fun diferencias(envio: EnvioPendiente): Pair<List<Diferencia>, JsonObject?> {
    val mio = envio.cuerpo?.let { Json.parseToJsonElement(it).jsonObject } ?: return emptyList<Diferencia>() to null
    val actual = envio.respuesta?.let { runCatching { Json.parseToJsonElement(it).jsonObject["actual"]?.jsonObject }.getOrNull() }
    val lista = mio.keys.filter { it in NOMBRES }.map { k -> Diferencia(NOMBRES.getValue(k), texto(mio[k]), texto(actual?.get(k))) }
    return lista to actual
}

/** Cuerpo para reenviar "mi versión" sobre la versión que ya está guardada. */
fun conservarMio(envio: EnvioPendiente, actual: JsonObject): String {
    val mio = Json.parseToJsonElement(envio.cuerpo!!).jsonObject
    return JsonObject(mio + ("version" to JsonPrimitive(actual["version"]!!.jsonPrimitive.int))).toString()
}

private fun detalle(respuesta: String?): String = respuesta?.let {
    runCatching { Json.parseToJsonElement(it).jsonObject["detail"]?.jsonPrimitive?.contentOrNull }.getOrNull()
} ?: "El servidor no aceptó el cambio."

@Composable
fun PantallaPendientes(
    dao: DaoLocal,
    reenviar: suspend (EnvioPendiente, String) -> Unit,
    sincronizar: suspend () -> Unit,
    volver: () -> Unit,
) {
    val envios by dao.envios().collectAsState(emptyList())
    val alcance = rememberCoroutineScope()
    Pantalla {
        BotonVolver(volver)
        Titulo("Cambios sin enviar")
        if (envios.isEmpty()) Text("Todo está enviado.")
        if (envios.any { it.estado == EnvioPendiente.PENDIENTE }) BotonPrincipal("Enviar ahora", { alcance.launch { sincronizar() } })
        envios.forEach { e ->
            Tarjeta {
                Text(e.descripcion, style = MaterialTheme.typography.titleMedium)
                when (e.estado) {
                    EnvioPendiente.PENDIENTE -> Text(if (e.intentos == 0) "Se enviará al conectarse." else "Sin conexión; se reintentará.")
                    EnvioPendiente.ERROR -> {
                        Text(detalle(e.respuesta), color = MaterialTheme.colorScheme.error)
                        BotonSecundario("Descartar este cambio", { alcance.launch { dao.quitarEnvio(e.id) } })
                    }
                    EnvioPendiente.CONFLICTO -> {
                        Text("Otra persona cambió este registro mientras tanto. Elige qué conservar.", color = MaterialTheme.colorScheme.error)
                        val (lista, actual) = diferencias(e)
                        actual?.get("actualizada")?.let { Dato("Guardado por otra persona", texto(it)) }
                        lista.forEach { d ->
                            Dato("${d.campo}: tu cambio", d.mio)
                            Dato("${d.campo}: ya guardado", d.guardado)
                        }
                        if (actual != null) BotonSecundario("Conservar mi cambio", { alcance.launch { reenviar(e, conservarMio(e, actual)) } })
                        BotonSecundario("Conservar lo ya guardado", { alcance.launch { dao.quitarEnvio(e.id) } })
                    }
                }
            }
        }
    }
}
