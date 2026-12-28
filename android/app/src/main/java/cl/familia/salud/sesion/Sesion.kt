package cl.familia.salud.sesion

import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock

data class Tokens(val acceso: String, val renovacion: String, val dispositivoId: String)

interface AlmacenSesion {
    fun leer(): Tokens?
    fun guardar(tokens: Tokens)
    fun borrar()
}

class AlmacenEnMemoria(private var tokens: Tokens? = null) : AlmacenSesion {
    override fun leer() = tokens
    override fun guardar(tokens: Tokens) { this.tokens = tokens }
    override fun borrar() { tokens = null }
}

sealed interface Renovacion {
    data class Nueva(val tokens: Tokens) : Renovacion
    /** El servidor rechazó la sesión: dispositivo revocado, token reutilizado o vencido. */
    data object Rechazada : Renovacion
    data object SinConexion : Renovacion
}

const val SESION_CERRADA = "Tu sesión se cerró. Vuelve a ingresar."

/**
 * Guarda la sesión del dispositivo y la renueva de a una solicitud a la vez: el servidor trata
 * un token de renovación usado dos veces como robado y cierra la sesión.
 */
class GestorSesion(
    private val almacen: AlmacenSesion,
    private val renovarRemoto: suspend (String) -> Renovacion,
    private val alCerrar: () -> Unit = {},
) {
    private val mutex = Mutex()
    private val _activa = MutableStateFlow(almacen.leer() != null)
    val activa: StateFlow<Boolean> = _activa.asStateFlow()
    private val _aviso = MutableStateFlow<String?>(null)
    val aviso: StateFlow<String?> = _aviso.asStateFlow()

    fun tokenAcceso(): String? = almacen.leer()?.acceso

    fun dispositivoId(): String? = almacen.leer()?.dispositivoId

    fun iniciar(tokens: Tokens) {
        almacen.guardar(tokens)
        _aviso.value = null
        _activa.value = true
    }

    /** Borra los tokens y los datos locales. */
    fun cerrar(aviso: String? = null) {
        almacen.borrar()
        alCerrar()
        _aviso.value = aviso
        _activa.value = false
    }

    suspend fun renovar(tokenFallido: String?): String? = mutex.withLock {
        val actual = almacen.leer() ?: return null
        if (tokenFallido != null && actual.acceso != tokenFallido) return actual.acceso
        when (val r = renovarRemoto(actual.renovacion)) {
            is Renovacion.Nueva -> r.tokens.also { almacen.guardar(it) }.acceso
            Renovacion.Rechazada -> null.also { cerrar(SESION_CERRADA) }
            Renovacion.SinConexion -> null
        }
    }
}
