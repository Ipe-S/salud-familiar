package cl.familia.salud

import android.app.Application
import android.content.Context
import androidx.lifecycle.DefaultLifecycleObserver
import androidx.lifecycle.LifecycleOwner
import androidx.lifecycle.ProcessLifecycleOwner
import cl.familia.salud.bloqueo.PoliticaBloqueo
import cl.familia.salud.datos.Repositorio
import cl.familia.salud.red.renovadorRemoto
import cl.familia.salud.sesion.AlmacenKeystore
import cl.familia.salud.sesion.AlmacenSesion
import cl.familia.salud.sesion.GestorSesion

class Contenedor(
    contexto: Context,
    baseUrl: String = BuildConfig.API_URL,
    val almacen: AlmacenSesion = AlmacenKeystore(contexto),
    val politica: PoliticaBloqueo = PoliticaBloqueo(),
) {
    val configurado = baseUrl.isNotBlank()
    private val url = baseUrl.ifBlank { "https://servidor-no-configurado.invalid/" }
    val gestor = GestorSesion(almacen, renovadorRemoto(url))
    val repositorio = Repositorio(url, gestor)
}

class SaludApp : Application() {
    lateinit var contenedor: Contenedor
        private set

    override fun onCreate() {
        super.onCreate()
        contenedor = Contenedor(this)
        ProcessLifecycleOwner.get().lifecycle.addObserver(object : DefaultLifecycleObserver {
            override fun onStop(owner: LifecycleOwner) = contenedor.politica.alIrAlFondo()
            override fun onStart(owner: LifecycleOwner) = contenedor.politica.alVolver()
        })
    }
}

val Context.contenedor: Contenedor get() = (applicationContext as SaludApp).contenedor
