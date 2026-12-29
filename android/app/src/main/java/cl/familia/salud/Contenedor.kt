package cl.familia.salud

import android.app.Application
import android.content.Context
import androidx.lifecycle.DefaultLifecycleObserver
import androidx.lifecycle.LifecycleOwner
import androidx.lifecycle.ProcessLifecycleOwner
import androidx.lifecycle.lifecycleScope
import cl.familia.salud.alarmas.Push
import cl.familia.salud.alarmas.Silencio
import cl.familia.salud.alarmas.Notificador
import cl.familia.salud.alarmas.crearCanalAvisos
import cl.familia.salud.alarmas.ProgramadorAlarmas
import cl.familia.salud.alarmas.TrabajoSincronizacion
import cl.familia.salud.alarmas.Despertador
import cl.familia.salud.alarmas.crearCanales
import cl.familia.salud.alarmas.planificar
import cl.familia.salud.bloqueo.PoliticaBloqueo
import cl.familia.salud.datos.Repositorio
import cl.familia.salud.datos.local.BaseLocal
import cl.familia.salud.datos.local.RegistroTomas
import cl.familia.salud.datos.local.ResultadoSincronizacion
import cl.familia.salud.datos.local.Sincronizador
import cl.familia.salud.red.clienteConSesion
import cl.familia.salud.red.renovadorRemoto
import cl.familia.salud.sesion.AlmacenKeystore
import cl.familia.salud.sesion.AlmacenSesion
import cl.familia.salud.sesion.CifradorKeystore
import cl.familia.salud.sesion.GestorSesion
import java.time.Instant
import kotlinx.coroutines.launch
import kotlinx.coroutines.runBlocking

class Contenedor(
    private val contexto: Context,
    baseUrl: String = BuildConfig.API_URL,
    val almacen: AlmacenSesion = AlmacenKeystore(contexto),
    val politica: PoliticaBloqueo = PoliticaBloqueo(),
    private val abrirBase: () -> BaseLocal = { BaseLocal.abrir(contexto, CifradorKeystore("salud_familiar_base")) },
) {
    val configurado = baseUrl.isNotBlank()
    private val url = baseUrl.ifBlank { "https://servidor-no-configurado.invalid/" }
    val gestor = GestorSesion(almacen, renovadorRemoto(url)) { borrarDatosLocales() }
    val repositorio = Repositorio(url, gestor)
    private val alarmas = ProgramadorAlarmas(contexto)
    private var _base: BaseLocal? = null
    private var _sincronizador: Sincronizador? = null

    @get:Synchronized
    val base: BaseLocal get() = _base ?: abrirBase().also { _base = it }

    @get:Synchronized
    val sincronizador: Sincronizador
        get() = _sincronizador ?: Sincronizador(base, url, clienteConSesion(gestor),
            alGuardarPreferencias = { Silencio.guardar(contexto, it) },
            alRecibirAvisos = { Notificador.mostrar(contexto, it) }).also { _sincronizador = it }

    val tomas: RegistroTomas get() = RegistroTomas(base, sincronizador)

    suspend fun sincronizar(): ResultadoSincronizacion =
        sincronizador.sincronizar().also { if (it != ResultadoSincronizacion.SinConexion) reprogramarAlarmas() }

    suspend fun reprogramarAlarmas() {
        if (!gestor.activa.value) return
        val dao = base.dao()
        val meds = dao.medicamentosActivos().map(Sincronizador::tratamiento)
        val registradas = meds.flatMap { dao.tomas(it.id.toString()) }.associateBy { it.id }
        val nombres = dao.listaIntegrantes().associate { it.id to it.nombre }
        alarmas.programar(planificar(meds, registradas, emptyMap(), Instant.now(), nombres))
    }

    /** Al cerrar sesión o revocar el dispositivo: borra la copia local, su clave y las alarmas (spec offline-sync). */
    @Synchronized
    private fun borrarDatosLocales() {
        alarmas.cancelarTodas()
        TrabajoSincronizacion.cancelar(contexto)
        Despertador.cancelar(contexto)
        BaseLocal.eliminar(contexto, _base)
        java.io.File(contexto.cacheDir, "compartidos").deleteRecursively()
        listOf("silencio", "avisos_vistos", "diagnostico").forEach { contexto.getSharedPreferences(it, Context.MODE_PRIVATE).edit().clear().apply() }
        _base = null
        _sincronizador = null
    }

    fun envioPendientes(): Int = if (_base == null) 0 else runBlocking { base.dao().cantidadEnvios() }
}

class SaludApp : Application() {
    lateinit var contenedor: Contenedor
        private set

    /** Solo para pruebas. */
    internal fun reemplazarContenedor(nuevo: Contenedor) {
        contenedor = nuevo
    }

    override fun onCreate() {
        super.onCreate()
        contenedor = Contenedor(this)
        crearCanales(this)
        crearCanalAvisos(this)
        Push.iniciar(this)
        ProcessLifecycleOwner.get().lifecycleScope.launch {
            contenedor.gestor.activa.collect { activa ->
                if (activa) {
                    TrabajoSincronizacion.programar(this@SaludApp)
                    TrabajoSincronizacion.ahora(this@SaludApp)
                    Despertador.programar(this@SaludApp)
                    Push.registrar(this@SaludApp)
                }
            }
        }
        ProcessLifecycleOwner.get().lifecycle.addObserver(object : DefaultLifecycleObserver {
            override fun onStop(owner: LifecycleOwner) = contenedor.politica.alIrAlFondo()
            override fun onStart(owner: LifecycleOwner) = contenedor.politica.alVolver()
        })
    }
}

val Context.contenedor: Contenedor get() = (applicationContext as SaludApp).contenedor
