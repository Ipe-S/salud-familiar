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
import cl.familia.salud.api.models.CuentaFamilia
import cl.familia.salud.api.models.Permiso
import cl.familia.salud.api.models.PermisoNuevo
import cl.familia.salud.datos.Repositorio
import cl.familia.salud.datos.Resultado
import cl.familia.salud.datos.llamar
import cl.familia.salud.ui.BotonPrincipal
import cl.familia.salud.ui.BotonSecundario
import cl.familia.salud.ui.BotonVolver
import cl.familia.salud.ui.Cargable
import cl.familia.salud.ui.CargaViewModel
import cl.familia.salud.ui.Confirmar
import cl.familia.salud.ui.MensajeError
import cl.familia.salud.ui.Opcion
import cl.familia.salud.ui.Pantalla
import cl.familia.salud.ui.Subtitulo
import cl.familia.salud.ui.Tarjeta
import cl.familia.salud.ui.Titulo
import cl.familia.salud.ui.textoNivel
import java.util.UUID

data class Permisos(val permisos: List<Permiso>, val cuentas: List<CuentaFamilia>)

const val SOLO_QUIEN_DECIDE = "Solo el titular, o quien gestiona a este integrante, puede ver y cambiar sus permisos."

suspend fun cargarPermisos(repo: Repositorio, integrante: UUID): Resultado<Permisos> {
    val permisos = when (val r = llamar { repo.familia.verPermisos(integrante) }) {
        is Resultado.Ok -> r.valor
        is Resultado.Error -> return if (r.codigo == 403) Resultado.Error(SOLO_QUIEN_DECIDE) else r
    }
    return when (val c = llamar { repo.familia.cuentasFamilia() }) {
        is Resultado.Ok -> Resultado.Ok(Permisos(permisos, c.valor.filter { cuenta -> permisos.none { it.cuentaId == cuenta.id } }))
        is Resultado.Error -> c
    }
}

@Composable
fun PantallaPermisos(
    vm: CargaViewModel<Permisos>,
    otorgar: suspend (UUID, PermisoNuevo.Nivel) -> Resultado<*>,
    revocar: suspend (UUID) -> Resultado<*>,
    volver: () -> Unit,
    modifier: Modifier = Modifier,
) {
    var elegida by rememberSaveable { mutableStateOf<String?>(null) }
    var gestionar by rememberSaveable { mutableStateOf(false) }
    var quitar by rememberSaveable { mutableStateOf<String?>(null) }
    Cargable(vm) { datos ->
        Pantalla(modifier) {
            BotonVolver(volver)
            Titulo(stringResource(R.string.permisos_titulo))
            MensajeError(vm.mensaje)
            if (datos.permisos.isEmpty()) Text(stringResource(R.string.sin_permisos))
            datos.permisos.forEach { p ->
                Tarjeta {
                    Text(p.nombre, style = MaterialTheme.typography.titleMedium)
                    Text(textoNivel(p.nivel.value))
                    val otro = if (p.nivel == Permiso.Nivel.ver) PermisoNuevo.Nivel.gestionar else PermisoNuevo.Nivel.ver
                    BotonSecundario(stringResource(if (otro == PermisoNuevo.Nivel.ver) R.string.cambiar_a_ver else R.string.cambiar_a_gestionar)) {
                        vm.accion { otorgar(p.cuentaId, otro) }
                    }
                    BotonSecundario(stringResource(R.string.quitar_acceso)) { quitar = p.cuentaId.toString() }
                }
            }
            if (datos.cuentas.isNotEmpty()) {
                Subtitulo(stringResource(R.string.dar_acceso))
                datos.cuentas.forEach { c -> Opcion(c.nombre, elegida == c.id.toString()) { elegida = c.id.toString() } }
                Opcion(stringResource(R.string.nivel_ver), !gestionar) { gestionar = false }
                Opcion(stringResource(R.string.nivel_gestionar), gestionar) { gestionar = true }
                BotonPrincipal(stringResource(R.string.dar_acceso_boton), {
                    val cuenta = elegida ?: return@BotonPrincipal
                    vm.accion { otorgar(UUID.fromString(cuenta), if (gestionar) PermisoNuevo.Nivel.gestionar else PermisoNuevo.Nivel.ver) }
                    elegida = null
                }, elegida != null && !vm.trabajando)
            }
        }
        quitar?.let { id ->
            val nombre = datos.permisos.firstOrNull { it.cuentaId.toString() == id }?.nombre.orEmpty()
            Confirmar(stringResource(R.string.confirmar_quitar, nombre), stringResource(R.string.quitar_acceso), {
                quitar = null
                vm.accion { revocar(UUID.fromString(id)) }
            }, { quitar = null })
        }
    }
}
