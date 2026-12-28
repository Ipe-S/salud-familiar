package cl.familia.salud.ui.ingreso

import android.os.Build
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.ui.res.stringResource
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import cl.familia.salud.R
import cl.familia.salud.datos.Resultado
import kotlinx.coroutines.launch

fun nombreDispositivoPorDefecto(): String =
    "${Build.MANUFACTURER.replaceFirstChar { it.uppercase() }} ${Build.MODEL}".trim()

/** Acción de ingreso o de creación de cuenta; devuelve el resultado del servidor. */
typealias Enviar = suspend (Formulario) -> Resultado<Unit>

data class Formulario(
    val codigo: String = "",
    val usuario: String = "",
    val contrasena: String = "",
    val repetir: String = "",
    val dispositivo: String = nombreDispositivoPorDefecto(),
)

class FormularioViewModel(private val enviar: Enviar, private val validar: (Formulario) -> Int? = { null }) : ViewModel() {
    var formulario by mutableStateOf(Formulario())
        private set
    var enviando by mutableStateOf(false)
        private set
    var error by mutableStateOf<String?>(null)
        private set
    var errorLocal by mutableStateOf<Int?>(null)
        private set

    fun cambiar(f: Formulario) {
        formulario = f
    }

    fun confirmar() {
        if (enviando) return
        errorLocal = validar(formulario)
        error = null
        if (errorLocal != null) return
        enviando = true
        viewModelScope.launch {
            val r = enviar(formulario)
            enviando = false
            if (r is Resultado.Error) error = r.mensaje
        }
    }
}

fun validarIngreso(f: Formulario): Int? =
    R.string.completa_campos.takeIf { f.usuario.isBlank() || f.contrasena.isEmpty() || f.dispositivo.isBlank() }

fun validarInvitacion(f: Formulario): Int? = when {
    listOf(f.codigo, f.usuario, f.dispositivo).any { it.isBlank() } || f.contrasena.isEmpty() -> R.string.completa_campos
    f.contrasena.length < 12 -> R.string.contrasena_corta
    f.contrasena != f.repetir -> R.string.contrasenas_distintas
    else -> null
}

@Composable
fun MensajesFormulario(vm: FormularioViewModel) {
    cl.familia.salud.ui.MensajeError(vm.errorLocal?.let { stringResource(it) } ?: vm.error)
}
