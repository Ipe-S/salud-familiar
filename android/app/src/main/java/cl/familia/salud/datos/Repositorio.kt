package cl.familia.salud.datos

import cl.familia.salud.api.apis.CuentasApi
import cl.familia.salud.api.apis.FamiliaApi
import cl.familia.salud.api.apis.IntegrantesApi
import cl.familia.salud.api.apis.MedicamentosApi
import cl.familia.salud.api.apis.DocumentosApi
import cl.familia.salud.api.apis.GesApi
import cl.familia.salud.api.apis.EmergenciaApi
import cl.familia.salud.api.apis.AvisosApi
import cl.familia.salud.api.apis.AtencionesApi
import cl.familia.salud.api.apis.SaludApi
import cl.familia.salud.api.models.Ingreso
import cl.familia.salud.api.models.InvitacionUso
import cl.familia.salud.api.models.Sesion
import cl.familia.salud.red.clienteBase
import cl.familia.salud.red.clienteConSesion
import cl.familia.salud.red.retrofit
import cl.familia.salud.sesion.GestorSesion
import cl.familia.salud.sesion.Tokens

class Repositorio(baseUrl: String, val gestor: GestorSesion) {
    private val publico = retrofit(baseUrl, clienteBase().build())
    private val privado = retrofit(baseUrl, clienteConSesion(gestor))

    private val cuentasPublicas = publico.create(CuentasApi::class.java)
    private val invitaciones = publico.create(FamiliaApi::class.java)
    val cuentas: CuentasApi = privado.create(CuentasApi::class.java)
    val familia: FamiliaApi = privado.create(FamiliaApi::class.java)
    val integrantes: IntegrantesApi = privado.create(IntegrantesApi::class.java)
    val salud: SaludApi = privado.create(SaludApi::class.java)
    val medicamentos: MedicamentosApi = privado.create(MedicamentosApi::class.java)
    val atenciones: AtencionesApi = privado.create(AtencionesApi::class.java)
    val documentos: DocumentosApi = privado.create(DocumentosApi::class.java)
    val ges: GesApi = privado.create(GesApi::class.java)
    val emergencia: EmergenciaApi = privado.create(EmergenciaApi::class.java)
    val avisos: AvisosApi = privado.create(AvisosApi::class.java)
    val archivos = Archivos(baseUrl, clienteConSesion(gestor))

    private fun Sesion.tokens() = Tokens(tokenAcceso, tokenRenovacion, dispositivoId.toString())

    suspend fun ingresar(usuario: String, contrasena: String, dispositivo: String): Resultado<Unit> =
        llamar { cuentasPublicas.ingresar(Ingreso(usuario.trim(), contrasena, dispositivo.trim())) }
            .map { gestor.iniciar(it.tokens()) }

    suspend fun usarInvitacion(codigo: String, usuario: String, contrasena: String, dispositivo: String): Resultado<Unit> =
        llamar { invitaciones.usarInvitacion(InvitacionUso(codigo.trim(), usuario.trim(), contrasena, dispositivo.trim())) }
            .map { gestor.iniciar(it.tokens()) }

    /** Cierra la sesión en el servidor si hay conexión; localmente se cierra siempre. */
    suspend fun salir() {
        llamar { cuentas.salir() }
        gestor.cerrar()
    }
}
