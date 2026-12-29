package cl.familia.salud.ui.familia

import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import cl.familia.salud.R
import cl.familia.salud.api.models.Ficha
import cl.familia.salud.ui.BotonSecundario
import cl.familia.salud.ui.BotonVolver
import cl.familia.salud.ui.Cargable
import cl.familia.salud.ui.CargaViewModel
import cl.familia.salud.ui.Dato
import cl.familia.salud.ui.Pantalla
import cl.familia.salud.ui.Subtitulo
import cl.familia.salud.ui.Tarjeta
import cl.familia.salud.ui.Titulo
import cl.familia.salud.ui.fecha
import cl.familia.salud.ui.textoAcceso
import cl.familia.salud.ui.textoPrevision
import cl.familia.salud.ui.textoTipoCentro

@Composable
fun PantallaIntegrante(
    vm: CargaViewModel<Ficha>,
    verPermisos: () -> Unit,
    volver: () -> Unit,
    modifier: Modifier = Modifier,
    verMedicamentos: (() -> Unit)? = null,
    verEmergencia: (() -> Unit)? = null,
    acciones: List<Pair<String, () -> Unit>> = emptyList(),
) {
    Cargable(vm) { f ->
        Pantalla(modifier) {
            BotonVolver(volver)
            Titulo(f.nombre)
            Dato(stringResource(R.string.parentesco), f.parentesco.replaceFirstChar { it.uppercase() })
            Dato(stringResource(R.string.tu_acceso), textoAcceso(f.acceso.value))
            if (f.acceso == Ficha.Acceso.basico) {
                Text(stringResource(R.string.sin_acceso_salud, f.nombre))
            } else {
                f.nacimiento?.let { Dato(stringResource(R.string.nacimiento), fecha(it)) }
                Dato(stringResource(R.string.run), f.run ?: stringResource(R.string.sin_registrar))
                Subtitulo(stringResource(R.string.prevision))
                Text(f.prevision?.let(::textoPrevision) ?: stringResource(R.string.sin_registrar))
                if (!f.seguros.isNullOrEmpty()) {
                    Subtitulo(stringResource(R.string.seguros))
                    f.seguros!!.forEach { s -> Text(s.aseguradora + (s.plan?.let { ", plan $it" } ?: "")) }
                }
                Subtitulo(stringResource(R.string.centros))
                if (f.centros.isNullOrEmpty()) Text(stringResource(R.string.sin_registrar))
                f.centros.orEmpty().forEach { c ->
                    Tarjeta {
                        Text(c.nombre, style = MaterialTheme.typography.titleMedium)
                        Text(textoTipoCentro(c.tipo))
                        c.direccion?.let { Text(it) }
                        c.telefono?.let { Text(stringResource(R.string.telefono_valor, it)) }
                    }
                }
            }
            if (f.acceso != Ficha.Acceso.basico && verEmergencia != null) BotonSecundario("Ficha de emergencia", verEmergencia)
            if (f.acceso != Ficha.Acceso.basico) acciones.forEach { (texto, accion) -> BotonSecundario(texto, accion) }
            if (f.acceso != Ficha.Acceso.basico && verMedicamentos != null) BotonSecundario("Medicamentos", verMedicamentos)
            BotonSecundario(stringResource(R.string.quien_puede_ver), verPermisos)
        }
    }
}
