package cl.familia.salud.datos

import cl.familia.salud.api.infrastructure.Serializer
import java.io.IOException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.MultipartBody
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody

/** Una página para subir, en el orden elegido. */
data class PaginaNueva(val contenido: ByteArray, val tipo: String)

/**
 * Subida y descarga de archivos (documentos, resumen PDF, exportación). El cliente generado no maneja
 * respuestas binarias ni varias partes con el mismo nombre.
 */
class Archivos(private val baseUrl: String, private val cliente: OkHttpClient) {
    private val json = Serializer.kotlinxSerializationJson

    private fun url(ruta: String) = baseUrl.trimEnd('/') + ruta

    private suspend fun ejecutar(solicitud: Request): Resultado<ByteArray> = withContext(Dispatchers.IO) {
        try {
            cliente.newCall(solicitud).execute().use { r ->
                val cuerpo = r.body?.bytes() ?: ByteArray(0)
                if (r.isSuccessful) Resultado.Ok(cuerpo) else Resultado.Error(mensajeError(r.code, cuerpo))
            }
        } catch (e: IOException) {
            Resultado.Error(SIN_CONEXION)
        }
    }

    private fun mensajeError(codigo: Int, cuerpo: ByteArray): String = runCatching {
        Json.parseToJsonElement(cuerpo.decodeToString()).jsonObject["detail"]!!.jsonPrimitive.content
    }.getOrElse { if (codigo == 404) "No se encontró." else "El servidor respondió con un error ($codigo)." }

    suspend fun subirDocumento(integrante: String, tipo: String, titulo: String, fecha: String?, paginas: List<PaginaNueva>) =
        ejecutar(Request.Builder().url(url("/integrantes/$integrante/documentos")).post(
            MultipartBody.Builder().setType(MultipartBody.FORM).apply {
                addFormDataPart("tipo", tipo)
                addFormDataPart("titulo", titulo)
                fecha?.let { addFormDataPart("fecha", it) }
                paginas.forEachIndexed { i, p ->
                    val extension = if (p.tipo == "application/pdf") "pdf" else "jpg"
                    addFormDataPart("archivos", "pagina-${i + 1}.$extension", p.contenido.toRequestBody(p.tipo.toMediaType()))
                }
            }.build()).build())

    suspend fun descargar(ruta: String) = ejecutar(Request.Builder().url(url(ruta)).get().build())

    /** PUT o POST con JSON; un 409 llega como Error con el mensaje del servidor (por ejemplo, un choque de horario). */
    suspend fun enviarJson(metodo: String, ruta: String, cuerpoJson: String) =
        ejecutar(Request.Builder().url(url(ruta)).method(metodo, cuerpoJson.toRequestBody("application/json".toMediaType())).build())

    suspend fun pedirArchivo(ruta: String, cuerpoJson: String) =
        ejecutar(Request.Builder().url(url(ruta)).post(cuerpoJson.toRequestBody("application/json".toMediaType())).build())
}
