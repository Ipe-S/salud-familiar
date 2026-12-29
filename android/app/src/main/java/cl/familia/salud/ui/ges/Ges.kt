package cl.familia.salud.ui.ges

import android.content.Intent
import android.net.Uri
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.produceState
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.platform.LocalContext
import cl.familia.salud.api.models.CasoGes
import cl.familia.salud.api.models.Catalogo
import cl.familia.salud.api.models.EtapaNueva
import cl.familia.salud.datos.Resultado
import cl.familia.salud.ui.BotonPrincipal
import cl.familia.salud.ui.BotonSecundario
import cl.familia.salud.ui.BotonVolver
import cl.familia.salud.ui.Campo
import cl.familia.salud.ui.Dato
import cl.familia.salud.ui.MensajeError
import cl.familia.salud.ui.Opcion
import cl.familia.salud.ui.Pantalla
import cl.familia.salud.ui.Subtitulo
import cl.familia.salud.ui.Tarjeta
import cl.familia.salud.ui.Titulo
import java.time.LocalDate
import java.time.format.DateTimeFormatter
import kotlinx.coroutines.launch

private val DIA = DateTimeFormatter.ofPattern("d-M-yyyy")
val ETAPAS = listOf("sospecha" to "Sospecha", "confirmacion" to "Confirmación diagnóstica", "diagnostico" to "Diagnóstico",
    "tratamiento" to "Tratamiento", "seguimiento" to "Seguimiento", "otra" to "Otra")

fun textoEtapa(clave: String) = ETAPAS.firstOrNull { it.first == clave }?.second ?: clave

/** Solo valida lo que la persona escribió: la fecha límite nunca se calcula y siempre lleva su origen. */
fun armarEtapa(tipo: String, fecha: String, origen: String, descripcion: String): Result<EtapaNueva> = runCatching {
    val dia = fecha.trim().takeIf { it.isNotEmpty() }?.let {
        runCatching { LocalDate.parse(it, DIA) }.getOrNull() ?: throw IllegalArgumentException("Escribe la fecha como día-mes-año.")
    }
    require(dia == null || origen.isNotBlank()) { "Indica de dónde sale la fecha límite, por ejemplo «constancia GES del 10-1-2027»." }
    EtapaNueva(EtapaNueva.Tipo.valueOf(tipo), descripcion.trim().ifEmpty { null }, dia, origen.trim().ifEmpty { null })
}

@Composable
fun PantallaCasosGes(
    cargar: suspend () -> Resultado<List<CasoGes>>,
    nombre: String,
    puedeGestionar: Boolean,
    nuevo: () -> Unit,
    agregarEtapa: suspend (CasoGes, EtapaNueva) -> Resultado<*>,
    marcarCumplida: suspend (CasoGes, String) -> Resultado<*>,
    volver: () -> Unit,
) {
    val contexto = LocalContext.current
    val alcance = rememberCoroutineScope()
    var version by rememberSaveable { mutableStateOf(0) }
    var error by rememberSaveable { mutableStateOf<String?>(null) }
    val casos by produceState<Resultado<List<CasoGes>>?>(null, version) { value = cargar() }
    Pantalla {
        BotonVolver(volver)
        Titulo("Casos GES de $nombre")
        if (puedeGestionar) BotonPrincipal("Registrar un caso GES", nuevo)
        MensajeError(error)
        when (val r = casos) {
            null -> Text("Cargando…")
            is Resultado.Error -> MensajeError(r.mensaje)
            is Resultado.Ok -> {
                if (r.valor.isEmpty()) Text("No hay casos GES registrados.")
                r.valor.forEach { c ->
                    Tarjeta {
                        Text("${c.problema.numero}. ${c.problema.nombre}", style = MaterialTheme.typography.titleMedium)
                        Text(c.advertencia, color = MaterialTheme.colorScheme.onSurfaceVariant)
                        c.aseguradora?.let { Dato("Asegurador", it) }
                        c.prestador?.let { Dato("Prestador", it) }
                        if (c.sinConstancia) Text("Falta adjuntar la constancia GES (dato pendiente).", color = MaterialTheme.colorScheme.error)
                        c.etapas.forEach { e ->
                            Dato(textoEtapa(e.tipo.value), when {
                                e.cumplida != null -> "Cumplida el ${e.cumplida!!.format(DIA)}"
                                e.fechaLimite != null -> "Fecha límite ${e.fechaLimite!!.format(DIA)}, según ${e.origenFecha}"
                                else -> "Sin fecha límite registrada"
                            })
                            if (puedeGestionar && e.cumplida == null) BotonSecundario("Marcar ${textoEtapa(e.tipo.value).lowercase()} como cumplida", {
                                alcance.launch { (marcarCumplida(c, e.id.toString()) as? Resultado.Error)?.let { error = it.mensaje }; version++ }
                            })
                        }
                        if (puedeGestionar) FormularioEtapa { etapa ->
                            alcance.launch { (agregarEtapa(c, etapa) as? Resultado.Error)?.let { error = it.mensaje }; version++ }
                        }
                        BotonSecundario("Ver la ficha oficial del problema", {
                            contexto.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(c.problema.enlace)))
                        })
                    }
                }
            }
        }
    }
}

