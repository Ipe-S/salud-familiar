package cl.familia.salud.datos.local

import androidx.room.withTransaction
import cl.familia.salud.api.apis.SincronizacionApi
import cl.familia.salud.api.infrastructure.Serializer
import cl.familia.salud.api.models.Aviso
import cl.familia.salud.api.models.Atencion
import cl.familia.salud.api.models.Cambios
import cl.familia.salud.api.models.FichaEmergencia
import cl.familia.salud.api.models.FichaEmergenciaReducida
import cl.familia.salud.api.models.PreferenciasAvisos
import cl.familia.salud.api.models.Retiro
import cl.familia.salud.api.models.RetiroEncargado
import cl.familia.salud.api.models.Tratamiento
import cl.familia.salud.red.retrofit
import java.io.IOException
import java.time.OffsetDateTime
import java.util.UUID
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.withContext
import kotlinx.serialization.encodeToString
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody

sealed interface ResultadoSincronizacion {
    data class Lista(val conflictos: Int) : ResultadoSincronizacion
    data object SinConexion : ResultadoSincronizacion
    data object SesionCerrada : ResultadoSincronizacion
}

/**
 * Envía primero la cola local y luego trae los cambios desde el último cursor (design D4).
 * Cada envío conserva su clave de idempotencia: si la conexión se corta a mitad, el reintento no duplica.
 */
