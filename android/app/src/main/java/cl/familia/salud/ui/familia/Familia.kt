package cl.familia.salud.ui.familia

import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import cl.familia.salud.R
import cl.familia.salud.api.models.IntegranteBasico
import cl.familia.salud.ui.BotonSecundario
import cl.familia.salud.ui.Cargable
import cl.familia.salud.ui.CargaViewModel
import cl.familia.salud.ui.Pantalla
import cl.familia.salud.ui.Tarjeta
import cl.familia.salud.ui.Titulo
import cl.familia.salud.ui.textoAcceso
import java.util.UUID

@Composable
fun PantallaFamilia(
    vm: CargaViewModel<List<IntegranteBasico>>,
    abrir: (UUID) -> Unit,
    dispositivos: () -> Unit,
    cerrarSesion: () -> Unit,
    modifier: Modifier = Modifier,
) {
    Cargable(vm) { integrantes ->
        Pantalla(modifier) {
            Titulo(stringResource(R.string.familia_titulo))
            if (integrantes.isEmpty()) Text(stringResource(R.string.sin_integrantes))
            integrantes.forEach { i ->
                Tarjeta({ abrir(i.id) }, stringResource(R.string.ver_ficha)) {
                    Text(i.nombre, style = MaterialTheme.typography.titleLarge)
                    Text(i.parentesco.replaceFirstChar { it.uppercase() })
                    Text(textoAcceso(i.acceso.value), color = MaterialTheme.colorScheme.onSurfaceVariant)
                    if (i.archivado) Text(stringResource(R.string.archivado), color = MaterialTheme.colorScheme.error)
                }
            }
            BotonSecundario(stringResource(R.string.mis_dispositivos), dispositivos)
            BotonSecundario(stringResource(R.string.cerrar_sesion), cerrarSesion)
        }
    }
}
