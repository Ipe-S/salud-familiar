package cl.familia.salud.ui.agenda

import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.heightIn
import androidx.compose.material3.Checkbox
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import cl.familia.salud.api.models.Atencion
import cl.familia.salud.datos.local.IntegranteLocal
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
import java.time.LocalTime
import java.time.ZoneId
import java.time.format.DateTimeFormatter
import kotlinx.coroutines.launch
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.put

private val DIA = DateTimeFormatter.ofPattern("d-M-yyyy")

/** Plazos de recordatorio por defecto (spec notifications), en minutos antes de la hora. */
val RECORDATORIOS = listOf(7 * 24 * 60 to "7 días antes", 24 * 60 to "1 día antes", 3 * 60 to "3 horas antes")

data class AtencionNuevaLocal(val integranteId: String, val cuerpo: String, val resumen: String)

/** Arma la solicitud; devuelve un mensaje de error si falta algo. Separado para poder probarlo. */
fun armarAtencion(
    integrante: IntegranteLocal?, tipo: Atencion.Tipo?, fecha: String, hora: String, especialidad: String,
    preparacion: String, llevar: String, acompanante: Boolean, zona: ZoneId = ZoneId.systemDefault(), serie: String? = null,
    recordatorios: Set<Int> = RECORDATORIOS.map { it.first }.toSet(),
): Result<AtencionNuevaLocal> = runCatching {
    requireNotNull(integrante) { "Elige para quién es la hora." }
    requireNotNull(tipo) { "Elige el tipo de atención." }
    val dia = runCatching { LocalDate.parse(fecha.trim(), DIA) }.getOrNull()
        ?: throw IllegalArgumentException("Escribe la fecha como día-mes-año, por ejemplo 15-3-2027.")
    val momento = if (hora.isBlank()) null else runCatching { LocalTime.parse(hora.trim().padStart(5, '0')) }.getOrNull()
        ?: throw IllegalArgumentException("Escribe la hora como 08:30.")
    val cuerpo = buildJsonObject {
        put("tipo", tipo.value)
        momento?.let { put("fecha", dia.atTime(it).atZone(zona).toOffsetDateTime().toString()) }
        if (momento == null) put("sugerida", dia.toString())
        put("zona_horaria", zona.id)
        especialidad.trim().takeIf { it.isNotEmpty() }?.let { put("especialidad", it) }
        preparacion.trim().takeIf { it.isNotEmpty() }?.let { put("preparacion", it) }
        llevar.trim().takeIf { it.isNotEmpty() }?.let { put("llevar", it) }
        put("requiere_acompanante", acompanante)
        if (tipo == Atencion.Tipo.terapia) serie?.let { put("serie_id", it) }
        if (recordatorios != RECORDATORIOS.map { it.first }.toSet()) {
            put("recordatorios_minutos", kotlinx.serialization.json.JsonArray(recordatorios.sortedDescending().map { kotlinx.serialization.json.JsonPrimitive(it) }))
        }
    }
    AtencionNuevaLocal(integrante.id, cuerpo.toString(),
        "${textoTipo(tipo)} de ${integrante.nombre}, ${dia.format(DIA)}" + (momento?.let { " a las $it" } ?: ""))
}

@Composable
fun PantallaNuevaAtencion(
    integrantes: List<IntegranteLocal>,
    guardar: suspend (AtencionNuevaLocal) -> Unit,
    volver: () -> Unit,
    series: suspend (integrante: String) -> List<Pair<String, String>> = { emptyList() },
) {
    val gestionables = integrantes.filter { it.acceso == "gestionar" }
    var integrante by rememberSaveable { mutableStateOf(gestionables.singleOrNull()?.id) }
    var tipo by rememberSaveable { mutableStateOf<Atencion.Tipo?>(Atencion.Tipo.control) }
    var fecha by rememberSaveable { mutableStateOf("") }
    var hora by rememberSaveable { mutableStateOf("") }
    var especialidad by rememberSaveable { mutableStateOf("") }
    var preparacion by rememberSaveable { mutableStateOf("") }
    var llevar by rememberSaveable { mutableStateOf("") }
    var acompanante by rememberSaveable { mutableStateOf(false) }
    var serie by rememberSaveable { mutableStateOf<String?>(null) }
    var recordatorios by rememberSaveable { mutableStateOf(RECORDATORIOS.map { it.first }.toSet()) }
    val opcionesSerie by androidx.compose.runtime.produceState(emptyList<Pair<String, String>>(), integrante, tipo) {
        value = if (tipo == Atencion.Tipo.terapia) integrante?.let { series(it) }.orEmpty() else emptyList()
    }
    var error by rememberSaveable { mutableStateOf<String?>(null) }
    val alcance = rememberCoroutineScope()
    Pantalla {
        BotonVolver(volver)
        Titulo("Registrar una hora")
        if (gestionables.isEmpty()) {
            Text("No tienes permiso para registrar horas de ningún integrante.")
            return@Pantalla
        }
        Subtitulo("¿Para quién?")
        gestionables.forEach { i -> Opcion(i.nombre, integrante == i.id) { integrante = i.id } }
        Subtitulo("Tipo")
        Atencion.Tipo.entries.forEach { t -> Opcion(textoTipo(t), tipo == t) { tipo = t } }
        if (opcionesSerie.isNotEmpty()) {
            Subtitulo("¿Es parte de una serie de terapia?")
            Opcion("No", serie == null) { serie = null }
            opcionesSerie.forEach { (id, texto) -> Opcion(texto, serie == id) { serie = id } }
        }
        Campo(fecha, { fecha = it }, "Fecha", "Día-mes-año, por ejemplo 15-3-2027", KeyboardType.Number)
        Campo(hora, { hora = it }, "Hora", "Por ejemplo 08:30. Déjala vacía si aún no hay hora", KeyboardType.Number)
        Campo(especialidad, { especialidad = it }, "Especialidad o lugar (opcional)")
        Campo(preparacion, { preparacion = it }, "Preparación (opcional)", "Por ejemplo: ayuno desde las 22:00")
        Campo(llevar, { llevar = it }, "Qué llevar (opcional)", ultimo = true)
        Casilla("Necesita acompañante", acompanante) { acompanante = it }
        if (hora.isNotBlank()) {
            Subtitulo("Recordarme")
            RECORDATORIOS.forEach { (minutos, texto) ->
                Casilla(texto, minutos in recordatorios) { recordatorios = if (it) recordatorios + minutos else recordatorios - minutos }
            }
        }
        MensajeError(error)
        BotonPrincipal("Guardar", {
            armarAtencion(gestionables.firstOrNull { it.id == integrante }, tipo, fecha, hora, especialidad, preparacion,
                llevar, acompanante, serie = serie, recordatorios = recordatorios)
                .onSuccess { alcance.launch { guardar(it); volver() } }
                .onFailure { error = it.message }
        })
    }
}
