package cl.familia.salud

import cl.familia.salud.api.models.Horario
import cl.familia.salud.medicamentos.generarTomas
import java.time.Instant
import java.time.LocalDate
import java.time.OffsetDateTime
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.int
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import kotlinx.serialization.json.contentOrNull
import org.junit.Assert.assertEquals
import org.junit.Test

/** Los casos y sus resultados salen del generador del servidor (scripts/paridad-horarios.py). */
class HorariosParidadTest {
    private val datos = Json.parseToJsonElement(
        javaClass.classLoader!!.getResource("horarios-paridad.json")!!.readText()
    ).jsonObject

    @Test
    fun `el telefono genera las mismas tomas que el servidor`() {
        val med = datos["medicamento"]!!.jsonPrimitive.content
        val casos = datos["casos"]!!.jsonArray
        assertEquals(10, casos.size)
        for (caso in casos.map { it.jsonObject }) {
            val h = caso["horario"]!!.jsonObject
            val horario = Horario(
                tipo = Horario.Tipo.valueOf(h["tipo"]!!.jsonPrimitive.content),
                horas = h["horas"]?.jsonArray?.map { it.jsonPrimitive.content },
                dias = h["dias"]?.jsonArray?.map { it.jsonPrimitive.int },
                cadaHoras = h["cada_horas"]?.jsonPrimitive?.int,
                desde = h["desde"]?.jsonPrimitive?.content,
                diasActivos = h["dias_activos"]?.jsonPrimitive?.int,
                diasDescanso = h["dias_descanso"]?.jsonPrimitive?.int,
            )
            val tomas = generarTomas(
                med, horario, caso["zona"]!!.jsonPrimitive.content,
                LocalDate.parse(caso["inicio"]!!.jsonPrimitive.content),
                caso["fin"]!!.jsonPrimitive.contentOrNull?.let(LocalDate::parse),
                OffsetDateTime.parse(caso["desde"]!!.jsonPrimitive.content).toInstant(),
                OffsetDateTime.parse(caso["hasta"]!!.jsonPrimitive.content).toInstant(),
            )
            val esperadas = caso["tomas"]!!.jsonArray.map {
                it.jsonObject["id"]!!.jsonPrimitive.content to Instant.parse(it.jsonObject["cuando"]!!.jsonPrimitive.content)
            }
            assertEquals(caso["nombre"]!!.jsonPrimitive.content, esperadas, tomas.map { it.id to it.cuando })
        }
    }
}
