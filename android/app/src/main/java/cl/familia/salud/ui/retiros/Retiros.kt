package cl.familia.salud.ui.retiros

import androidx.compose.material3.MaterialTheme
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
import cl.familia.salud.api.models.ItemRetiro
import cl.familia.salud.datos.local.DaoLocal
import cl.familia.salud.datos.local.Sincronizador
import cl.familia.salud.ui.BotonPrincipal
import cl.familia.salud.ui.BotonSecundario
import cl.familia.salud.ui.Campo
import cl.familia.salud.ui.Dato
import cl.familia.salud.ui.MensajeError
import cl.familia.salud.ui.Pantalla
import cl.familia.salud.ui.Subtitulo
import cl.familia.salud.ui.Tarjeta
import cl.familia.salud.ui.Titulo
import java.time.format.DateTimeFormatter
import kotlinx.coroutines.launch
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.put

private val DIA = DateTimeFormatter.ofPattern("EEEE d-MM", java.util.Locale.forLanguageTag("es-CL"))
val LUGARES = mapOf("cesfam" to "CESFAM", "hospital" to "Hospital", "farmacia_comunal" to "Farmacia comunal",
    "farmacia_privada" to "Farmacia", "punto_retiro" to "Punto de retiro", "despacho" to "Despacho a domicilio")

/** Cuerpo del resultado. En una entrega parcial cada cantidad debe estar entre 0 y lo esperado. */
fun cuerpoResultado(estado: String, items: List<ItemRetiro>, recibidos: Map<String, String>): Result<String> = runCatching {
    val cantidades = if (estado != "parcial") emptyList() else items.map { i ->
        val texto = recibidos[i.medicamentoId.toString()].orEmpty().trim().replace(',', '.')
        val valor = texto.toBigDecimalOrNull() ?: throw IllegalArgumentException("Indica cuánto se recibió de ${i.nombre}.")
        require(valor >= java.math.BigDecimal.ZERO && valor <= i.esperado.toBigDecimal()) {
            "De ${i.nombre} se puede recibir entre 0 y ${i.esperado.substringBefore(".")}."
        }
        buildJsonObject { put("medicamento_id", i.medicamentoId.toString()); put("cantidad", valor.toPlainString()) }
    }
    buildJsonObject { put("estado", estado); put("recibidos", JsonArray(cantidades)) }.toString()
}

@Composable
private fun Resultado(items: List<ItemRetiro>, enviar: (String) -> Unit) {
    var parcial by rememberSaveable { mutableStateOf(false) }
    val recibidos = remember { mutableStateMapOf<String, String>() }
    var error by rememberSaveable { mutableStateOf<String?>(null) }
    if (parcial) {
        items.forEach { i ->
            Campo(recibidos[i.medicamentoId.toString()].orEmpty(), { recibidos[i.medicamentoId.toString()] = it },
                "Recibido de ${i.nombre}", "De ${i.esperado.substringBefore(".")}", KeyboardType.Number)
        }
        MensajeError(error)
        BotonPrincipal("Guardar entrega parcial", {
            cuerpoResultado("parcial", items, recibidos).onFailure { error = it.message }.onSuccess(enviar)
        })
        return
    }
    BotonPrincipal("Retiré todo", { enviar(cuerpoResultado("completo", items, emptyMap()).getOrThrow()) })
    BotonSecundario("Me entregaron una parte", { parcial = true })
    BotonSecundario("No había stock", { enviar(cuerpoResultado("sin_stock", items, emptyMap()).getOrThrow()) })
    BotonSecundario("No se pudo ir", { enviar(cuerpoResultado("no_realizado", items, emptyMap()).getOrThrow()) })
}

