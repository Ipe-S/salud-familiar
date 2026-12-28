package cl.familia.salud.datos

import java.io.IOException
import kotlinx.serialization.SerializationException
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.jsonObject
import retrofit2.Response

sealed interface Resultado<out T> {
    data class Ok<T>(val valor: T) : Resultado<T>
    data class Error(val mensaje: String, val codigo: Int? = null) : Resultado<Nothing>
}

const val SIN_CONEXION = "No hay conexión con el servidor. Revisa que Tailscale esté activo e intenta de nuevo."
const val ERROR_SERVIDOR = "El servidor tuvo un problema. Intenta más tarde."
const val DATOS_INVALIDOS = "Revisa los datos ingresados."

fun <T, R> Resultado<T>.map(f: (T) -> R): Resultado<R> = when (this) {
    is Resultado.Ok -> Resultado.Ok(f(valor))
    is Resultado.Error -> this
}

suspend fun <T> llamar(bloque: suspend () -> Response<T>): Resultado<T> = try {
    val r = bloque()
    @Suppress("UNCHECKED_CAST")
    if (r.isSuccessful) Resultado.Ok((r.body() ?: Unit) as T) else Resultado.Error(mensajeDeError(r), r.code())
} catch (e: IOException) {
    Resultado.Error(SIN_CONEXION)
} catch (e: SerializationException) {
    Resultado.Error(ERROR_SERVIDOR)
}

/** El servidor responde {"detail": "mensaje en español"}; los errores de validación traen una lista. */
fun mensajeDeError(r: Response<*>): String {
    if (r.code() >= 500) return ERROR_SERVIDOR
    val detalle = runCatching {
        Json.parseToJsonElement(r.errorBody()?.string().orEmpty()).jsonObject["detail"] as? JsonPrimitive
    }.getOrNull()
    return detalle?.takeIf { it.isString }?.content ?: DATOS_INVALIDOS
}
