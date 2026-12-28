package cl.familia.salud.ui.familia

import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import cl.familia.salud.R
import cl.familia.salud.api.models.Dispositivo
import cl.familia.salud.datos.Resultado
import cl.familia.salud.ui.BotonSecundario
import cl.familia.salud.ui.BotonVolver
import cl.familia.salud.ui.Cargable
import cl.familia.salud.ui.CargaViewModel
import cl.familia.salud.ui.Confirmar
import cl.familia.salud.ui.MensajeError
import cl.familia.salud.ui.Pantalla
import cl.familia.salud.ui.Tarjeta
import cl.familia.salud.ui.Titulo
import cl.familia.salud.ui.fechaHora
import java.util.UUID

@Composable
fun PantallaDispositivos(
    vm: CargaViewModel<List<Dispositivo>>,
    revocar: suspend (UUID) -> Resultado<*>,
    cerrarEste: () -> Unit,
    volver: () -> Unit,
    modifier: Modifier = Modifier,
) {
    var cerrar by rememberSaveable { mutableStateOf<String?>(null) }
    Cargable(vm) { dispositivos ->
        Pantalla(modifier) {
            BotonVolver(volver)
            Titulo(stringResource(R.string.mis_dispositivos))
            Text(stringResource(R.string.dispositivos_ayuda))
            MensajeError(vm.mensaje)
            dispositivos.forEach { d ->
                Tarjeta {
                    Text(d.nombre, style = MaterialTheme.typography.titleMedium)
                    if (d.actual) Text(stringResource(R.string.este_telefono), color = MaterialTheme.colorScheme.primary)
                    d.ultimoUso?.let { Text(stringResource(R.string.ultimo_uso, fechaHora(it))) }
                    BotonSecundario(stringResource(R.string.cerrar_sesion_ahi)) { cerrar = d.id.toString() }
                }
            }
        }
        cerrar?.let { id ->
            val d = dispositivos.firstOrNull { it.id.toString() == id }
            Confirmar(stringResource(R.string.confirmar_cerrar, d?.nombre.orEmpty()), stringResource(R.string.cerrar_sesion), {
                cerrar = null
                if (d?.actual == true) cerrarEste() else vm.accion { revocar(UUID.fromString(id)) }
            }, { cerrar = null })
        }
    }
}