class Sincronizador(
    private val base: BaseLocal,
    private val baseUrl: String,
    private val cliente: OkHttpClient,
    private val ahora: () -> Long = System::currentTimeMillis,
    private val alGuardarPreferencias: (PreferenciasAvisos) -> Unit = {},
    private val alRecibirAvisos: (List<Aviso>) -> Unit = {},
) {
    private val dao = base.dao()
    private val json = Serializer.kotlinxSerializationJson
    private val api = retrofit(baseUrl, cliente).create(SincronizacionApi::class.java)
    private val mutex = Mutex()

    suspend fun encolar(metodo: String, ruta: String, cuerpo: String?, descripcion: String): EnvioPendiente {
        val envio = EnvioPendiente(clave = UUID.randomUUID().toString(), metodo = metodo, ruta = ruta, cuerpo = cuerpo,
            descripcion = descripcion, creado = ahora())
        return envio.copy(id = dao.encolar(envio))
    }

    suspend fun sincronizar(): ResultadoSincronizacion = mutex.withLock {
        withContext(Dispatchers.IO) {
            try {
                enviarCola()?.let { return@withContext it }
                val desde = dao.meta(CURSOR)?.let(OffsetDateTime::parse)
                val r = api.sincronizar(desde)
                if (r.code() == 401) return@withContext ResultadoSincronizacion.SesionCerrada
                val cambios = r.body() ?: return@withContext ResultadoSincronizacion.SinConexion
                aplicar(cambios)
                ResultadoSincronizacion.Lista(contarConflictos())
            } catch (e: IOException) {
                ResultadoSincronizacion.SinConexion
            }
        }
    }

    private suspend fun contarConflictos(): Int = dao.cantidadConflictos()

    /** Devuelve un resultado solo si hay que detenerse (sin conexión o sesión cerrada). */
    private suspend fun enviarCola(): ResultadoSincronizacion? {
        for (envio in dao.pendientes()) {
            val solicitud = Request.Builder()
                .url(baseUrl.trimEnd('/') + envio.ruta)
                .header("Idempotency-Key", envio.clave)
                .method(envio.metodo, envio.cuerpo?.toRequestBody(JSON) ?: if (envio.metodo == "DELETE") null else "".toRequestBody(JSON))
                .build()
            val respuesta = try {
                cliente.newCall(solicitud).execute()
            } catch (e: IOException) {
                dao.actualizarEnvio(envio.copy(intentos = envio.intentos + 1))
                return ResultadoSincronizacion.SinConexion
            }
            respuesta.use {
                val cuerpo = it.body?.string()
                when {
                    it.isSuccessful -> dao.quitarEnvio(envio.id)
                    it.code == 401 -> return ResultadoSincronizacion.SesionCerrada
                    it.code == 409 && it.header("Retry-After") != null -> return ResultadoSincronizacion.SinConexion
                    it.code == 409 -> dao.actualizarEnvio(envio.copy(estado = EnvioPendiente.CONFLICTO, respuesta = cuerpo))
                    it.code >= 500 -> {
                        dao.actualizarEnvio(envio.copy(intentos = envio.intentos + 1))
                        return ResultadoSincronizacion.SinConexion
                    }
                    else -> dao.actualizarEnvio(envio.copy(estado = EnvioPendiente.ERROR, respuesta = cuerpo))
                }
            }
        }
        return null
    }

    private suspend fun aplicar(c: Cambios) = base.withTransaction {
        if (c.completa) {
            dao.vaciarCopia()
        }
        val ids = c.integrantes.map { it.id }
        dao.guardarIntegrantes(c.integrantes.map {
            IntegranteLocal(it.id, it.nombre, it.parentesco, it.acceso, it.ultimoContacto?.toInstant()?.toEpochMilli())
        })
        dao.guardarMeta(Meta(PREFERENCIAS, json.encodeToString(c.preferencias)))
        alGuardarPreferencias(c.preferencias)
        dao.guardarMeta(Meta(AVISOS, json.encodeToString(c.avisos.orEmpty())))
        alRecibirAvisos(c.avisos.orEmpty())
        dao.guardarMeta(Meta(CONTACTOS, json.encodeToString(c.contactos.orEmpty())))
        dao.conservarSolo(ids)
        dao.guardarAtenciones(c.atenciones.map { it.local() })
        if (c.atencionesOcultas.isNotEmpty()) dao.quitarAtenciones(c.atencionesOcultas)
        dao.guardarMedicamentos(c.medicamentos.map { it.local() })
        val enviando = dao.pendientes().map { it.ruta }.toSet()
        dao.guardarTomas(c.tomas.filterNot { t -> enviando.any { it.endsWith("/tomas/${t.id}") } }.map {
            TomaLocal(it.id, it.medicamentoId, it.estado?.value ?: "", it.registradaPor, it.registrada?.toInstant()?.toEpochMilli(), false)
        })
        dao.guardarRetiros(c.retiros.map { RetiroLocal(it.id.toString(), it.integranteId.toString(), false, json.encodeToString(it)) })
        dao.quitarRetirosEncargado()
        dao.guardarRetiros(c.retirosEncargado.map { RetiroLocal(it.id.toString(), null, true, json.encodeToString(it)) })
        dao.quitarFichas()
        val reducidas = c.fichasPantallaBloqueada.associateBy { it.integranteId.toString() }
        dao.guardarFichas(c.fichas.map {
            FichaLocal(it.integranteId.toString(), json.encodeToString(it), reducidas[it.integranteId.toString()]?.let { r -> json.encodeToString(r) })
        })
        dao.guardarMeta(Meta(CURSOR, c.cursor.toString()))
        dao.guardarMeta(Meta(ULTIMA, ahora().toString()))
    }

    private fun Atencion.local() = AtencionLocal(id.toString(), integranteId.toString(), fecha?.toInstant()?.toEpochMilli(),
        estado.value, version, json.encodeToString(this))

    private fun Tratamiento.local() = MedicamentoLocal(id.toString(), integranteId.toString(), estado.value, version,
        json.encodeToString(this))

    companion object {
        const val CURSOR = "cursor"
        const val ULTIMA = "ultima_sincronizacion"
        const val PREFERENCIAS = "preferencias_avisos"
        const val AVISOS = "avisos"
        const val CONTACTOS = "contactos"
        private val JSON = "application/json".toMediaType()

        fun atencion(local: AtencionLocal): Atencion = Serializer.kotlinxSerializationJson.decodeFromString(local.json)
        fun tratamiento(local: MedicamentoLocal): Tratamiento = Serializer.kotlinxSerializationJson.decodeFromString(local.json)
        fun retiro(local: RetiroLocal): Retiro = Serializer.kotlinxSerializationJson.decodeFromString(local.json)
        fun retiroEncargado(local: RetiroLocal): RetiroEncargado = Serializer.kotlinxSerializationJson.decodeFromString(local.json)
        fun ficha(local: FichaLocal): FichaEmergencia = Serializer.kotlinxSerializationJson.decodeFromString(local.json)
        fun fichaReducida(local: FichaLocal): FichaEmergenciaReducida? =
            local.reducida?.let { Serializer.kotlinxSerializationJson.decodeFromString(it) }
    }
}
