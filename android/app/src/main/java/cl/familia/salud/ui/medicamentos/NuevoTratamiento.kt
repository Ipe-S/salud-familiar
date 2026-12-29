package cl.familia.salud.ui.medicamentos

import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.heightIn
import androidx.compose.material3.Checkbox
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import cl.familia.salud.alarmas.Push
import cl.familia.salud.api.models.Horario
import cl.familia.salud.api.models.TratamientoDatos
import cl.familia.salud.datos.Resultado
import cl.familia.salud.ui.BotonPrincipal
import cl.familia.salud.ui.BotonSecundario
import cl.familia.salud.ui.BotonVolver
import cl.familia.salud.ui.Campo
import cl.familia.salud.ui.Casilla
import cl.familia.salud.ui.MensajeError
import cl.familia.salud.ui.Pantalla
import cl.familia.salud.ui.Tarjeta
import cl.familia.salud.ui.Titulo
import java.time.LocalDate
import java.time.format.DateTimeFormatter
import kotlinx.coroutines.launch

private val DIA = DateTimeFormatter.ofPattern("d-M-yyyy")

/** Arma el tratamiento tal como lo indica la receta. No completa ni sugiere dosis. */
fun armarTratamiento(
    nombre: String, presentacion: String, dosis: String, horas: String, inicio: String, termino: String,
    indicaciones: String, permanente: Boolean, critico: Boolean, segunNecesidad: Boolean,
): Result<TratamientoDatos> = runCatching {
    require(nombre.isNotBlank()) { "Escribe el nombre del medicamento." }
    require(dosis.isNotBlank()) { "Escribe la dosis tal como aparece en la receta." }
    fun fecha(texto: String, campo: String) = runCatching { LocalDate.parse(texto.trim(), DIA) }.getOrNull()
        ?: throw IllegalArgumentException("Escribe $campo como día-mes-año, por ejemplo 1-3-2027.")
    val lista = horas.split(',', ' ', ';').map { it.trim() }.filter { it.isNotEmpty() }.map { it.padStart(5, '0') }
    require(segunNecesidad || lista.isNotEmpty()) { "Escribe las horas de toma, por ejemplo 08:00, 20:00." }
    require(lista.all { Regex("""^([01]\d|2[0-3]):[0-5]\d$""").matches(it) }) { "Escribe cada hora como 08:00." }
    TratamientoDatos(
        nombre = nombre.trim(), dosis = dosis.trim(),
        horario = if (segunNecesidad) Horario(Horario.Tipo.segun_necesidad) else Horario(Horario.Tipo.horas, horas = lista),
        inicio = fecha(inicio, "el inicio"), presentacion = presentacion.trim().ifEmpty { null },
        termino = termino.trim().ifEmpty { null }?.let { fecha(it, "el término") },
        indicaciones = indicaciones.trim().ifEmpty { null }, permanente = permanente, critico = critico,
    )
}

@Composable
fun PantallaNuevoTratamiento(
    nombreIntegrante: String,
    resumir: suspend (TratamientoDatos) -> Resultado<String>,
    guardar: suspend (TratamientoDatos) -> Resultado<*>,
    volver: () -> Unit,
) {
    var nombre by rememberSaveable { mutableStateOf("") }
    var presentacion by rememberSaveable { mutableStateOf("") }
    var dosis by rememberSaveable { mutableStateOf("") }
    var horas by rememberSaveable { mutableStateOf("") }
    var inicio by rememberSaveable { mutableStateOf(LocalDate.now().format(DIA)) }
    var termino by rememberSaveable { mutableStateOf("") }
    var indicaciones by rememberSaveable { mutableStateOf("") }
    var permanente by rememberSaveable { mutableStateOf(false) }
    var critico by rememberSaveable { mutableStateOf(false) }
    var segunNecesidad by rememberSaveable { mutableStateOf(false) }
    var resumen by rememberSaveable { mutableStateOf<String?>(null) }
    var error by rememberSaveable { mutableStateOf<String?>(null) }
    val alcance = rememberCoroutineScope()
    fun datos() = armarTratamiento(nombre, presentacion, dosis, horas, inicio, termino, indicaciones, permanente, critico, segunNecesidad)
    Pantalla {
        BotonVolver(volver)
        Titulo("Nuevo tratamiento de $nombreIntegrante")
        Text("Copia los datos tal como aparecen en la receta.")
        Campo(nombre, { nombre = it; resumen = null }, "Medicamento")
        Campo(presentacion, { presentacion = it; resumen = null }, "Presentación (opcional)", "Por ejemplo: comprimido 50 mg")
        Campo(dosis, { dosis = it; resumen = null }, "Dosis indicada en la receta", "Por ejemplo: 1 comprimido")
        Casilla("Según necesidad (sin horario fijo)", segunNecesidad) { segunNecesidad = it; resumen = null }
        if (!segunNecesidad) Campo(horas, { horas = it; resumen = null }, "Horas de toma", "Por ejemplo: 08:00, 20:00")
        Campo(inicio, { inicio = it; resumen = null }, "Desde", "Día-mes-año")
        Campo(termino, { termino = it; resumen = null }, "Hasta (opcional)", "Déjalo vacío si no tiene término")
        Campo(indicaciones, { indicaciones = it; resumen = null }, "Indicaciones de la receta (opcional)", ultimo = true)
        Casilla("Uso permanente", permanente) { permanente = it; resumen = null }
        Casilla("Avisar a los cuidadores si una toma queda sin confirmación", critico) { critico = it; resumen = null }
        if (critico && !Push.configurado()) Text(TextosMedicamentos.SIN_PUSH, color = MaterialTheme.colorScheme.error)
        MensajeError(error)
        val r = resumen
        if (r == null) {
            BotonPrincipal("Revisar el resumen", {
                datos().onFailure { error = it.message }.onSuccess { d ->
                    alcance.launch {
                        when (val res = resumir(d)) {
                            is Resultado.Ok -> { resumen = res.valor; error = null }
                            is Resultado.Error -> error = res.mensaje
                        }
                    }
                }
            })
        } else {
            Tarjeta {
                Text("Resumen", style = MaterialTheme.typography.titleMedium)
                Text(r, style = MaterialTheme.typography.bodyLarge)
                Text(TextosMedicamentos.REVISAR)
            }
            BotonPrincipal("Confirmar y guardar", {
                datos().onSuccess { d ->
                    alcance.launch {
                        when (val res = guardar(d)) {
                            is Resultado.Ok -> volver()
                            is Resultado.Error -> error = res.mensaje
                        }
                    }
                }
            })
            BotonSecundario("Corregir", { resumen = null })
        }
    }
}
