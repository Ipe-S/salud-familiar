package cl.familia.salud.red

import cl.familia.salud.api.apis.CuentasApi
import cl.familia.salud.api.infrastructure.Serializer
import cl.familia.salud.api.models.Renovacion as RenovacionApi
import cl.familia.salud.sesion.GestorSesion
import cl.familia.salud.sesion.Renovacion
import cl.familia.salud.sesion.Tokens
import java.io.IOException
import java.util.concurrent.TimeUnit
import kotlinx.coroutines.runBlocking
import okhttp3.Authenticator
import okhttp3.Interceptor
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.Response
import okhttp3.Route
import retrofit2.Retrofit
import retrofit2.converter.kotlinx.serialization.asConverterFactory

private const val AUTORIZACION = "Authorization"

fun retrofit(baseUrl: String, cliente: OkHttpClient): Retrofit = Retrofit.Builder()
    .baseUrl(baseUrl)
    .client(cliente)
    .addConverterFactory(Serializer.kotlinxSerializationJson.asConverterFactory("application/json".toMediaType()))
    .build()

/** Versión de la app y de Android, sin datos personales: permite saber desde el servidor qué versión tiene cada teléfono. */
val AGENTE = "SaludFamiliar/${cl.familia.salud.BuildConfig.VERSION_NAME} (Android ${android.os.Build.VERSION.RELEASE})"

fun clienteBase(): OkHttpClient.Builder = OkHttpClient.Builder()
    .connectTimeout(15, TimeUnit.SECONDS)
    .readTimeout(30, TimeUnit.SECONDS)
    .addInterceptor { it.proceed(it.request().newBuilder().header("User-Agent", AGENTE).build()) }

/** Renueva con un cliente sin autenticador, para no entrar en un ciclo. */
fun renovadorRemoto(baseUrl: String): suspend (String) -> Renovacion {
    val api = retrofit(baseUrl, clienteBase().build()).create(CuentasApi::class.java)
    return { token ->
        try {
            val r = api.renovar(RenovacionApi(tokenRenovacion = token))
            val cuerpo = r.body()
            when {
                r.isSuccessful && cuerpo != null ->
                    Renovacion.Nueva(Tokens(cuerpo.tokenAcceso, cuerpo.tokenRenovacion, cuerpo.dispositivoId.toString()))
                r.code() == 401 -> Renovacion.Rechazada
                else -> Renovacion.SinConexion
            }
        } catch (e: IOException) {
            Renovacion.SinConexion
        }
    }
}

class InterceptorSesion(private val gestor: GestorSesion) : Interceptor {
    override fun intercept(chain: Interceptor.Chain): Response {
        val token = gestor.tokenAcceso()
        val solicitud = chain.request()
        if (token == null || solicitud.header(AUTORIZACION) != null) return chain.proceed(solicitud)
        return chain.proceed(solicitud.newBuilder().header(AUTORIZACION, "Bearer $token").build())
    }
}

/** Ante un 401 renueva una vez y repite la solicitud; si el servidor rechaza la renovación, la sesión se cierra. */
class AutenticadorSesion(private val gestor: GestorSesion) : Authenticator {
    override fun authenticate(route: Route?, response: Response): Request? {
        val usado = response.request.header(AUTORIZACION)?.removePrefix("Bearer ") ?: return null
        if (response.priorResponse != null) return null
        val nuevo = runBlocking { gestor.renovar(usado) } ?: return null
        return response.request.newBuilder().header(AUTORIZACION, "Bearer $nuevo").build()
    }
}

fun clienteConSesion(gestor: GestorSesion): OkHttpClient = clienteBase()
    .addInterceptor(InterceptorSesion(gestor))
    .authenticator(AutenticadorSesion(gestor))
    .build()
