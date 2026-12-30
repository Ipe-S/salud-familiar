package cl.familia.salud.ui

import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.produceState
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.lifecycle.viewmodel.compose.viewModel
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.toRoute
import androidx.navigation.NavDestination.Companion.hasRoute
import androidx.navigation.NavDestination.Companion.hierarchy
import androidx.navigation.NavGraph.Companion.findStartDestination
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.DateRange
import androidx.compose.material.icons.filled.Notifications
import androidx.compose.material.icons.filled.Person
import androidx.compose.material.icons.filled.ShoppingCart
import androidx.compose.material3.Icon
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.navigation.compose.currentBackStackEntryAsState
import androidx.navigation.compose.rememberNavController
import cl.familia.salud.Contenedor
import cl.familia.salud.alarmas.TrabajoSincronizacion
import cl.familia.salud.api.models.PermisoNuevo
import cl.familia.salud.api.models.TratamientoNuevo
import cl.familia.salud.datos.llamar
import cl.familia.salud.datos.map
import cl.familia.salud.datos.local.ResultadoSincronizacion
import cl.familia.salud.ui.agenda.PantallaAgenda
import cl.familia.salud.ui.agenda.PantallaAtencion
import cl.familia.salud.ui.agenda.PantallaNuevaAtencion
import cl.familia.salud.ui.agenda.PantallaSeries
import cl.familia.salud.ui.agenda.ElegirAcompanante
import kotlinx.coroutines.launch
import cl.familia.salud.ui.agenda.textoSerie
import cl.familia.salud.ui.avisos.AdvertenciaPermisos
import cl.familia.salud.ui.avisos.PantallaEstadoAvisos
import cl.familia.salud.ui.avisos.SeccionPreferencias
import cl.familia.salud.ui.avisos.ListaAvisos
import cl.familia.salud.ui.emergencia.PantallaFichaEmergencia
import cl.familia.salud.ui.emergencia.PantallaEditarFicha
import cl.familia.salud.ui.familia.PantallaDispositivos
import cl.familia.salud.ui.familia.PantallaFamilia
import cl.familia.salud.ui.familia.PantallaIntegrante
import cl.familia.salud.ui.familia.PantallaPermisos
import cl.familia.salud.ui.familia.cargarPermisos
import cl.familia.salud.ui.medicamentos.PantallaMedicamentos
import cl.familia.salud.ui.medicamentos.PantallaNuevoTratamiento
import cl.familia.salud.ui.pendientes.PantallaPendientes
import cl.familia.salud.ui.retiros.PantallaRetiros
import cl.familia.salud.ui.retiros.PantallaNuevaReceta
import java.util.UUID
import kotlinx.coroutines.launch

private data class Pestana(val ruta: Any, val nombre: String, val icono: ImageVector)

private val PESTANAS = listOf(
    Pestana(Ruta.Agenda, "Agenda", Icons.Filled.DateRange), Pestana(Ruta.Retiros, "Retiros", Icons.Filled.ShoppingCart),
    Pestana(Ruta.Familia, "Familia", Icons.Filled.Person), Pestana(Ruta.Avisos, "Avisos", Icons.Filled.Notifications),
)

fun textoResultado(r: ResultadoSincronizacion): String? = when (r) {
    is ResultadoSincronizacion.Lista -> if (r.conflictos > 0) "Hay ${r.conflictos} cambio(s) por revisar." else null
    ResultadoSincronizacion.SinConexion -> "No se pudo conectar con el servidor de la casa. Revisa que la red privada esté activa."
    ResultadoSincronizacion.SesionCerrada -> "Tu sesión se cerró. Vuelve a ingresar."
}

