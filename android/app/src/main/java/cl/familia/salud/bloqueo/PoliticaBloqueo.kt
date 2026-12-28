package cl.familia.salud.bloqueo

import android.os.SystemClock
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow

const val LIMITE_FONDO_MS = 5 * 60_000L

/**
 * La app parte bloqueada y se vuelve a bloquear tras 5 minutos en segundo plano.
 * Usa el reloj desde el encendido: cambiar la hora del teléfono no la desbloquea.
 */
class PoliticaBloqueo(
    private val ahora: () -> Long = SystemClock::elapsedRealtime,
    private val limiteMs: Long = LIMITE_FONDO_MS,
) {
    private val _bloqueada = MutableStateFlow(true)
    val bloqueada: StateFlow<Boolean> = _bloqueada.asStateFlow()
    private var enFondoDesde: Long? = null

    fun desbloquear() {
        _bloqueada.value = false
    }

    fun bloquear() {
        _bloqueada.value = true
    }

    fun alIrAlFondo() {
        enFondoDesde = ahora()
    }

    fun alVolver() {
        val desde = enFondoDesde ?: return
        enFondoDesde = null
        if (ahora() - desde >= limiteMs) _bloqueada.value = true
    }
}
