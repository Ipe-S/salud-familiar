package cl.familia.salud.ui.agenda

import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import cl.familia.salud.api.models.Atencion
import cl.familia.salud.datos.local.AtencionLocal
import cl.familia.salud.datos.local.DaoLocal
import cl.familia.salud.datos.local.IntegranteLocal
import cl.familia.salud.datos.local.Sincronizador
import cl.familia.salud.ui.BotonPrincipal
import cl.familia.salud.ui.BotonSecundario
import cl.familia.salud.ui.BotonVolver
import cl.familia.salud.ui.Dato
import cl.familia.salud.ui.MensajeError
import cl.familia.salud.ui.Opcion
import cl.familia.salud.ui.Pantalla
import cl.familia.salud.ui.Subtitulo
import cl.familia.salud.ui.Tarjeta
import cl.familia.salud.ui.Etiqueta
import cl.familia.salud.ui.Tono
import androidx.compose.ui.unit.dp
import cl.familia.salud.ui.Titulo
import java.time.Instant
import java.time.ZoneId
import java.time.format.DateTimeFormatter
import java.time.temporal.ChronoUnit
import kotlinx.coroutines.launch

private val FECHA = DateTimeFormatter.ofPattern("EEEE d 'de' MMMM, HH:mm", java.util.Locale.forLanguageTag("es-CL"))
private val DIA_HORA = DateTimeFormatter.ofPattern("dd-MM-yyyy HH:mm")
private val DIA = DateTimeFormatter.ofPattern("dd-MM-yyyy")

fun textoTipo(t: Atencion.Tipo): String = when (t) {
    Atencion.Tipo.control -> "Control"
    Atencion.Tipo.consulta -> "Consulta"
    Atencion.Tipo.terapia -> "Sesión de terapia"
    Atencion.Tipo.examen -> "Examen"
    Atencion.Tipo.procedimiento -> "Procedimiento"
    Atencion.Tipo.dental -> "Atención dental"
    Atencion.Tipo.vacuna -> "Vacuna"
    Atencion.Tipo.urgencia -> "Urgencia"
}

fun textoEstado(e: Atencion.Estado): String = when (e) {
    Atencion.Estado.por_agendar -> "Por agendar"
    Atencion.Estado.lista_espera -> "En lista de espera"
    Atencion.Estado.agendada -> "Agendada"
    Atencion.Estado.confirmada -> "Confirmada"
    Atencion.Estado.realizada -> "Realizada"
    Atencion.Estado.inasistencia -> "Inasistencia"
    Atencion.Estado.cancelada -> "Cancelada"
    Atencion.Estado.reprogramada -> "Reprogramada"
}

fun cuando(a: Atencion): String = a.fecha?.atZoneSameInstant(ZoneId.of(a.zonaHoraria))?.format(FECHA)
    ?.replaceFirstChar { it.uppercase() } ?: "Sin fecha"

/** Indicador de la última sincronización: sin conexión, la persona sabe qué tan recientes son los datos. */
fun textoUltimaSincronizacion(milis: Long?, ahora: Instant = Instant.now()): String {
    if (milis == null) return "Aún no hay datos sincronizados en este teléfono."
    val hace = ChronoUnit.MINUTES.between(Instant.ofEpochMilli(milis), ahora)
    val cuando = Instant.ofEpochMilli(milis).atZone(ZoneId.systemDefault()).format(DIA_HORA)
    return if (hace < 20) "Datos al día (sincronizado a las ${cuando.takeLast(5)})."
    else "Datos del $cuando. Conéctate a la red de la casa para actualizar."
}

@Composable
fun PantallaAgenda(
    dao: DaoLocal,
    sincronizar: suspend () -> String?,
    nueva: () -> Unit,
    abrir: (String) -> Unit,
    pendientes: () -> Unit,
    modifier: Modifier = Modifier,
) {
    val desde = remember { Instant.now().minus(1, ChronoUnit.DAYS).toEpochMilli() }
    val hasta = remember { Instant.now().plus(90, ChronoUnit.DAYS).toEpochMilli() }
    val atenciones by dao.agenda(desde, hasta).collectAsState(emptyList())
    val integrantes by dao.integrantes().collectAsState(emptyList())
    val envios by dao.envios().collectAsState(emptyList())
    var ultima by remember { mutableStateOf<Long?>(null) }
    var filtro by rememberSaveable { mutableStateOf<String?>(null) }
    var mensaje by remember { mutableStateOf<String?>(null) }
    val alcance = rememberCoroutineScope()
    androidx.compose.runtime.LaunchedEffect(envios.size) { ultima = dao.meta(Sincronizador.ULTIMA)?.toLongOrNull() }
    Pantalla(modifier) {
        Titulo("Agenda")
        Text(textoUltimaSincronizacion(ultima), color = MaterialTheme.colorScheme.onSurfaceVariant)
        if (envios.isNotEmpty()) {
            Tarjeta(pendientes, "Ver cambios sin enviar") {
                Text("${envios.size} cambio(s) sin enviar o por revisar", style = MaterialTheme.typography.titleMedium)
            }
        }
        BotonPrincipal("Registrar una hora", nueva)
        BotonSecundario("Sincronizar ahora", { alcance.launch { mensaje = sincronizar() } })
        MensajeError(mensaje)
        if (integrantes.size > 1) {
            Subtitulo("Mostrar")
            Opcion("Toda la familia", filtro == null) { filtro = null }
            integrantes.forEach { i -> Opcion(i.nombre, filtro == i.id) { filtro = i.id } }
        }
        val visibles = atenciones.filter { filtro == null || it.integranteId == filtro }.map(Sincronizador::atencion)
            .filter { it.estado != Atencion.Estado.cancelada }
        if (visibles.isEmpty()) Text("No hay atenciones en los próximos 90 días.")
        visibles.forEach { a -> TarjetaAtencion(a, nombre(integrantes, a)) { abrir(a.id.toString()) } }
        val sinFecha by dao.sinFecha().collectAsState(emptyList())
        val pendientes = sinFecha.filter { filtro == null || it.integranteId == filtro }.map(Sincronizador::atencion)
        if (pendientes.isNotEmpty()) {
            Subtitulo("Por agendar y en lista de espera")
            pendientes.forEach { a ->
                Tarjeta({ abrir(a.id.toString()) }, "Ver atención") {
                    Text("${textoTipo(a.tipo)} de ${nombre(integrantes, a)}" + (a.especialidad?.let { " · $it" } ?: ""), style = MaterialTheme.typography.titleMedium)
                    Text(textoEstado(a.estado) + (a.diasEnEspera?.let { ", $it días esperando" } ?: "") +
                        (a.sugerida?.let { ", pedir hora antes del ${it.format(DIA)}" } ?: ""))
                }
            }
        }
    }
}

