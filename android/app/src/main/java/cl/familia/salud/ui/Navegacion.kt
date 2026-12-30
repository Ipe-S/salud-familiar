package cl.familia.salud.ui

import androidx.compose.material3.Scaffold
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.foundation.layout.padding
import androidx.compose.ui.res.stringResource
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.toRoute
import androidx.navigation.compose.rememberNavController
import cl.familia.salud.Contenedor
import cl.familia.salud.R
import cl.familia.salud.bloqueo.Bloqueo
import cl.familia.salud.ui.emergencia.PantallaEmergenciaBloqueada
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import cl.familia.salud.datos.Resultado
import cl.familia.salud.ui.ingreso.FormularioViewModel
import cl.familia.salud.ui.ingreso.PantallaIngreso
import cl.familia.salud.ui.ingreso.PantallaInvitacion
import cl.familia.salud.ui.ingreso.validarIngreso
import cl.familia.salud.ui.ingreso.validarInvitacion

@Composable
fun App(c: Contenedor) {
    Scaffold { relleno ->
        val modifier = Modifier.padding(relleno)
        if (!c.configurado) {
            Pantalla(modifier) { MensajeError(stringResource(R.string.sin_servidor)) }
            return@Scaffold
        }
        val activa by c.gestor.activa.collectAsStateWithLifecycle()
        val bloqueada by c.politica.bloqueada.collectAsStateWithLifecycle()
        var verEmergencia by rememberSaveable { mutableStateOf(false) }
        when {
            !activa -> NavegacionIngreso(c, modifier)
            bloqueada && verEmergencia -> PantallaEmergenciaBloqueada(c.base.dao()) { verEmergencia = false }
            bloqueada -> Bloqueo(c.politica, modifier) { verEmergencia = true }
            else -> NavegacionPrincipal(c, modifier)
        }
    }
}

@Composable
private fun NavegacionIngreso(c: Contenedor, modifier: Modifier) {
    val nav = rememberNavController()
    val aviso by c.gestor.aviso.collectAsStateWithLifecycle()
    NavHost(nav, startDestination = Ruta.Ingreso, modifier = modifier) {
        composable<Ruta.Ingreso> {
            val vm = viewModel {
                FormularioViewModel({ c.repositorio.ingresar(it.usuario, it.contrasena, it.dispositivo).desbloqueando(c) }, ::validarIngreso)
            }
            PantallaIngreso(vm, aviso) { nav.navigate(Ruta.Invitacion) }
        }
        composable<Ruta.Invitacion> {
            val vm = viewModel {
                FormularioViewModel(
                    { c.repositorio.usarInvitacion(it.codigo, it.usuario, it.contrasena, it.dispositivo).desbloqueando(c) },
                    ::validarInvitacion,
                )
            }
            PantallaInvitacion(vm) { nav.popBackStack() }
        }
    }
}


/** Quien acaba de escribir su contraseña no necesita desbloquear de nuevo. */
private fun Resultado<Unit>.desbloqueando(c: Contenedor): Resultado<Unit> =
    also { if (it is Resultado.Ok) c.politica.desbloquear() }
