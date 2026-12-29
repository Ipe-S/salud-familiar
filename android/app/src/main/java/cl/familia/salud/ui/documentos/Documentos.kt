package cl.familia.salud.ui.documentos

import android.app.Activity
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.IntentSenderRequest
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.Image
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.produceState
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import cl.familia.salud.api.models.Documento
import cl.familia.salud.datos.Archivos
import cl.familia.salud.datos.PaginaNueva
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
import com.google.mlkit.vision.documentscanner.GmsDocumentScannerOptions
import com.google.mlkit.vision.documentscanner.GmsDocumentScanning
import com.google.mlkit.vision.documentscanner.GmsDocumentScanningResult
import java.time.LocalDate
import java.time.format.DateTimeFormatter
import kotlinx.coroutines.launch

val TIPOS_DOCUMENTO = listOf(
    "receta" to "Receta", "orden" to "Orden médica", "interconsulta" to "Interconsulta", "resultado" to "Resultado",
    "informe" to "Informe", "epicrisis" to "Epicrisis", "bono" to "Bono o reembolso", "licencia" to "Licencia médica",
    "constancia_ges" to "Constancia GES", "consentimiento" to "Consentimiento", "vacuna" to "Vacuna", "otro" to "Otro",
)
private val DIA = DateTimeFormatter.ofPattern("d-M-yyyy")

fun textoTipoDocumento(tipo: String) = TIPOS_DOCUMENTO.firstOrNull { it.first == tipo }?.second ?: tipo