private fun nombre(integrantes: List<IntegranteLocal>, a: Atencion) =
    integrantes.firstOrNull { it.id == a.integranteId.toString() }?.nombre ?: a.integrante

@Composable
fun TarjetaAtencion(a: Atencion, nombre: String, abrir: () -> Unit) {
    Tarjeta(abrir, "Ver atención") {
        Text(cuando(a), style = MaterialTheme.typography.titleMedium, color = MaterialTheme.colorScheme.primary)
        Text("${textoTipo(a.tipo)} de $nombre" + (a.especialidad?.let { " · $it" } ?: ""), style = MaterialTheme.typography.bodyLarge)
        androidx.compose.foundation.layout.Column(verticalArrangement = androidx.compose.foundation.layout.Arrangement.spacedBy(6.dp)) {
            Etiqueta(textoEstado(a.estado), if (a.estado == Atencion.Estado.confirmada) Tono.Bien else Tono.Neutro)
            if (a.requiereAcompanante && a.acompananteId == null) Etiqueta("Necesita acompañante", Tono.Atencion)
        }
        a.acompanante?.let { Text("Acompaña: $it") }
        a.preparacion?.let { Text("Preparación: $it") }
    }
}

@Composable
fun PantallaAtencion(
    local: AtencionLocal?,
    puedeGestionar: Boolean,
    accion: suspend (metodo: String, ruta: String, cuerpo: String?, descripcion: String) -> Unit,
    volver: () -> Unit,
    esTitular: Boolean = false,
    elegirAcompanante: (@Composable (Atencion) -> Unit)? = null,
) {
    val alcance = rememberCoroutineScope()
    var aviso by remember { mutableStateOf<String?>(null) }
    Pantalla {
        BotonVolver(volver)
        if (local == null) {
            Text("Esta atención ya no está disponible en este teléfono.")
            return@Pantalla
        }
        val a = Sincronizador.atencion(local)
        val base = "/integrantes/${a.integranteId}/atenciones/${a.id}"
        Titulo("${textoTipo(a.tipo)} de ${a.integrante}")
        Dato("Cuándo", cuando(a))
        Dato("Estado", textoEstado(a.estado))
        a.especialidad?.let { Dato("Especialidad", it) }
        a.profesional?.let { Dato("Profesional", it) }
        Dato("Modalidad", if (a.modalidad.value == "telemedicina") "Telemedicina" else "Presencial")
        a.preparacion?.let { Dato("Preparación", it) }
        a.llevar?.let { Dato("Llevar", it) }
        Dato("Acompañante", a.acompanante ?: if (a.requiereAcompanante) "Falta asignar" else "No requiere")
        a.diasEnEspera?.let { Dato("Días en espera", it.toString()) }
        BotonCalendario(a)
        MensajeError(aviso)
        fun enviar(metodo: String, ruta: String, cuerpo: String?, descripcion: String, listo: String) {
            alcance.launch { accion(metodo, ruta, cuerpo, descripcion); aviso = listo }
        }
        if (a.acompananteId == null && a.estado in ACTIVAS) {
            BotonSecundario("Me ofrezco para acompañar", {
                enviar("POST", "$base/acompanar", "{}", "Ofrecerse como acompañante", "Listo. Se enviará al servidor.")
            })
        }
        if (puedeGestionar && a.estado == Atencion.Estado.agendada || puedeGestionar && a.estado == Atencion.Estado.reprogramada) {
            BotonSecundario("Marcar como confirmada", {
                enviar("POST", "$base/estado", """{"estado":"confirmada"}""", "Confirmar atención", "Listo. Se enviará al servidor.")
            })
        }
        if (puedeGestionar) elegirAcompanante?.invoke(a)
        if (puedeGestionar) AccionesAtencion(a) { m, r, c, d -> enviar(m, r, c, d, "Listo. Se enviará al servidor.") }
        if (esTitular) {
            Text(if (a.privado) "Privada: solo la ves tú." else "La ven quienes tienen acceso a tu información.")
            BotonSecundario(if (a.privado) "Quitar la privacidad" else "Hacer privada", {
                enviar("PUT", "$base/privacidad", """{"privado":${!a.privado}}""", "Privacidad de la atención", "Listo. Se enviará al servidor.")
            })
        }
    }
}

private val ACTIVAS = setOf(Atencion.Estado.agendada, Atencion.Estado.confirmada, Atencion.Estado.reprogramada)
