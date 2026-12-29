package cl.familia.salud.medicamentos

import cl.familia.salud.api.models.Horario
import java.time.Duration
import java.time.Instant
import java.time.LocalDate
import java.time.LocalTime
import java.time.OffsetDateTime
import java.time.ZoneId
import java.time.ZoneOffset
import java.time.format.DateTimeFormatter
import kotlin.math.ceil
import kotlin.math.max

/**
 * Generación de tomas idéntica a la del servidor (server/app/medicamentos/horarios.py): el mismo
 * identificador `medicamento:fecha`T`hora` permite que una confirmación sin conexión coincida con la
 * toma del servidor (design D3). Horas fijas y ciclos usan hora local; los intervalos, tiempo transcurrido.
 */
data class TomaPrevista(val id: String, val cuando: Instant)

private val HORA = DateTimeFormatter.ofPattern("HH:mm")
private val UTC_MINUTO = DateTimeFormatter.ofPattern("yyyy-MM-dd'T'HH:mm'Z'").withZone(ZoneOffset.UTC)

fun generarTomas(
    medicamentoId: String,
    horario: Horario,
    zona: String,
    inicio: LocalDate,
    fin: LocalDate?,
    desde: Instant,
    hasta: Instant,
): List<TomaPrevista> {
    val tz = ZoneId.of(zona)
    val tomas = mutableListOf<TomaPrevista>()
    when (horario.tipo) {
        Horario.Tipo.horas, Horario.Tipo.ciclo -> {
            val horas = horario.horas.orEmpty().map { LocalTime.parse(it) }.distinct().sorted()
            val periodo = (horario.diasActivos ?: 0) + (horario.diasDescanso ?: 0)
            var dia = maxOf(inicio, desde.atZone(tz).toLocalDate().minusDays(1))
            val ultimo = hasta.atZone(tz).toLocalDate().let { if (fin != null && fin < it) fin else it }
            while (!dia.isAfter(ultimo)) {
                val incluir = when (horario.tipo) {
                    Horario.Tipo.horas -> horario.dias == null || dia.dayOfWeek.value in horario.dias!!
                    else -> Math.floorMod(Duration.between(inicio.atStartOfDay(), dia.atStartOfDay()).toDays(), periodo.toLong()) <
                        (horario.diasActivos ?: 0)
                }
                if (incluir) {
                    for (h in horas) {
                        val cuando = dia.atTime(h).atZone(tz).toInstant()
                        if (!cuando.isBefore(desde) && cuando.isBefore(hasta)) {
                            tomas += TomaPrevista("$medicamentoId:${dia}T${h.format(HORA)}", cuando)
                        }
                    }
                }
                dia = dia.plusDays(1)
            }
        }
        Horario.Tipo.intervalo -> {
            val ancla = OffsetDateTime.parse(horario.desde!!).toInstant()
            val paso = Duration.ofHours(horario.cadaHoras!!.toLong())
            val k = max(0.0, ceil(Duration.between(ancla, desde).seconds.toDouble() / paso.seconds)).toLong()
            var cuando = ancla.plus(paso.multipliedBy(k))
            while (cuando.isBefore(hasta)) {
                val local = cuando.atZone(tz).toLocalDate()
                if (fin != null && local.isAfter(fin)) break
                if (!local.isBefore(inicio)) tomas += TomaPrevista("$medicamentoId:${UTC_MINUTO.format(cuando)}", cuando)
                cuando = cuando.plus(paso)
            }
        }
        Horario.Tipo.segun_necesidad -> Unit
    }
    return tomas.sortedBy { it.cuando }
}