@Composable
private fun FormularioEtapa(agregar: (EtapaNueva) -> Unit) {
    var abierto by rememberSaveable { mutableStateOf(false) }
    var tipo by rememberSaveable { mutableStateOf("tratamiento") }
    var fecha by rememberSaveable { mutableStateOf("") }
    var origen by rememberSaveable { mutableStateOf("") }
    var error by rememberSaveable { mutableStateOf<String?>(null) }
    if (!abierto) {
        BotonSecundario("Agregar etapa o fecha límite", { abierto = true })
        return
    }
    Subtitulo("Nueva etapa")
    ETAPAS.forEach { (clave, texto) -> Opcion(texto, tipo == clave) { tipo = clave } }
    Campo(fecha, { fecha = it }, "Fecha límite (opcional)", "Día-mes-año, tal como aparece en tu documentación")
    Campo(origen, { origen = it }, "¿De dónde sale la fecha?", "Por ejemplo: constancia GES del 10-1-2027", ultimo = true)
    MensajeError(error)
    BotonPrincipal("Guardar etapa", {
        armarEtapa(tipo, fecha, origen, "").onSuccess { agregar(it); abierto = false; fecha = ""; origen = "" }.onFailure { error = it.message }
    })
}

@Composable
fun PantallaNuevoCasoGes(
    catalogo: suspend () -> Resultado<Catalogo>,
    crear: suspend (Int, String?, String?) -> Resultado<*>,
    volver: () -> Unit,
) {
    val alcance = rememberCoroutineScope()
    var buscar by rememberSaveable { mutableStateOf("") }
    var elegido by rememberSaveable { mutableStateOf<Int?>(null) }
    var aseguradora by rememberSaveable { mutableStateOf("") }
    var prestador by rememberSaveable { mutableStateOf("") }
    var error by rememberSaveable { mutableStateOf<String?>(null) }
    val datos by produceState<Resultado<Catalogo>?>(null) { value = catalogo() }
    Pantalla {
        BotonVolver(volver)
        Titulo("Registrar un caso GES")
        Text("Busca el problema de salud tal como aparece en tu constancia GES.")
        Campo(buscar, { buscar = it }, "Buscar en el catálogo", "Por ejemplo: diabetes")
        when (val r = datos) {
            null -> Text("Cargando el catálogo…")
            is Resultado.Error -> MensajeError(r.mensaje)
            is Resultado.Ok -> {
                Text("${r.valor.decreto}. Fuente: ${r.valor.fuente}", color = MaterialTheme.colorScheme.onSurfaceVariant)
                val termino = buscar.trim().lowercase()
                r.valor.problemas.filter { termino.length >= 3 && termino in it.nombre.lowercase() || it.numero == elegido }.take(15).forEach { p ->
                    Opcion("${p.numero}. ${p.nombre}", elegido == p.numero) { elegido = p.numero }
                }
            }
        }
        Campo(aseguradora, { aseguradora = it }, "Asegurador", "Fonasa o el nombre de tu Isapre")
        Campo(prestador, { prestador = it }, "Prestador (opcional)", "Centro donde te atienden", ultimo = true)
        MensajeError(error)
        BotonPrincipal("Registrar", {
            val numero = elegido
            if (numero == null) error = "Elige el problema de salud." else alcance.launch {
                when (val res = crear(numero, aseguradora.trim().ifEmpty { null }, prestador.trim().ifEmpty { null })) {
                    is Resultado.Ok -> volver()
                    is Resultado.Error -> error = res.mensaje
                }
            }
        })
    }
}
