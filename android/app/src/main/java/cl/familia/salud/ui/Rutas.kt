package cl.familia.salud.ui

import kotlinx.serialization.Serializable

/**
 * Destinos de la app con tipos (Navigation Compose 2.8): el compilador revisa cada destino y sus argumentos,
 * en vez de armar rutas de texto como "medicamentos/{id}". El argumento es el id del integrante o de la atención.
 */
object Ruta {
    @Serializable data object Ingreso
    @Serializable data object Invitacion

    @Serializable data object Agenda
    @Serializable data class Atencion(val id: String)
    @Serializable data object NuevaAtencion
    @Serializable data class Series(val id: String)
    @Serializable data object Pendientes

    @Serializable data object Retiros
    @Serializable data class NuevaReceta(val id: String)

    @Serializable data object Avisos

    @Serializable data object Familia
    @Serializable data class Integrante(val id: String)
    @Serializable data class Permisos(val id: String)
    @Serializable data object Dispositivos
    @Serializable data class Emergencia(val id: String)
    @Serializable data class EditarEmergencia(val id: String)
    @Serializable data class Medicamentos(val id: String)
    @Serializable data class NuevoTratamiento(val id: String)

    @Serializable data class Documentos(val id: String)
    @Serializable data class NuevoDocumento(val id: String)
    @Serializable data object Documento
    @Serializable data class Papelera(val id: String)
    @Serializable data class Ges(val id: String)
    @Serializable data class NuevoGes(val id: String)
    @Serializable data class Resumen(val id: String)
    @Serializable data class Exportar(val id: String)
}
