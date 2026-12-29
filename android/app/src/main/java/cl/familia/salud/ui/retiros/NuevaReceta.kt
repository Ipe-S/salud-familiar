package cl.familia.salud.ui.retiros

import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateMapOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.text.input.KeyboardType
import cl.familia.salud.datos.Resultado
import cl.familia.salud.datos.local.DaoLocal
import cl.familia.salud.datos.local.Sincronizador
import cl.familia.salud.ui.BotonPrincipal
import cl.familia.salud.ui.BotonVolver
import cl.familia.salud.ui.Campo
import cl.familia.salud.ui.Casilla
import cl.familia.salud.ui.MensajeError
import cl.familia.salud.ui.Opcion
import cl.familia.salud.ui.Pantalla
import cl.familia.salud.ui.Subtitulo
import cl.familia.salud.ui.Titulo
import java.time.LocalDate
import java.time.format.DateTimeFormatter
import kotlinx.coroutines.launch
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.put

private val DIA = DateTimeFormatter.ofPattern("d-M-yyyy")
val TIPOS_RECETA = listOf("simple" to "Receta simple", "retenida" to "Receta retenida", "cheque" to "Receta cheque", "otra" to "Otra")

/** Receta con sus entregas; si se elige lugar, el servidor propone una fecha de retiro por mes. */
fun cuerpoReceta(tipo: String, emitida: String, vence: String, entregas: String, lugar: String?,
                 cantidades: Map<String, String>): Result<String> = runCatching {
    fun fecha(t: String, campo: String) = runCatching { LocalDate.parse(t.trim(), DIA) }.getOrNull()
        ?: throw IllegalArgumentException("Escribe $campo como día-mes-año.")
    val e = fecha(emitida, "la emisión")
    val v = fecha(vence, "el vencimiento")
    require(!v.isBefore(e)) { "El vencimiento no puede ser anterior a la emisión." }
    val n = entregas.trim().toIntOrNull()?.takeIf { it in 1..24 } ?: throw IllegalArgumentException("Las entregas van de 1 a 24.")
    val meds = cantidades.filterValues { it.isNotBlank() }.map { (id, q) ->
        val c = q.trim().replace(',', '.').toBigDecimalOrNull()?.takeIf { it > java.math.BigDecimal.ZERO }
            ?: throw IllegalArgumentException("Indica la cantidad por entrega de cada medicamento elegido.")
        buildJsonObject { put("medicamento_id", id); put("cantidad", c.toPlainString()) }
    }
    require(meds.isNotEmpty()) { "Elige al menos un medicamento de la receta." }
    buildJsonObject {
        put("tipo", tipo); put("emitida", e.toString()); put("vence", v.toString()); put("entregas", n)
        put("medicamentos", JsonArray(meds)); lugar?.let { put("lugar_retiro", it) }
    }.toString()
}

@Composable
fun PantallaNuevaReceta(dao: DaoLocal, integranteId: String, guardar: suspend (String) -> Resultado<*>, volver: () -> Unit) {
    val meds by dao.medicamentos(integranteId).collectAsState(emptyList())
    val alcance = rememberCoroutineScope()
    var tipo by rememberSaveable { mutableStateOf("simple") }
    var emitida by rememberSaveable { mutableStateOf(LocalDate.now().format(DIA)) }
    var vence by rememberSaveable { mutableStateOf(LocalDate.now().plusMonths(6).format(DIA)) }
    var entregas by rememberSaveable { mutableStateOf("6") }
    var lugar by rememberSaveable { mutableStateOf<String?>("cesfam") }
    val cantidades = remember { mutableStateMapOf<String, String>() }
    var error by rememberSaveable { mutableStateOf<String?>(null) }
    Pantalla {
        BotonVolver(volver)
        Titulo("Registrar una receta")
        if (meds.isEmpty()) Text("Primero registra los medicamentos de la receta.")
        Subtitulo("Medicamentos y cantidad por entrega")
        meds.map(Sincronizador::tratamiento).forEach { t ->
            val id = t.id.toString()
            Casilla(t.nombre + (t.presentacion?.let { " · $it" } ?: ""), id in cantidades) {
                if (it) cantidades[id] = "" else cantidades.remove(id)
            }
            if (id in cantidades) Campo(cantidades[id].orEmpty(), { cantidades[id] = it }, "Unidades por entrega de ${t.nombre}",
                tipo = KeyboardType.Number)
        }
        Subtitulo("Tipo")
        TIPOS_RECETA.forEach { (clave, texto) -> Opcion(texto, tipo == clave) { tipo = clave } }
        Campo(emitida, { emitida = it }, "Emitida", "Día-mes-año")
        Campo(vence, { vence = it }, "Vence", "Día-mes-año")
        Campo(entregas, { entregas = it }, "Cantidad de entregas", "Por ejemplo 6 (una por mes)", KeyboardType.Number, ultimo = true)
        Subtitulo("Dónde se retira")
        LUGARES.forEach { (clave, texto) -> Opcion(texto, lugar == clave) { lugar = clave } }
        Opcion("No programar retiros por ahora", lugar == null) { lugar = null }
        MensajeError(error)
        BotonPrincipal("Guardar", {
            cuerpoReceta(tipo, emitida, vence, entregas, lugar, cantidades).onFailure { error = it.message }.onSuccess { cuerpo ->
                alcance.launch {
                    when (val r = guardar(cuerpo)) {
                        is Resultado.Ok -> volver()
                        is Resultado.Error -> error = r.mensaje
                    }
                }
            }
        })
    }
}
