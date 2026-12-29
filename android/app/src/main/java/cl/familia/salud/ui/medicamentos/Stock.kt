package cl.familia.salud.ui.medicamentos

import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.text.input.KeyboardType
import cl.familia.salud.ui.BotonPrincipal
import cl.familia.salud.ui.BotonSecundario
import cl.familia.salud.ui.Campo
import cl.familia.salud.ui.MensajeError
import cl.familia.salud.ui.Opcion
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.put

val MOVIMIENTOS = listOf("compra" to "Compré", "ajuste" to "Conté lo que hay en casa", "perdida" to "Se perdió o venció")

/** El stock es la suma de movimientos (design D5): el ajuste envía lo contado, no una resta. */
fun cuerpoMovimiento(tipo: String, cantidad: String): Result<String> = runCatching {
    val valor = cantidad.trim().replace(',', '.').toBigDecimalOrNull()
        ?: throw IllegalArgumentException("Escribe la cantidad en unidades, por ejemplo 30.")
    require(if (tipo == "ajuste") valor >= java.math.BigDecimal.ZERO else valor > java.math.BigDecimal.ZERO) { "La cantidad debe ser mayor que cero." }
    buildJsonObject { put("tipo", tipo); put(if (tipo == "ajuste") "contada" else "cantidad", valor.toPlainString()) }.toString()
}

@Composable
fun RegistroStock(enviar: (String, String) -> Unit) {
    var abierto by rememberSaveable { mutableStateOf(false) }
    var tipo by rememberSaveable { mutableStateOf("compra") }
    var cantidad by rememberSaveable { mutableStateOf("") }
    var error by rememberSaveable { mutableStateOf<String?>(null) }
    if (!abierto) {
        BotonSecundario("Actualizar lo que hay en casa", { abierto = true })
        return
    }
    MOVIMIENTOS.forEach { (clave, texto) -> Opcion(texto, tipo == clave) { tipo = clave } }
    Campo(cantidad, { cantidad = it }, if (tipo == "ajuste") "Unidades que hay ahora" else "Unidades", tipo = KeyboardType.Number, ultimo = true)
    MensajeError(error)
    BotonPrincipal("Guardar", {
        cuerpoMovimiento(tipo, cantidad).onFailure { error = it.message }.onSuccess {
            enviar(it, MOVIMIENTOS.first { m -> m.first == tipo }.second)
            abierto = false; cantidad = ""; error = null
        }
    })
}
