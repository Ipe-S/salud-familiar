package cl.familia.salud.bloqueo

import android.content.Context
import android.content.Intent
import android.provider.Settings
import androidx.biometric.BiometricManager
import androidx.biometric.BiometricManager.Authenticators.BIOMETRIC_WEAK
import androidx.biometric.BiometricManager.Authenticators.DEVICE_CREDENTIAL
import androidx.biometric.BiometricPrompt
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.stringResource
import androidx.core.content.ContextCompat
import androidx.fragment.app.FragmentActivity
import cl.familia.salud.R
import cl.familia.salud.ui.BotonPrincipal
import cl.familia.salud.ui.BotonSecundario
import cl.familia.salud.ui.Pantalla
import cl.familia.salud.ui.Titulo

/** Huella, rostro o el PIN/patrón del teléfono. */
const val AUTENTICADORES = BIOMETRIC_WEAK or DEVICE_CREDENTIAL

enum class Disponibilidad { DISPONIBLE, SIN_BLOQUEO_DE_PANTALLA }

fun disponibilidad(contexto: Context): Disponibilidad =
    if (BiometricManager.from(contexto).canAuthenticate(AUTENTICADORES) == BiometricManager.BIOMETRIC_SUCCESS) {
        Disponibilidad.DISPONIBLE
    } else {
        Disponibilidad.SIN_BLOQUEO_DE_PANTALLA
    }

fun pedirDesbloqueo(actividad: FragmentActivity, alDesbloquear: () -> Unit) {
    val prompt = BiometricPrompt(actividad, ContextCompat.getMainExecutor(actividad),
        object : BiometricPrompt.AuthenticationCallback() {
            override fun onAuthenticationSucceeded(result: BiometricPrompt.AuthenticationResult) = alDesbloquear()
        })
    prompt.authenticate(
        BiometricPrompt.PromptInfo.Builder()
            .setTitle(actividad.getString(R.string.bloqueo_titulo))
            .setSubtitle(actividad.getString(R.string.bloqueo_subtitulo))
            .setAllowedAuthenticators(AUTENTICADORES)
            .build()
    )
}

@Composable
fun PantallaBloqueo(
    estado: Disponibilidad,
    desbloquear: () -> Unit,
    abrirAjustes: () -> Unit,
    modifier: Modifier = Modifier,
    emergencia: (() -> Unit)? = null,
) {
    if (estado == Disponibilidad.DISPONIBLE) LaunchedEffect(Unit) { desbloquear() }
    Pantalla(modifier) {
        Titulo(stringResource(R.string.bloqueo_titulo))
        when (estado) {
            Disponibilidad.DISPONIBLE -> {
                Text(stringResource(R.string.bloqueo_explicacion))
                BotonPrincipal(stringResource(R.string.desbloquear), desbloquear)
            }
            Disponibilidad.SIN_BLOQUEO_DE_PANTALLA -> {
                Text(stringResource(R.string.bloqueo_sin_pantalla))
                BotonPrincipal(stringResource(R.string.abrir_ajustes), abrirAjustes)
            }
        }
        emergencia?.let { BotonSecundario("Emergencia: llamar y ver fichas", it) }
    }
}

@Composable
fun Bloqueo(politica: PoliticaBloqueo, modifier: Modifier = Modifier, emergencia: (() -> Unit)? = null) {
    val contexto = LocalContext.current
    PantallaBloqueo(
        estado = disponibilidad(contexto),
        desbloquear = { (contexto as? FragmentActivity)?.let { pedirDesbloqueo(it, politica::desbloquear) } },
        abrirAjustes = { contexto.startActivity(Intent(Settings.ACTION_SECURITY_SETTINGS)) },
        modifier = modifier,
        emergencia = emergencia,
    )
}
