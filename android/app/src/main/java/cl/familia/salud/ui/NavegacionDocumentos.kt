package cl.familia.salud.ui

import androidx.navigation.NavController
import androidx.navigation.NavGraphBuilder
import androidx.navigation.NavType
import androidx.navigation.compose.composable
import androidx.navigation.navArgument
import cl.familia.salud.Contenedor
import cl.familia.salud.api.models.CasoNuevo
import cl.familia.salud.api.models.Documento
import cl.familia.salud.api.models.EtapaCambios
import cl.familia.salud.datos.llamar
import cl.familia.salud.datos.local.IntegranteLocal
import cl.familia.salud.ui.documentos.PantallaDocumento
import cl.familia.salud.ui.documentos.AccionesDocumento
import cl.familia.salud.ui.documentos.PantallaPapelera
import cl.familia.salud.api.models.Vinculo
import cl.familia.salud.ui.documentos.PantallaDocumentos
import cl.familia.salud.ui.documentos.PantallaExportacion
import cl.familia.salud.ui.documentos.PantallaNuevoDocumento
import cl.familia.salud.ui.documentos.PantallaResumen
import cl.familia.salud.ui.ges.PantallaCasosGes
import cl.familia.salud.ui.ges.PantallaNuevoCasoGes
import java.time.LocalDate
import java.util.UUID

private val ARG = listOf(navArgument("id") { type = NavType.StringType })

/** Documentos, GES, resumen y exportación de un integrante (cambio documentos-y-derechos). */
fun NavGraphBuilder.rutasDocumentos(
    nav: NavController,
    c: Contenedor,
    integrantes: () -> List<IntegranteLocal>,
    documentoAbierto: () -> Documento?,
    abrirDocumento: (Documento) -> Unit,
) {
    val repo = c.repositorio
    fun integrante(id: String) = integrantes().firstOrNull { it.id == id }
    fun volver() { nav.popBackStack() }

    composable("documentos/{id}", arguments = ARG) { e ->
        val id = e.arguments?.getString("id").orEmpty()
        val i = integrante(id)
        PantallaDocumentos({ texto -> llamar { repo.documentos.buscar(integranteId = UUID.fromString(id), texto = texto) } },
            i?.nombre.orEmpty(), if (i?.acceso == "gestionar") ({ nav.navigate("nuevo-documento/$id") }) else null,
            { d -> abrirDocumento(d); nav.navigate("documento") }, ::volver,
            if (i?.acceso == "gestionar") ({ nav.navigate("papelera/$id") }) else null)
    }
    composable("nuevo-documento/{id}", arguments = ARG) { e ->
        PantallaNuevoDocumento(repo.archivos, e.arguments?.getString("id").orEmpty(), ::volver, ::volver)
    }
    composable("documento") {
        documentoAbierto()?.let { d ->
            val gestiona = integrante(d.integranteId.toString())?.acceso == "gestionar"
            PantallaDocumento(repo.archivos, d, ::volver, if (!gestiona) null else ({
                AccionesDocumento(d, c.base.dao(),
                    { atencion -> llamar { repo.documentos.vincular(d.id, d.integranteId, Vinculo(Vinculo.Tipo.atencion, UUID.fromString(atencion))) } },
                    { llamar { repo.documentos.eliminar(d.id, d.integranteId) } }, ::volver)
            }))
        }
    }
    composable("papelera/{id}", arguments = ARG) { e ->
        val id = UUID.fromString(e.arguments?.getString("id"))
        PantallaPapelera({ llamar { repo.documentos.buscar(integranteId = id, papelera = true) } },
            { d -> llamar { repo.documentos.restaurar(d.id, d.integranteId) } }, ::volver)
    }
    composable("ges/{id}", arguments = ARG) { e ->
        val id = UUID.fromString(e.arguments?.getString("id"))
        val i = integrante(id.toString())
        PantallaCasosGes(
            { llamar { repo.ges.casos(id) } }, i?.nombre.orEmpty(), i?.acceso == "gestionar", { nav.navigate("nuevo-ges/$id") },
            { caso, etapa -> llamar { repo.ges.agregarEtapa(caso.id, id, etapa) } },
            { caso, etapa -> llamar { repo.ges.actualizarEtapa(caso.id, UUID.fromString(etapa), id, EtapaCambios(cumplida = LocalDate.now())) } },
            ::volver)
    }
    composable("nuevo-ges/{id}", arguments = ARG) { e ->
        val id = UUID.fromString(e.arguments?.getString("id"))
        PantallaNuevoCasoGes({ llamar { repo.ges.verCatalogo() } },
            { numero, aseguradora, prestador -> llamar { repo.ges.crearCaso(id, CasoNuevo(numero, aseguradora = aseguradora, prestador = prestador)) } },
            ::volver)
    }
    composable("resumen/{id}", arguments = ARG) { e ->
        val id = e.arguments?.getString("id").orEmpty()
        PantallaResumen(repo.archivos, id, integrante(id)?.nombre.orEmpty(), ::volver)
    }
    composable("exportar/{id}", arguments = ARG) { e ->
        val id = e.arguments?.getString("id").orEmpty()
        PantallaExportacion(repo.archivos, id, integrante(id)?.nombre.orEmpty(), ::volver)
    }
}
