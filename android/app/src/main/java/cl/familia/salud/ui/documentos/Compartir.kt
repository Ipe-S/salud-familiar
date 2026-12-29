package cl.familia.salud.ui.documentos

import android.content.Context
import android.content.Intent
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.Image
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.core.content.FileProvider
import cl.familia.salud.datos.Archivos
import cl.familia.salud.datos.Resultado
import cl.familia.salud.ui.BotonPrincipal
import cl.familia.salud.ui.BotonSecundario
import cl.familia.salud.ui.BotonVolver
import cl.familia.salud.ui.Campo
import cl.familia.salud.ui.CampoContrasena
import cl.familia.salud.ui.Casilla
import cl.familia.salud.ui.MensajeError
import cl.familia.salud.ui.Pantalla
import cl.familia.salud.ui.Titulo
import java.io.File
import java.time.LocalDate
import kotlinx.coroutines.launch
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.put

val SECCIONES_RESUMEN = listOf("antecedentes" to "Antecedentes", "medicamentos" to "Medicamentos vigentes",
    "adherencia" to "Registro de tomas de 30 días", "atenciones" to "Atenciones recientes", "preguntas" to "Preguntas para el profesional")

fun cuerpoResumen(secciones: Set<String>, preguntas: String): String = buildJsonObject {
    put("secciones", JsonArray(SECCIONES_RESUMEN.map { it.first }.filter { it in secciones }.map(::JsonPrimitive)))
    preguntas.trim().takeIf { it.isNotEmpty() }?.let { put("preguntas", it) }
}.toString()

/** Comparte con el menú de Android un archivo de la caché privada; ninguna otra app accede a la carpeta. */
fun compartirPdf(contexto: Context, contenido: ByteArray, nombre: String) {
    val carpeta = File(contexto.cacheDir, "compartidos").apply { mkdirs(); listFiles()?.forEach { it.delete() } }
    val archivo = File(carpeta, nombre).apply { writeBytes(contenido) }
    val uri = FileProvider.getUriForFile(contexto, "${contexto.packageName}.archivos", archivo)
    contexto.startActivity(Intent.createChooser(Intent(Intent.ACTION_SEND).setType("application/pdf")
        .putExtra(Intent.EXTRA_STREAM, uri).addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION), "Compartir resumen"))
}

@Composable
fun PantallaResumen(archivos: Archivos, integranteId: String, nombre: String, volver: () -> Unit) {
    val contexto = LocalContext.current
    val alcance = rememberCoroutineScope()
    var elegidas by rememberSaveable { mutableStateOf(setOf("medicamentos", "preguntas")) }
    var preguntas by rememberSaveable { mutableStateOf("") }
    var error by rememberSaveable { mutableStateOf<String?>(null) }
    var pdf by remember { mutableStateOf<ByteArray?>(null) }
    Pantalla {
        BotonVolver(volver)
        Titulo("Resumen para una consulta")
        Text("Elige solo lo que el profesional necesita. El PDF lleva la fecha y queda registrado en el historial.")
        SECCIONES_RESUMEN.forEach { (clave, texto) ->
            Casilla(texto, clave in elegidas) { elegidas = if (it) elegidas + clave else elegidas - clave; pdf = null }
        }
        if ("preguntas" in elegidas) Campo(preguntas, { preguntas = it; pdf = null }, "Preguntas", "Una por línea")
        MensajeError(error)
        val actual = pdf
        if (actual == null) {
            BotonPrincipal("Generar resumen", {
                if (elegidas.isEmpty()) error = "Elige al menos una sección." else alcance.launch {
                    when (val r = archivos.pedirArchivo("/integrantes/$integranteId/resumen", cuerpoResumen(elegidas, preguntas))) {
                        is Resultado.Ok -> { pdf = r.valor; error = null }
                        is Resultado.Error -> error = r.mensaje
                    }
                }
            })
        } else {
            BotonPrincipal("Compartir", { compartirPdf(contexto, actual, "resumen-${nombre.replace(' ', '-')}-${LocalDate.now()}.pdf") })
            paginasPdf(contexto, actual).forEachIndexed { i, b ->
                Image(b.asImageBitmap(), "Página ${i + 1} del resumen", Modifier.fillMaxWidth(), contentScale = ContentScale.FillWidth)
            }
        }
    }
}

@Composable
fun PantallaExportacion(archivos: Archivos, integranteId: String, nombre: String, volver: () -> Unit) {
    val contexto = LocalContext.current
    val alcance = rememberCoroutineScope()
    var contrasena by remember { mutableStateOf("") }
    var repetida by remember { mutableStateOf("") }
    var mensaje by rememberSaveable { mutableStateOf<String?>(null) }
    val guardar = rememberLauncherForActivityResult(ActivityResultContracts.CreateDocument("application/zip")) { uri ->
        if (uri != null) alcance.launch {
            mensaje = "Preparando la exportación…"
            val cuerpo = buildJsonObject { put("contrasena", contrasena) }.toString()
            mensaje = when (val r = archivos.pedirArchivo("/integrantes/$integranteId/exportacion", cuerpo)) {
                is Resultado.Ok -> {
                    contexto.contentResolver.openOutputStream(uri)!!.use { it.write(r.valor) }
                    "Listo. El archivo se abre con 7-Zip u otro programa que lea ZIP cifrados, con la contraseña que elegiste."
                }
                is Resultado.Error -> r.mensaje
            }
        }
    }
    Pantalla {
        BotonVolver(volver)
        Titulo("Exportar los datos de $nombre")
        Text("Se descargan todos sus registros (JSON y CSV) y sus documentos originales en un ZIP cifrado. " +
            "Guarda la contraseña: sin ella el archivo no se puede abrir.")
        CampoContrasena(contrasena, { contrasena = it }, "Contraseña del archivo (12 caracteres o más)")
        CampoContrasena(repetida, { repetida = it }, "Repite la contraseña")
        MensajeError(mensaje)
        BotonSecundario("Elegir dónde guardar", {
            mensaje = when {
                contrasena.length < 12 -> "La contraseña debe tener al menos 12 caracteres."
                contrasena != repetida -> "Las contraseñas no coinciden."
                else -> null.also { guardar.launch("salud-familiar-${LocalDate.now()}.zip") }
            }
        })
    }
}
