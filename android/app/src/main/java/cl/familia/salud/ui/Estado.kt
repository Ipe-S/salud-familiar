package cl.familia.salud.ui

import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import cl.familia.salud.datos.Resultado
import kotlinx.coroutines.launch

sealed interface Estado<out T> {
    data object Cargando : Estado<Nothing>
    data class Listo<T>(val datos: T) : Estado<T>
    data class Error(val mensaje: String) : Estado<Nothing>
}

/** Carga datos del servidor y ejecuta acciones que, al terminar bien, vuelven a cargar. */
class CargaViewModel<T>(private val cargar: suspend () -> Resultado<T>) : ViewModel() {
    var estado by mutableStateOf<Estado<T>>(Estado.Cargando)
        private set
    var mensaje by mutableStateOf<String?>(null)
        private set
    var trabajando by mutableStateOf(false)
        private set

    init {
        recargar()
    }

    fun recargar() {
        viewModelScope.launch {
            estado = when (val r = cargar()) {
                is Resultado.Ok -> Estado.Listo(r.valor)
                is Resultado.Error -> Estado.Error(r.mensaje)
            }
        }
    }

    fun accion(exito: String? = null, bloque: suspend () -> Resultado<*>) {
        if (trabajando) return
        trabajando = true
        mensaje = null
        viewModelScope.launch {
            when (val r = bloque()) {
                is Resultado.Ok -> {
                    mensaje = exito
                    recargar()
                }
                is Resultado.Error -> mensaje = r.mensaje
            }
            trabajando = false
        }
    }
}

@Composable
fun <T> Cargable(vm: CargaViewModel<T>, contenido: @Composable (T) -> Unit) {
    when (val e = vm.estado) {
        Estado.Cargando -> Cargando()
        is Estado.Error -> ErrorConReintento(e.mensaje, vm::recargar)
        is Estado.Listo -> contenido(e.datos)
    }
}