@Composable
fun NavegacionPrincipal(c: Contenedor, modifier: Modifier) {
    val nav = rememberNavController()
    val repo = c.repositorio
    val alcanceNav = androidx.compose.runtime.rememberCoroutineScope()
    val dao = c.base.dao()
    val contexto = LocalContext.current
    val alcance = rememberCoroutineScope()
    var salir by remember { mutableIntStateOf(-1) }
    var documentoAbierto by remember { mutableStateOf<cl.familia.salud.api.models.Documento?>(null) }
    val miIntegrante by androidx.compose.runtime.produceState<String?>(null) {
        value = (llamar { repo.cuentas.cuentaActual() } as? cl.familia.salud.datos.Resultado.Ok)?.valor?.integranteId?.toString()
    }
    val actual by nav.currentBackStackEntryAsState()
    val integrantes by dao.integrantes().collectAsState(emptyList())
    suspend fun encolar(metodo: String, ruta: String, cuerpo: String?, descripcion: String) {
        c.sincronizador.encolar(metodo, ruta, cuerpo, descripcion)
        TrabajoSincronizacion.ahora(contexto)
    }
    Scaffold(modifier, contentWindowInsets = WindowInsets(0), bottomBar = {
        NavigationBar(windowInsets = WindowInsets(0)) {
            PESTANAS.forEach { p ->
                NavigationBarItem(
                    selected = actual?.destination?.hierarchy?.any { it.hasRoute(p.ruta::class) } == true,
                    onClick = { nav.navigate(p.ruta) { popUpTo(nav.graph.findStartDestination().id) { saveState = true }; launchSingleTop = true; restoreState = true } },
                    icon = { Icon(p.icono, contentDescription = null) }, label = { Text(p.nombre) },
                )
            }
        }
    }) { relleno ->
        Column(Modifier.padding(relleno)) {
            AdvertenciaPermisos { nav.navigate(Ruta.Avisos) }
            NavHost(nav, startDestination = Ruta.Agenda) {
                composable<Ruta.Agenda> {
                    PantallaAgenda(dao, { textoResultado(c.sincronizar()) }, { nav.navigate(Ruta.NuevaAtencion) },
                        { nav.navigate(Ruta.Atencion("$it")) }, { nav.navigate(Ruta.Pendientes) })
                }
                composable<Ruta.Atencion> { e ->
                    val id = e.toRoute<Ruta.Atencion>().id
                    val local by produceState<cl.familia.salud.datos.local.AtencionLocal?>(null, id) {
                        value = dao.atenciones().firstOrNull { it.id == id }
                    }
                    val gestiona = integrantes.any { it.id == local?.integranteId && it.acceso == "gestionar" }
                    PantallaAtencion(local, gestiona, ::encolar, { nav.popBackStack() }, local?.integranteId == miIntegrante) { a ->
                        ElegirAcompanante(a, { llamar { repo.familia.cuentasFamilia() } }, { cuerpo ->
                            repo.archivos.enviarJson("PUT", "/integrantes/${a.integranteId}/atenciones/${a.id}/acompanante", cuerpo)
                        }) { alcanceNav.launch { c.sincronizar() } }
                    }
                }
                composable<Ruta.NuevaAtencion> {
                    PantallaNuevaAtencion(integrantes, { n ->
                        encolar("POST", "/integrantes/${n.integranteId}/atenciones", n.cuerpo, "Nueva atención: ${n.resumen}")
                    }, { nav.popBackStack() }) { id ->
                        (llamar { repo.atenciones.series(UUID.fromString(id)) } as? cl.familia.salud.datos.Resultado.Ok)?.valor
                            ?.filter { it.pendientes > 0 }?.map { it.id.toString() to textoSerie(it) }.orEmpty()
                    }
                }
                composable<Ruta.Series> { e ->
                    val id = UUID.fromString(e.toRoute<Ruta.Series>().id)
                    val i = integrantes.firstOrNull { it.id == id.toString() }
                    PantallaSeries(i?.nombre.orEmpty(), i?.acceso == "gestionar", { llamar { repo.atenciones.series(id) } },
                        { s -> llamar { repo.atenciones.crearSerie(id, s) } }) { nav.popBackStack() }
                }
                composable<Ruta.Retiros> { PantallaRetiros(dao, ::encolar) }
                composable<Ruta.NuevaReceta> { e ->
                    val id = e.toRoute<Ruta.NuevaReceta>().id
                    PantallaNuevaReceta(dao, id, { cuerpo -> repo.archivos.pedirArchivo("/integrantes/$id/recetas", cuerpo).also { c.sincronizar() } }) {
                        nav.popBackStack()
                    }
                }
                composable<Ruta.Pendientes> {
                    PantallaPendientes(dao, { envio, cuerpo ->
                        dao.quitarEnvio(envio.id)
                        encolar(envio.metodo, envio.ruta, cuerpo, envio.descripcion)
                    }, { c.sincronizar() }) { nav.popBackStack() }
                }
                composable<Ruta.Avisos> {
                    PantallaEstadoAvisos({ nav.popBackStack() }, {
                        SeccionPreferencias({ llamar { repo.avisos.verPreferenciasAvisos() } }, { p ->
                            llamar { repo.avisos.guardarPreferenciasAvisos(p) }.also { if (it is cl.familia.salud.datos.Resultado.Ok) c.sincronizar() }
                        })
                    }, { ListaAvisos(dao) { a -> encolar("POST", "/avisos/${a.id}/leido", null, "Aviso leído") } })
                }
                rutasDocumentos(nav, c, { integrantes }, { documentoAbierto }, { documentoAbierto = it })
                composable<Ruta.Emergencia> { e ->
                    val id = e.toRoute<Ruta.Emergencia>().id
                    val gestiona = integrantes.any { it.id == id && it.acceso == "gestionar" }
                    PantallaFichaEmergencia(dao, id, { nav.popBackStack() }, if (gestiona) ({ nav.navigate(Ruta.EditarEmergencia("$id")) }) else null)
                }
                composable<Ruta.EditarEmergencia> { e ->
                    val id = UUID.fromString(e.toRoute<Ruta.EditarEmergencia>().id)
                    PantallaEditarFicha({ llamar { repo.emergencia.ver(id) } },
                        { d -> llamar { repo.emergencia.actualizar(id, d) }.also { c.sincronizar() } },
                        { llamar { repo.emergencia.confirmar(id) }.also { c.sincronizar() } },
                        { p -> llamar { repo.emergencia.pantallaBloqueada(id, p) }.also { c.sincronizar() } }) { nav.popBackStack() }
                }
                composable<Ruta.Familia> {
                    val vm = viewModel { CargaViewModel { llamar { repo.integrantes.listar() } } }
                    PantallaFamilia(vm, abrir = { nav.navigate(Ruta.Integrante("$it")) }, dispositivos = { nav.navigate(Ruta.Dispositivos) },
                        cerrarSesion = { alcance.launch { salir = dao.cantidadEnvios() } })
                }
                composable<Ruta.Integrante> { e ->
                    val id = UUID.fromString(e.toRoute<Ruta.Integrante>().id)
                    val vm = viewModel { CargaViewModel { llamar { repo.integrantes.ficha(id) } } }
                    PantallaIntegrante(vm, verPermisos = { nav.navigate(Ruta.Permisos("$id")) }, volver = { nav.popBackStack() },
                        verMedicamentos = { nav.navigate(Ruta.Medicamentos("$id")) }, verEmergencia = { nav.navigate(Ruta.Emergencia("$id")) },
                        acciones = listOf("Documentos" to { nav.navigate(Ruta.Documentos("$id")) }, "Casos GES" to { nav.navigate(Ruta.Ges("$id")) }, "Terapias" to { nav.navigate(Ruta.Series("$id")) },
                            "Resumen para una consulta" to { nav.navigate(Ruta.Resumen("$id")) },
                            "Exportar todos los datos" to { nav.navigate(Ruta.Exportar("$id")) }))
                }
                composable<Ruta.Medicamentos> { e ->
                    val id = e.toRoute<Ruta.Medicamentos>().id
                    val i = integrantes.firstOrNull { it.id == id }
                    PantallaMedicamentos(dao, id, i?.nombre.orEmpty(), i?.acceso == "gestionar",
                        { med, toma, estado -> c.tomas.registrar(id, med, toma, estado, null); TrabajoSincronizacion.ahora(contexto) },
                        { nav.navigate(Ruta.NuevoTratamiento("$id")) }, { nav.popBackStack() }, i?.ultimoContacto,
                        { nav.navigate(Ruta.NuevaReceta("$id")) },
                        { med, cuerpo, que -> encolar("POST", "/integrantes/$id/medicamentos/$med/stock", cuerpo, que) },
                        { med, cuerpo, que -> encolar("POST", "/integrantes/$id/medicamentos/$med/estado", cuerpo, que) })
                }
                composable<Ruta.NuevoTratamiento> { e ->
                    val id = UUID.fromString(e.toRoute<Ruta.NuevoTratamiento>().id)
                    PantallaNuevoTratamiento(integrantes.firstOrNull { it.id == id.toString() }?.nombre.orEmpty(),
                        resumir = { d -> llamar { repo.medicamentos.resumenMedicamento(id, d) }.map { it.resumen } },
                        guardar = { d ->
                            llamar {
                                repo.medicamentos.crearMedicamento(id, TratamientoNuevo(d.nombre, d.dosis, d.horario, d.inicio,
                                    presentacion = d.presentacion, critico = d.critico, indicaciones = d.indicaciones,
                                    termino = d.termino, permanente = d.permanente, confirmado = true))
                            }.also { c.sincronizar() }
                        }) { nav.popBackStack() }
                }
                composable<Ruta.Permisos> { e ->
                    val id = UUID.fromString(e.toRoute<Ruta.Permisos>().id)
                    val vm = viewModel { CargaViewModel { cargarPermisos(repo, id) } }
                    PantallaPermisos(vm, otorgar = { cuenta, nivel -> llamar { repo.familia.otorgar(cuenta, id, PermisoNuevo(nivel)) } },
                        revocar = { cuenta -> llamar { repo.familia.revocar(cuenta, id) } }, volver = { nav.popBackStack() })
                }
                composable<Ruta.Dispositivos> {
                    val vm = viewModel { CargaViewModel { llamar { repo.cuentas.dispositivos() } } }
                    PantallaDispositivos(vm, revocar = { d -> llamar { repo.cuentas.revocarDispositivo(d) } },
                        cerrarEste = { alcance.launch { salir = dao.cantidadEnvios() } }, volver = { nav.popBackStack() })
                }
            }
        }
    }
    when {
        salir == 0 -> { salir = -1; alcance.launch { repo.salir() } }
        salir > 0 -> Confirmar(
            "Hay $salir cambio(s) sin enviar. Si cierras la sesión ahora se perderán. Conéctate a la red de la casa y sincroniza antes.",
            "Cerrar igual", { salir = -1; alcance.launch { repo.salir() } }, { salir = -1; alcance.launch { c.sincronizar() } },
        )
    }
}
