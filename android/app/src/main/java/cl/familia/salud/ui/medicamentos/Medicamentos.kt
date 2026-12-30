package cl.familia.salud.ui.medicamentos

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Row
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.produceState
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.unit.dp
import cl.familia.salud.api.models.Tratamiento
import cl.familia.salud.datos.local.DaoLocal
import cl.familia.salud.datos.local.Sincronizador
import cl.familia.salud.datos.local.TomaLocal
import cl.familia.salud.medicamentos.TomaPrevista
import cl.familia.salud.medicamentos.generarTomas
import cl.familia.salud.ui.BotonPrincipal
import cl.familia.salud.ui.BotonSecundario
import cl.familia.salud.ui.BotonVolver
import cl.familia.salud.ui.Pantalla
import cl.familia.salud.ui.Tarjeta
import cl.familia.salud.ui.BotonContorno
import cl.familia.salud.ui.Subtitulo
import cl.familia.salud.ui.Titulo
import java.time.Instant
import java.time.LocalDate
import java.time.ZoneId
import java.time.format.DateTimeFormatter
import kotlinx.coroutines.launch

/** Textos fijos de la pantalla. Ninguno sugiere dosis ni qué hacer ante una toma: eso lo indica el profesional. */
object TextosMedicamentos {
    const val OMISION = "La toma quedó registrada como omitida. Ante cualquier duda, consulta al profesional " +
        "tratante o al químico farmacéutico."
    const val SIN_CONFIRMACION = "Sin confirmación"
    const val SEGUN_NECESIDAD = "Según necesidad: sin horario fijo"
    const val REVISAR = "Revisa que el resumen coincida con la receta antes de guardar."
    const val SIN_PUSH = "Sin avisos push, los cuidadores se enteran cuando su teléfono sincroniza, y puede atrasarse. " +
        "Las alarmas de la persona suenan igual a su hora."
}

private val HORA = DateTimeFormatter.ofPattern("HH:mm")
private val DIA_HORA = DateTimeFormatter.ofPattern("dd-MM HH:mm")

fun tomasDeHoy(t: Tratamiento, ahora: Instant = Instant.now()): List<TomaPrevista> {
    val zona = ZoneId.of(t.zonaHoraria)
    val hoy = LocalDate.ofInstant(ahora, zona)
    return generarTomas(t.id.toString(), t.horario, t.zonaHoraria, t.inicio, t.termino,
        hoy.atStartOfDay(zona).toInstant(), hoy.plusDays(1).atStartOfDay(zona).toInstant())
}

fun textoToma(p: TomaPrevista, registro: TomaLocal?, zona: String): String {
    val hora = p.cuando.atZone(ZoneId.of(zona)).format(HORA)
    val estado = when (registro?.estado) {
        "tomada" -> "Tomada" + (registro.registradaPor?.let { ", confirmó $it" } ?: "") + (if (registro.pendiente) " (por enviar)" else "")
        "omitida" -> "Omitida"
        "pospuesta" -> "Pospuesta"
        else -> TextosMedicamentos.SIN_CONFIRMACION
    }
    return "$hora · $estado"
}

@Composable
fun PantallaMedicamentos(
    dao: DaoLocal,
    integranteId: String,
    nombre: String,
    puedeGestionar: Boolean,
    registrar: suspend (medicamento: String, toma: String, estado: String) -> Unit,
    nuevo: () -> Unit,
    volver: () -> Unit,
    ultimoContacto: Long? = null,
    nuevaReceta: (() -> Unit)? = null,
    moverStock: (suspend (medicamento: String, cuerpo: String, descripcion: String) -> Unit)? = null,
    cambiarEstado: (suspend (medicamento: String, cuerpo: String, descripcion: String) -> Unit)? = null,
) {
    val inactivos by dao.medicamentosInactivos(integranteId).collectAsState(emptyList())
    val locales by dao.medicamentos(integranteId).collectAsState(emptyList())
    var version by remember { mutableIntStateOf(0) }
    var omitida by remember { mutableStateOf<String?>(null) }
    val alcance = rememberCoroutineScope()
    Pantalla {
        BotonVolver(volver)
        Titulo("Medicamentos de $nombre")
        ultimoContacto?.let {
            Text("Último contacto del teléfono de $nombre: " + java.time.Instant.ofEpochMilli(it).atZone(ZoneId.systemDefault()).format(DIA_HORA),
                color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
        if (puedeGestionar) BotonPrincipal("Agregar un tratamiento", nuevo)
        if (puedeGestionar) nuevaReceta?.let { BotonSecundario("Registrar una receta", it) }
        if (locales.isEmpty()) Text("No hay medicamentos activos registrados.")
        locales.map(Sincronizador::tratamiento).forEach { t ->
            val registros by produceState(emptyMap<String, TomaLocal>(), t.id, version) {
                value = dao.tomas(t.id.toString()).associateBy { it.id }
            }
            Tarjeta {
                Text(t.nombre + (t.presentacion?.let { " · $it" } ?: ""), style = MaterialTheme.typography.titleLarge)
                Text("Dosis indicada: ${t.dosis}")
                t.indicaciones?.let { Text("Indicaciones de la receta: $it") }
                Text("En casa: ${t.stock.substringBefore(".")}" + (t.diasRestantes?.let { ", alcanza para unos $it días" } ?: ""))
                if (t.horario.tipo.value == "segun_necesidad") Text(TextosMedicamentos.SEGUN_NECESIDAD)
                if (puedeGestionar && moverStock != null) RegistroStock { cuerpo, que ->
                    alcance.launch { moverStock(t.id.toString(), cuerpo, "Stock de ${t.nombre}: $que") }
                }
                if (puedeGestionar && cambiarEstado != null) CambiarEstado(t.nombre) { cuerpo, que ->
                    alcance.launch { cambiarEstado(t.id.toString(), cuerpo, que) }
                }
                tomasDeHoy(t).forEach { p ->
                    val registro = registros[p.id]
                    Text(textoToma(p, registro, t.zonaHoraria), style = MaterialTheme.typography.titleMedium)
                    if (puedeGestionar && registro?.estado !in setOf("tomada", "omitida")) {
                        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                            BotonPrincipal("Tomada a las ${p.cuando.atZone(ZoneId.of(t.zonaHoraria)).format(HORA)}", {
                                alcance.launch { registrar(t.id.toString(), p.id, "tomada"); version++ }
                            })
                        }
                        BotonContorno("No se tomó", {
                            alcance.launch {
                                registrar(t.id.toString(), p.id, "omitida"); version++
                                omitida = listOfNotNull(TextosMedicamentos.OMISION, t.indicaciones?.let { "Indicaciones de la receta: $it" })
                                    .joinToString("\n\n")
                            }
                        })
                    }
                }
            }
        }
        if (inactivos.isNotEmpty()) Subtitulo("Suspendidos o terminados")
        inactivos.map(Sincronizador::tratamiento).forEach { t ->
            Tarjeta {
                Text("${t.nombre}: ${t.estado.value}", style = MaterialTheme.typography.titleMedium)
                if (puedeGestionar && cambiarEstado != null) BotonSecundario("Reactivar ${t.nombre}", {
                    alcance.launch { cambiarEstado(t.id.toString(), cuerpoEstado("activo", "").getOrThrow(), "Reactivar ${t.nombre}") }
                })
            }
        }
    }
    omitida?.let { texto ->
        AlertDialog(
            onDismissRequest = { omitida = null },
            text = { Text(texto, style = MaterialTheme.typography.bodyLarge) },
            confirmButton = { TextButton({ omitida = null }) { Text("Entendido") } },
        )
    }
}
