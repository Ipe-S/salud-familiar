package cl.familia.salud

import android.app.Application
import android.content.Context
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import cl.familia.salud.sesion.AlmacenKeystore
import cl.familia.salud.sesion.Cifrador
import cl.familia.salud.sesion.Tokens
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.annotation.Config

/** Robolectric no trae el Android Keystore: se reemplaza el cifrador y se prueba el almacenamiento. */
private class CifradorDePrueba : Cifrador {
    override fun cifrar(texto: String) = "cifrado:" + texto.reversed()
    override fun descifrar(cifrado: String) = cifrado.removePrefix("cifrado:").reversed().also {
        require(cifrado.startsWith("cifrado:"))
    }
}

@RunWith(AndroidJUnit4::class)
@Config(application = Application::class)
class AlmacenKeystoreTest {
    private val contexto = ApplicationProvider.getApplicationContext<Context>()
    private val prefs = contexto.getSharedPreferences("sesion", Context.MODE_PRIVATE)
    private val almacen = AlmacenKeystore(contexto, CifradorDePrueba())
    private val tokens = Tokens("acceso-secreto", "renovacion-secreta", "dispositivo-1")

    @Test
    fun `guarda y recupera la sesion`() {
        almacen.guardar(tokens)
        assertEquals(tokens, AlmacenKeystore(contexto, CifradorDePrueba()).leer())
    }

    @Test
    fun `los tokens no quedan en texto plano`() {
        almacen.guardar(tokens)
        val guardado = prefs.all.values.joinToString()
        assertFalse(guardado.contains("acceso-secreto"))
        assertFalse(guardado.contains("renovacion-secreta"))
    }

    @Test
    fun `datos dañados se descartan`() {
        prefs.edit().putString("tokens", "otra-cosa").commit()
        assertNull(almacen.leer())
        assertEquals(emptyMap<String, Any>(), prefs.all)
    }

    @Test
    fun `borrar elimina la sesion`() {
        almacen.guardar(tokens)
        almacen.borrar()
        assertNull(almacen.leer())
    }
}
