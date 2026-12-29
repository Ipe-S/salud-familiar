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
import androidx.navigation.NavType
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.currentBackStackEntryAsState
import androidx.navigation.compose.rememberNavController
import androidx.navigation.navArgument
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

private val ID = listOf(navArgument("id") { type = NavType.StringType })
private val PESTANAS = listOf("agenda" to "Agenda", "retiros" to "Retiros", "familia" to "Familia", "avisos" to "Avisos")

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
            PESTANAS.forEach { (ruta, nombre) ->
                NavigationBarItem(selected = actual?.destination?.route == ruta, onClick = {
                    nav.navigate(ruta) { popUpTo(nav.graph.startDestinationId); launchSingleTop = true }
                }, icon = {}, label = { Text(nombre) })
            }
        }
    }) { relleno ->
        Column(Modifier.padding(relleno)) {
            AdvertenciaPermisos { nav.navigate("avisos") }
            NavHost(nav, startDestination = "agenda") {
                composable("agenda") {
                    PantallaAgenda(dao, { textoResultado(c.sincronizar()) }, { nav.navigate("nueva-atencion") },
                        { nav.navigate("atencion/$it") }, { nav.navigate("pendientes") })
                }
                composable("atencion/{id}", arguments = ID) { e ->
                    val id = e.arguments?.getString("id").orEmpty()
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
                composable("nueva-atencion") {
                    PantallaNuevaAtencion(integrantes, { n ->
                        encolar("POST", "/integrantes/${n.integranteId}/atenciones", n.cuerpo, "Nueva atención: ${n.resumen}")
                    }, { nav.popBackStack() }) { id ->
                        (llamar { repo.atenciones.series(UUID.fromString(id)) } as? cl.familia.salud.datos.Resultado.Ok)?.valor
                            ?.filter { it.pendientes > 0 }?.map { it.id.toString() to textoSerie(it) }.orEmpty()
                    }
                }
                composable("series/{id}", arguments = ID) { e ->
                    val id = UUID.fromString(e.arguments?.getString("id"))
                    val i = integrantes.firstOrNull { it.id == id.toString() }
                    PantallaSeries(i?.nombre.orEmpty(), i?.acceso == "gestionar", { llamar { repo.atenciones.series(id) } },
                        { s -> llamar { repo.atenciones.crearSerie(id, s) } }) { nav.popBackStack() }
                }
                composable("retiros") { PantallaRetiros(dao, ::encolar) }
                composable("nueva-receta/{id}", arguments = ID) { e ->
                    val id = e.arguments?.getString("id").orEmpty()
                    PantallaNuevaReceta(dao, id, { cuerpo -> repo.archivos.pedirArchivo("/integrantes/$id/recetas", cuerpo).also { c.sincronizar() } }) {
                        nav.popBackStack()
                    }
                }
                composable("pendientes") {
                    PantallaPendientes(dao, { envio, cuerpo ->
                        dao.quitarEnvio(envio.id)
                        encolar(envio.metodo, envio.ruta, cuerpo, envio.descripcion)
                    }, { c.sincronizar() }) { nav.popBackStack() }
                }
                composable("avisos") {
                    PantallaEstadoAvisos({ nav.popBackStack() }, {
                        SeccionPreferencias({ llamar { repo.avisos.verPreferenciasAvisos() } }, { p ->
                            llamar { repo.avisos.guardarPreferenciasAvisos(p) }.also { if (it is cl.familia.salud.datos.Resultado.Ok) c.sincronizar() }
                        })
                    }, { ListaAvisos(dao) { a -> encolar("POST", "/avisos/${a.id}/leido", null, "Aviso leído") } })
                }
                rutasDocumentos(nav, c, { integrantes }, { documentoAbierto }, { documentoAbierto = it })
                composable("emergencia/{id}", arguments = ID) { e ->
                    val id = e.arguments?.getString("id").orEmpty()
                    val gestiona = integrantes.any { it.id == id && it.acceso == "gestionar" }
                    PantallaFichaEmergencia(dao, id, { nav.popBackStack() }, if (gestiona) ({ nav.navigate("editar-emergencia/$id") }) else null)
                }
                composable("editar-emergencia/{id}", arguments = ID) { e ->
                    val id = UUID.fromString(e.arguments?.getString("id"))
                    PantallaEditarFicha({ llamar { repo.emergencia.ver(id) } },
                        { d -> llamar { repo.emergencia.actualizar(id, d) }.also { c.sincronizar() } },
                        { llamar { repo.emergencia.confirmar(id) }.also { c.sincronizar() } },
                        { p -> llamar { repo.emergencia.pantallaBloqueada(id, p) }.also { c.sincronizar() } }) { nav.popBackStack() }
                }
                composable("familia") {
                    val vm = viewModel { CargaViewModel { llamar { repo.integrantes.listar() } } }
                    PantallaFamilia(vm, abrir = { nav.navigate("integrante/$it") }, dispositivos = { nav.navigate("dispositivos") },
                        cerrarSesion = { alcance.launch { salir = dao.cantidadEnvios() } })
                }
                composable("integrante/{id}", arguments = ID) { e ->
                    val id = UUID.fromString(e.arguments?.getString("id"))
                    val vm = viewModel { CargaViewModel { llamar { repo.integrantes.ficha(id) } } }
                    PantallaIntegrante(vm, verPermisos = { nav.navigate("permisos/$id") }, volver = { nav.popBackStack() },
                        verMedicamentos = { nav.navigate("medicamentos/$id") }, verEmergencia = { nav.navigate("emergencia/$id") },
                        acciones = listOf("Documentos" to { nav.navigate("documentos/$id") }, "Casos GES" to { nav.navigate("ges/$id") }, "Terapias" to { nav.navigate("series/$id") },
                            "Resumen para una consulta" to { nav.navigate("resumen/$id") },
                            "Exportar todos los datos" to { nav.navigate("exportar/$id") }))
                }
                composable("medicamentos/{id}", arguments = ID) { e ->
                    val id = e.arguments?.getString("id").orEmpty()
                    val i = integrantes.firstOrNull { it.id == id }
                    PantallaMedicamentos(dao, id, i?.nombre.orEmpty(), i?.acceso == "gestionar",
                        { med, toma, estado -> c.tomas.registrar(id, med, toma, estado, null); TrabajoSincronizacion.ahora(contexto) },
                        { nav.navigate("nuevo-tratamiento/$id") }, { nav.popBackStack() }, i?.ultimoContacto,
                        { nav.navigate("nueva-receta/$id") },
                        { med, cuerpo, que -> encolar("POST", "/integrantes/$id/medicamentos/$med/stock", cuerpo, que) },
                        { med, cuerpo, que -> encolar("POST", "/integrantes/$id/medicamentos/$med/estado", cuerpo, que) })
                }
                composable("nuevo-tratamiento/{id}", arguments = ID) { e ->
                    val id = UUID.fromString(e.arguments?.getString("id"))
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
                composable("permisos/{id}", arguments = ID) { e ->
                    val id = UUID.fromString(e.arguments?.getString("id"))
                    val vm = viewModel { CargaViewModel { cargarPermisos(repo, id) } }
                    PantallaPermisos(vm, otorgar = { cuenta, nivel -> llamar { repo.familia.otorgar(cuenta, id, PermisoNuevo(nivel)) } },
                        revocar = { cuenta -> llamar { repo.familia.revocar(cuenta, id) } }, volver = { nav.popBackStack() })
                }
                composable("dispositivos") {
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
