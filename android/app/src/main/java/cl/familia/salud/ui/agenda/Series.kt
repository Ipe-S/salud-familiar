package cl.familia.salud.ui.agenda

import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.produceState
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.text.input.KeyboardType
import cl.familia.salud.api.models.Serie
import cl.familia.salud.api.models.SerieNueva
import cl.familia.salud.datos.Resultado
import cl.familia.salud.ui.BotonPrincipal
import cl.familia.salud.ui.BotonVolver
import cl.familia.salud.ui.Campo
import cl.familia.salud.ui.MensajeError
import cl.familia.salud.ui.Opcion
import cl.familia.salud.ui.Pantalla
import cl.familia.salud.ui.Subtitulo
import cl.familia.salud.ui.Tarjeta
import cl.familia.salud.ui.Titulo
import kotlinx.coroutines.launch

val TIPOS_SERIE = listOf("kinesiologia" to "Kinesiología", "fonoaudiologia" to "Fonoaudiología",
    "terapia_ocupacional" to "Terapia ocupacional", "psicologia" to "Psicología", "otra" to "Otra")

fun textoSerie(s: Serie) = "${TIPOS_SERIE.first { it.first == s.tipo.value }.second}: ${s.realizadas} de ${s.sesiones} sesiones"

@Composable
fun PantallaSeries(
    nombre: String,
    puedeGestionar: Boolean,
    cargar: suspend () -> Resultado<List<Serie>>,
    crear: suspend (SerieNueva) -> Resultado<*>,
    volver: () -> Unit,
) {
    val alcance = rememberCoroutineScope()
    var version by rememberSaveable { mutableStateOf(0) }
    var tipo by rememberSaveable { mutableStateOf("kinesiologia") }
    var sesiones by rememberSaveable { mutableStateOf("10") }
    var error by rememberSaveable { mutableStateOf<String?>(null) }
    val lista by produceState<Resultado<List<Serie>>?>(null, version) { value = cargar() }
    Pantalla {
        BotonVolver(volver)
        Titulo("Terapias de $nombre")
        when (val r = lista) {
            null -> Text("Cargando…")
            is Resultado.Error -> MensajeError(r.mensaje)
            is Resultado.Ok -> {
                if (r.valor.isEmpty()) Text("No hay series de terapia.")
                r.valor.forEach { s ->
                    Tarjeta {
                        Text(textoSerie(s), style = MaterialTheme.typography.titleMedium)
                        Text(if (s.pendientes > 0) "Faltan ${s.pendientes}." else "Serie completa.")
                        s.notas?.let { Text(it) }
                    }
                }
            }
        }
        if (!puedeGestionar) return@Pantalla
        Subtitulo("Nueva serie")
        TIPOS_SERIE.forEach { (clave, texto) -> Opcion(texto, tipo == clave) { tipo = clave } }
        Campo(sesiones, { sesiones = it }, "Sesiones indicadas", "Por ejemplo 10", KeyboardType.Number, ultimo = true)
        MensajeError(error)
        BotonPrincipal("Crear serie", {
            val n = sesiones.trim().toIntOrNull()?.takeIf { it in 1..200 }
            if (n == null) error = "Las sesiones van de 1 a 200." else alcance.launch {
                when (val res = crear(SerieNueva(SerieNueva.Tipo.entries.first { it.value == tipo }, n))) {
                    is Resultado.Ok -> { version++; error = null }
                    is Resultado.Error -> error = res.mensaje
                }
            }
        })
    }
}
