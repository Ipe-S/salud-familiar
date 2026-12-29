package cl.familia.salud.alarmas

import android.content.Context
import java.time.Instant
import java.time.ZoneId
import java.time.format.DateTimeFormatter

/** Registro local, sin datos de salud, de la última sincronización automática, para revisar si Android la deja correr. */
object Diagnostico {
    private const val ARCHIVO = "diagnostico"
    private val HORA = DateTimeFormatter.ofPattern("dd-MM HH:mm")

    fun anotar(contexto: Context, resultado: String) {
        contexto.getSharedPreferences(ARCHIVO, Context.MODE_PRIVATE).edit()
            .putLong("cuando", System.currentTimeMillis()).putString("resultado", resultado).apply()
    }

    fun texto(contexto: Context): String {
        val p = contexto.getSharedPreferences(ARCHIVO, Context.MODE_PRIVATE)
        val cuando = p.getLong("cuando", 0)
        if (cuando == 0L) return "La sincronización automática aún no ha corrido en este teléfono."
        val hora = Instant.ofEpochMilli(cuando).atZone(ZoneId.systemDefault()).format(HORA)
        return "Última sincronización automática: $hora (${p.getString("resultado", "")})."
    }
}
