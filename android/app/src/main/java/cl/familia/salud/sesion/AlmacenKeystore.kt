package cl.familia.salud.sesion

import android.content.Context
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import android.util.Base64
import java.security.KeyStore
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec

interface Cifrador {
    fun cifrar(texto: String): String
    fun descifrar(cifrado: String): String
}

/**
 * Clave AES-256 que nunca sale del Android Keystore. No exige desbloqueo biométrico para usarse,
 * para que las alarmas de medicamentos funcionen con la app bloqueada; el bloqueo protege la interfaz.
 */
class CifradorKeystore(private val alias: String = "salud_familiar_sesion") : Cifrador {
    private fun clave(): SecretKey {
        val almacen = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }
        (almacen.getKey(alias, null) as? SecretKey)?.let { return it }
        val generador = KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore")
        generador.init(
            KeyGenParameterSpec.Builder(alias, KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT)
                .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
                .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
                .setKeySize(256)
                .build()
        )
        return generador.generateKey()
    }

    override fun cifrar(texto: String): String {
        val cipher = Cipher.getInstance("AES/GCM/NoPadding").apply { init(Cipher.ENCRYPT_MODE, clave()) }
        return Base64.encodeToString(cipher.iv + cipher.doFinal(texto.toByteArray()), Base64.NO_WRAP)
    }

    override fun descifrar(cifrado: String): String {
        val datos = Base64.decode(cifrado, Base64.NO_WRAP)
        val cipher = Cipher.getInstance("AES/GCM/NoPadding")
        cipher.init(Cipher.DECRYPT_MODE, clave(), GCMParameterSpec(128, datos, 0, 12))
        return String(cipher.doFinal(datos, 12, datos.size - 12))
    }
}

class AlmacenKeystore(contexto: Context, private val cifrador: Cifrador = CifradorKeystore()) : AlmacenSesion {
    private val prefs = contexto.getSharedPreferences("sesion", Context.MODE_PRIVATE)

    override fun leer(): Tokens? {
        val guardado = prefs.getString(CLAVE, null) ?: return null
        val partes = runCatching { cifrador.descifrar(guardado).split('\n') }.getOrNull()
        if (partes?.size != 3) {
            borrar()
            return null
        }
        return Tokens(partes[0], partes[1], partes[2])
    }

    override fun guardar(tokens: Tokens) {
        prefs.edit().putString(CLAVE, cifrador.cifrar(listOf(tokens.acceso, tokens.renovacion, tokens.dispositivoId).joinToString("\n"))).commit()
    }

    override fun borrar() {
        prefs.edit().clear().commit()
    }

    private companion object {
        const val CLAVE = "tokens"
    }
}
