package cl.familia.salud.alarmas

import cl.familia.salud.api.models.Horario
import cl.familia.salud.api.models.Tratamiento
import cl.familia.salud.datos.local.TomaLocal
import cl.familia.salud.medicamentos.generarTomas
import java.time.Duration
import java.time.Instant

/** Una alarma de toma. El texto se muestra solo en este teléfono; nunca viaja a servicios externos. */
data class Alarma(
    val tomaId: String,
    val medicamentoId: String,
    val integranteId: String,
    val cuando: Instant,
    val titulo: String,
    val detalle: String,
    val critica: Boolean,
) {
    /** Código estable para reemplazar o cancelar la misma alarma. */
    val codigo: Int get() = tomaId.hashCode()
}

val HORIZONTE: Duration = Duration.ofDays(14)
const val MAXIMO_ALARMAS = 400 // Android limita a 500 las alarmas pendientes por app

/**
 * Alarmas de las tomas de los próximos 14 días a partir de la copia local, sin red (spec notifications).
 * Las tomas ya registradas no suenan; una pospuesta suena a la hora indicada.
 */
fun planificar(
    tratamientos: List<Tratamiento>,
    registradas: Map<String, TomaLocal>,
    pospuestas: Map<String, Instant>,
    ahora: Instant,
    nombres: Map<String, String>,
): List<Alarma> {
    val alarmas = mutableListOf<Alarma>()
    for (t in tratamientos) {
        if (t.estado != Tratamiento.Estado.activo || t.horario.tipo == Horario.Tipo.segun_necesidad) continue
        val previstas = generarTomas(t.id.toString(), t.horario, t.zonaHoraria, t.inicio, t.termino,
            ahora.minus(Duration.ofHours(12)), ahora.plus(HORIZONTE))
        for (p in previstas) {
            val registro = registradas[p.id]
            if (registro != null && registro.estado in setOf("tomada", "omitida")) continue
            val cuando = pospuestas[p.id] ?: p.cuando
            if (cuando.isBefore(ahora)) continue
            val persona = nombres[t.integranteId.toString()]
            alarmas += Alarma(
                tomaId = p.id, medicamentoId = t.id.toString(), integranteId = t.integranteId.toString(), cuando = cuando,
                titulo = listOfNotNull(persona, "toma de ${t.nombre}").joinToString(": "),
                detalle = t.dosis + (t.indicaciones?.let { ". $it" } ?: ""), critica = t.critico,
            )
        }
    }
    return alarmas.sortedBy { it.cuando }.take(MAXIMO_ALARMAS)
}