@Composable
fun PantallaDocumentos(
    buscar: suspend (String?) -> Resultado<List<Documento>>,
    nombre: String,
    agregar: (() -> Unit)?,
    abrir: (Documento) -> Unit,
    volver: () -> Unit,
    papelera: (() -> Unit)? = null,
) {
    var texto by rememberSaveable { mutableStateOf("") }
    var consulta by rememberSaveable { mutableStateOf<String?>(null) }
    val resultado by produceState<Resultado<List<Documento>>?>(null, consulta) { value = buscar(consulta) }
    Pantalla {
        BotonVolver(volver)
        Titulo("Documentos de $nombre")
        agregar?.let { BotonPrincipal("Agregar un documento", it) }
        papelera?.let { BotonSecundario("Ver la papelera", it) }
        Campo(texto, { texto = it }, "Buscar", "Por título o por el texto del documento", ultimo = true)
        BotonSecundario("Buscar", { consulta = texto.trim().ifEmpty { null } })
        when (val r = resultado) {
            null -> Text("Buscando…")
            is Resultado.Error -> MensajeError(r.mensaje)
            is Resultado.Ok -> {
                if (r.valor.isEmpty()) Text("No hay documentos" + (consulta?.let { " que coincidan con «$it»" } ?: "") + ".")
                r.valor.forEach { d ->
                    Tarjeta({ abrir(d) }, "Abrir documento") {
                        Text(d.titulo, style = MaterialTheme.typography.titleMedium)
                        Text(textoTipoDocumento(d.tipo.value) + (d.fecha?.let { " · ${it.format(DIA)}" } ?: ""))
                        Text("${d.paginas.size} página(s)", color = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                }
            }
        }
    }
}

@Composable
fun PantallaNuevoDocumento(archivos: Archivos, integranteId: String, listo: () -> Unit, volver: () -> Unit) {
    val contexto = LocalContext.current
    val alcance = rememberCoroutineScope()
    var paginas by remember { mutableStateOf<List<PaginaNueva>>(emptyList()) }
    var tipo by rememberSaveable { mutableStateOf("orden") }
    var titulo by rememberSaveable { mutableStateOf("") }
    var fecha by rememberSaveable { mutableStateOf(LocalDate.now().format(DIA)) }
    var error by rememberSaveable { mutableStateOf<String?>(null) }
    var enviando by rememberSaveable { mutableStateOf(false) }
    val escaner = rememberLauncherForActivityResult(ActivityResultContracts.StartIntentSenderForResult()) { r ->
        val uris = GmsDocumentScanningResult.fromActivityResultIntent(r.data)?.pages?.map { it.imageUri }.orEmpty()
        paginas = uris.map { PaginaNueva(comprimir(contexto, it), "image/jpeg") }
    }
    val pdf = rememberLauncherForActivityResult(ActivityResultContracts.OpenDocument()) { uri ->
        uri?.let { paginas = listOf(PaginaNueva(contexto.contentResolver.openInputStream(it)!!.use { s -> s.readBytes() }, "application/pdf")) }
    }
    Pantalla {
        BotonVolver(volver)
        Titulo("Agregar un documento")
        Text("Las páginas se procesan en este teléfono y se guardan cifradas en el servidor de la casa.")
        BotonPrincipal("Escanear páginas con la cámara", {
            val opciones = GmsDocumentScannerOptions.Builder().setGalleryImportAllowed(true).setPageLimit(20)
                .setResultFormats(GmsDocumentScannerOptions.RESULT_FORMAT_JPEG)
                .setScannerMode(GmsDocumentScannerOptions.SCANNER_MODE_FULL).build()
            GmsDocumentScanning.getClient(opciones).getStartScanIntent(contexto as Activity)
                .addOnSuccessListener { escaner.launch(IntentSenderRequest.Builder(it).build()) }
                .addOnFailureListener { error = "No se pudo abrir el escáner. Revisa que el teléfono tenga los servicios de Google al día." }
        })
        BotonSecundario("Elegir un PDF", { pdf.launch(arrayOf("application/pdf")) })
        if (paginas.isNotEmpty()) Text("${paginas.size} página(s) listas, en el orden escaneado.", style = MaterialTheme.typography.titleMedium)
        Subtitulo("Tipo")
        TIPOS_DOCUMENTO.forEach { (clave, texto) -> Opcion(texto, tipo == clave) { tipo = clave } }
        Campo(titulo, { titulo = it }, "Título", "Por ejemplo: Orden de ecografía")
        Campo(fecha, { fecha = it }, "Fecha del documento", "Día-mes-año", ultimo = true)
        MensajeError(error)
        BotonPrincipal(if (enviando) "Guardando…" else "Guardar", {
            val dia = runCatching { LocalDate.parse(fecha.trim(), DIA) }.getOrNull()
            error = when {
                paginas.isEmpty() -> "Escanea al menos una página o elige un PDF."
                titulo.isBlank() -> "Escribe un título para encontrarlo después."
                fecha.isNotBlank() && dia == null -> "Escribe la fecha como día-mes-año."
                else -> null
            }
            if (error == null && !enviando) {
                enviando = true
                alcance.launch {
                    when (val r = archivos.subirDocumento(integranteId, tipo, titulo.trim(), dia?.toString(), paginas)) {
                        is Resultado.Ok -> listo()
                        is Resultado.Error -> error = r.mensaje
                    }
                    enviando = false
                }
            }
        }, habilitado = !enviando)
    }
}

@Composable
fun PantallaDocumento(archivos: Archivos, d: Documento, volver: () -> Unit, acciones: (@Composable () -> Unit)? = null) {
    val contexto = LocalContext.current
    val imagenes by produceState<Resultado<List<android.graphics.Bitmap>>?>(null, d.id) {
        val todas = mutableListOf<android.graphics.Bitmap>()
        for (p in d.paginas) {
            when (val r = archivos.descargar("/integrantes/${d.integranteId}/documentos/${d.id}/paginas/${p.numero}")) {
                is Resultado.Ok -> todas += if (p.tipo == "application/pdf") paginasPdf(contexto, r.valor) else listOfNotNull(imagen(r.valor))
                is Resultado.Error -> { value = r; return@produceState }
            }
        }
        value = Resultado.Ok(todas)
    }
    Pantalla {
        BotonVolver(volver)
        Titulo(d.titulo)
        Dato("Tipo", textoTipoDocumento(d.tipo.value))
        d.fecha?.let { Dato("Fecha", it.format(DIA)) }
        d.subidoPor?.let { Dato("Subido por", it) }
        acciones?.invoke()
        when (val r = imagenes) {
            null -> Text("Abriendo…")
            is Resultado.Error -> MensajeError(r.mensaje)
            is Resultado.Ok -> r.valor.forEachIndexed { i, b ->
                Image(b.asImageBitmap(), "Página ${i + 1} de ${d.titulo}", Modifier.fillMaxWidth(), contentScale = ContentScale.FillWidth)
            }
        }
    }
}

@Composable
fun PantallaPapelera(
    cargar: suspend () -> Resultado<List<Documento>>,
    restaurar: suspend (Documento) -> Resultado<*>,
    volver: () -> Unit,
) {
    var version by rememberSaveable { mutableStateOf(0) }
    var mensaje by rememberSaveable { mutableStateOf<String?>(null) }
    val alcance = rememberCoroutineScope()
    val resultado by produceState<Resultado<List<Documento>>?>(null, version) { value = cargar() }
    Pantalla {
        BotonVolver(volver)
        Titulo("Papelera")
        Text("Los documentos eliminados se pueden recuperar durante 30 días, con sus vínculos. Después se borran.")
        MensajeError(mensaje)
        when (val r = resultado) {
            null -> Text("Cargando…")
            is Resultado.Error -> MensajeError(r.mensaje)
            is Resultado.Ok -> {
                if (r.valor.isEmpty()) Text("La papelera está vacía.")
                r.valor.forEach { d ->
                    Tarjeta {
                        Text(d.titulo, style = MaterialTheme.typography.titleMedium)
                        d.eliminado?.let { Text("Eliminado el ${it.toLocalDate().format(DIA)}") }
                        BotonSecundario("Recuperar", {
                            alcance.launch { mensaje = if (restaurar(d) is Resultado.Ok) "Recuperado." else "No se pudo recuperar."; version++ }
                        })
                    }
                }
            }
        }
    }
}
