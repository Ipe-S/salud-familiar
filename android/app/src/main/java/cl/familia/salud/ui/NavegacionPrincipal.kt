package cl.familia.salud.ui

import androidx.compose.runtime.Composable
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.ui.Modifier
import androidx.lifecycle.viewmodel.compose.viewModel
import androidx.navigation.NavType
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.rememberNavController
import androidx.navigation.navArgument
import cl.familia.salud.Contenedor
import cl.familia.salud.api.models.PermisoNuevo
import cl.familia.salud.datos.llamar
import cl.familia.salud.ui.familia.PantallaDispositivos
import cl.familia.salud.ui.familia.PantallaFamilia
import cl.familia.salud.ui.familia.PantallaIntegrante
import cl.familia.salud.ui.familia.PantallaPermisos
import cl.familia.salud.ui.familia.cargarPermisos
import java.util.UUID
import kotlinx.coroutines.launch

private val ID = listOf(navArgument("id") { type = NavType.StringType })

@Composable
fun NavegacionPrincipal(c: Contenedor, modifier: Modifier) {
    val nav = rememberNavController()
    val repo = c.repositorio
    val alcance = rememberCoroutineScope()
    NavHost(nav, startDestination = "familia", modifier = modifier) {
        composable("familia") {
            val vm = viewModel { CargaViewModel { llamar { repo.integrantes.listar() } } }
            PantallaFamilia(
                vm,
                abrir = { nav.navigate("integrante/$it") },
                dispositivos = { nav.navigate("dispositivos") },
                cerrarSesion = { alcance.launch { repo.salir() } },
            )
        }
        composable("integrante/{id}", arguments = ID) { entrada ->
            val id = UUID.fromString(entrada.arguments?.getString("id"))
            val vm = viewModel { CargaViewModel { llamar { repo.integrantes.ficha(id) } } }
            PantallaIntegrante(vm, verPermisos = { nav.navigate("permisos/$id") }, volver = { nav.popBackStack() })
        }
        composable("permisos/{id}", arguments = ID) { entrada ->
            val id = UUID.fromString(entrada.arguments?.getString("id"))
            val vm = viewModel { CargaViewModel { cargarPermisos(repo, id) } }
            PantallaPermisos(
                vm,
                otorgar = { cuenta, nivel -> llamar { repo.familia.otorgar(cuenta, id, PermisoNuevo(nivel)) } },
                revocar = { cuenta -> llamar { repo.familia.revocar(cuenta, id) } },
                volver = { nav.popBackStack() },
            )
        }
        composable("dispositivos") {
            val vm = viewModel { CargaViewModel { llamar { repo.cuentas.dispositivos() } } }
            PantallaDispositivos(
                vm,
                revocar = { d -> llamar { repo.cuentas.revocarDispositivo(d) } },
                cerrarEste = { alcance.launch { repo.salir() } },
                volver = { nav.popBackStack() },
            )
        }
    }
}
