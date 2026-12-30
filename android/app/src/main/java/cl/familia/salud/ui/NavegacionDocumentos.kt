package cl.familia.salud.ui

import androidx.navigation.NavController
import androidx.navigation.NavGraphBuilder
import androidx.navigation.compose.composable
import androidx.navigation.toRoute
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

    composable<Ruta.Documentos> { e ->
        val id = e.toRoute<Ruta.Documentos>().id
        val i = integrante(id)
        PantallaDocumentos({ texto -> llamar { repo.documentos.buscar(integranteId = UUID.fromString(id), texto = texto) } },
            i?.nombre.orEmpty(), if (i?.acceso == "gestionar") ({ nav.navigate(Ruta.NuevoDocumento("$id")) }) else null,
            { d -> abrirDocumento(d); nav.navigate(Ruta.Documento) }, ::volver,
            if (i?.acceso == "gestionar") ({ nav.navigate(Ruta.Papelera("$id")) }) else null)
    }
    composable<Ruta.NuevoDocumento> { e ->
        PantallaNuevoDocumento(repo.archivos, e.toRoute<Ruta.NuevoDocumento>().id, ::volver, ::volver)
    }
    composable<Ruta.Documento> {
        documentoAbierto()?.let { d ->
            val gestiona = integrante(d.integranteId.toString())?.acceso == "gestionar"
            PantallaDocumento(repo.archivos, d, ::volver, if (!gestiona) null else ({
                AccionesDocumento(d, c.base.dao(),
                    { atencion -> llamar { repo.documentos.vincular(d.id, d.integranteId, Vinculo(Vinculo.Tipo.atencion, UUID.fromString(atencion))) } },
                    { llamar { repo.documentos.eliminar(d.id, d.integranteId) } }, ::volver)
            }))
        }
    }
    composable<Ruta.Papelera> { e ->
        val id = UUID.fromString(e.toRoute<Ruta.Papelera>().id)
        PantallaPapelera({ llamar { repo.documentos.buscar(integranteId = id, papelera = true) } },
            { d -> llamar { repo.documentos.restaurar(d.id, d.integranteId) } }, ::volver)
    }
    composable<Ruta.Ges> { e ->
        val id = UUID.fromString(e.toRoute<Ruta.Ges>().id)
        val i = integrante(id.toString())
        PantallaCasosGes(
            { llamar { repo.ges.casos(id) } }, i?.nombre.orEmpty(), i?.acceso == "gestionar", { nav.navigate(Ruta.NuevoGes("$id")) },
            { caso, etapa -> llamar { repo.ges.agregarEtapa(caso.id, id, etapa) } },
            { caso, etapa -> llamar { repo.ges.actualizarEtapa(caso.id, UUID.fromString(etapa), id, EtapaCambios(cumplida = LocalDate.now())) } },
            ::volver)
    }
    composable<Ruta.NuevoGes> { e ->
        val id = UUID.fromString(e.toRoute<Ruta.NuevoGes>().id)
        PantallaNuevoCasoGes({ llamar { repo.ges.verCatalogo() } },
            { numero, aseguradora, prestador -> llamar { repo.ges.crearCaso(id, CasoNuevo(numero, aseguradora = aseguradora, prestador = prestador)) } },
            ::volver)
    }
    composable<Ruta.Resumen> { e ->
        val id = e.toRoute<Ruta.Resumen>().id
        PantallaResumen(repo.archivos, id, integrante(id)?.nombre.orEmpty(), ::volver)
    }
    composable<Ruta.Exportar> { e ->
        val id = e.toRoute<Ruta.Exportar>().id
        PantallaExportacion(repo.archivos, id, integrante(id)?.nombre.orEmpty(), ::volver)
    }
}