@Composable
fun PantallaRetiros(dao: DaoLocal, encolar: suspend (metodo: String, ruta: String, cuerpo: String, descripcion: String) -> Unit) {
    val locales by dao.retiros().collectAsState(emptyList())
    val integrantes by dao.integrantes().collectAsState(emptyList())
    val alcance = rememberCoroutineScope()
    var enviados by rememberSaveable { mutableStateOf(setOf<String>()) }
    Pantalla {
        Titulo("Retiros de medicamentos")
        val mios = locales.filter { it.encargado }.map(Sincronizador::retiroEncargado)
        if (mios.isNotEmpty()) Subtitulo("Me toca retirar")
        mios.filter { it.estado.value == "programado" && it.id.toString() !in enviados }.forEach { r ->
            Tarjeta {
                Text("${r.fecha.format(DIA).replaceFirstChar { it.uppercase() }} · ${LUGARES[r.lugar.value]}", style = MaterialTheme.typography.titleMedium)
                Text("Para ${r.integrante}" + (r.ventana?.let { ", de $it" } ?: ""))
                r.centro?.let { Dato("Lugar", listOfNotNull(it.nombre, it.direccion, it.telefono).joinToString(" · ")) }
                Dato("Medicamentos", r.medicamentos.joinToString { "${it.nombre} (${it.esperado.substringBefore(".")})" })
                r.llevar?.let { Dato("Llevar", it) }
                Resultado(r.medicamentos) { cuerpo ->
                    alcance.launch { encolar("POST", "/retiros/${r.id}/resultado", cuerpo, "Resultado del retiro"); enviados = enviados + r.id.toString() }
                }
            }
        }
        val familia = locales.filter { !it.encargado }.map(Sincronizador::retiro).sortedBy { it.fecha }
        if (familia.isNotEmpty()) Subtitulo("De la familia")
        if (mios.isEmpty() && familia.isEmpty()) Text("No hay retiros registrados.")
        familia.forEach { r ->
            val nombre = integrantes.firstOrNull { it.id == r.integranteId.toString() }?.nombre.orEmpty()
            Tarjeta {
                Text("${r.fecha.format(DIA).replaceFirstChar { it.uppercase() }} · ${LUGARES[r.lugar.value]} · $nombre", style = MaterialTheme.typography.titleMedium)
                Text("Encargado: ${r.encargado ?: "sin asignar"}")
                r.pendientes.forEach { p ->
                    Text("Pendiente: ${p.cantidad.substringBefore(".")} de ${p.nombre}" +
                        (p.diasStockEnCasa?.let { ". En casa alcanza para unos $it días" } ?: ""), color = MaterialTheme.colorScheme.error)
                }
                r.contactos.forEach { c -> Dato(c.nombre, listOfNotNull(c.telefono, c.descripcion).joinToString(" · ")) }
                if (r.estado.value == "programado" && r.id.toString() !in enviados) Resultado(r.items) { cuerpo ->
                    alcance.launch {
                        encolar("POST", "/integrantes/${r.integranteId}/retiros/${r.id}/resultado", cuerpo, "Resultado del retiro")
                        enviados = enviados + r.id.toString()
                    }
                } else if (r.id.toString() in enviados) Text("Resultado guardado; se enviará al conectarse.")
            }
        }
        TelefonosUtiles(dao)
    }
}

/** Catálogo de teléfonos útiles, guardado en el teléfono; cada uno con su fuente y fecha de revisión. */
@Composable
fun TelefonosUtiles(dao: DaoLocal) {
    val contexto = androidx.compose.ui.platform.LocalContext.current
    val contactos by androidx.compose.runtime.produceState(emptyList<cl.familia.salud.api.models.Contacto>()) {
        value = dao.meta(Sincronizador.CONTACTOS)?.let {
            cl.familia.salud.api.infrastructure.Serializer.kotlinxSerializationJson.decodeFromString<List<cl.familia.salud.api.models.Contacto>>(it)
        }.orEmpty()
    }
    if (contactos.isEmpty()) return
    Subtitulo("Teléfonos útiles")
    contactos.forEach { c ->
        Tarjeta {
            Text(c.nombre, style = MaterialTheme.typography.titleMedium)
            c.descripcion?.let { Text(it) }
            Text("Revisado el ${c.revisado.format(DateTimeFormatter.ofPattern("dd-MM-yyyy"))}" +
                if (c.desactualizado) ". Puede estar desactualizado: confírmalo en su sitio oficial." else "",
                color = if (c.desactualizado) MaterialTheme.colorScheme.error else MaterialTheme.colorScheme.onSurfaceVariant)
            c.telefono?.let { t -> BotonSecundario("Llamar al $t", { contexto.startActivity(cl.familia.salud.ui.emergencia.intentMarcar(t)) }) }
        }
    }
}
