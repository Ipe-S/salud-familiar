package cl.familia.salud.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.selection.toggleable
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.ElevatedCard
import androidx.compose.material3.Icon
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.filled.Check
import androidx.compose.material.icons.filled.Warning
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.RadioButton
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.onClick
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import cl.familia.salud.R

/** Tarjeta de lista. TalkBack la lee como un solo elemento y anuncia la acción. */
@Composable
fun Tarjeta(alPresionar: (() -> Unit)? = null, accion: String? = null, contenido: @Composable ColumnScope.() -> Unit) {
    val modifier = Modifier.fillMaxWidth().heightIn(min = 72.dp)
    val columna: @Composable () -> Unit = {
        Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(4.dp), content = contenido)
    }
    val colores = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surfaceContainerLow)
    if (alPresionar == null) {
        Card(modifier, colors = colores) { columna() }
    } else {
        ElevatedCard(alPresionar, modifier.semantics { onClick(label = accion) { alPresionar(); true } },
            colors = CardDefaults.elevatedCardColors(containerColor = MaterialTheme.colorScheme.surfaceContainerLowest)) { columna() }
    }
}

@Composable
fun Dato(etiqueta: String, valor: String) {
    Column(Modifier.semantics(mergeDescendants = true) {}) {
        Text(etiqueta, style = MaterialTheme.typography.labelLarge, color = MaterialTheme.colorScheme.onSurfaceVariant)
        Text(valor, style = MaterialTheme.typography.bodyLarge)
    }
}

@Composable
fun BotonVolver(volver: () -> Unit) {
    TextButton(volver, modifier = Modifier.heightIn(min = 48.dp)) {
        Icon(Icons.AutoMirrored.Filled.ArrowBack, contentDescription = null)
        Text(stringResource(R.string.volver), modifier = Modifier.padding(start = 8.dp))
    }
}

@Composable
fun Opcion(texto: String, elegida: Boolean, elegir: () -> Unit) {
    Row(
        verticalAlignment = Alignment.CenterVertically,
        modifier = Modifier.fillMaxWidth().heightIn(min = 48.dp).selectable(elegida, role = Role.RadioButton, onClick = elegir),
    ) {
        RadioButton(selected = elegida, onClick = null)
        Text(texto, modifier = Modifier.padding(start = 12.dp), style = MaterialTheme.typography.bodyLarge)
    }
}

@Composable
fun Confirmar(pregunta: String, textoConfirmar: String, confirmar: () -> Unit, cancelar: () -> Unit) {
    AlertDialog(
        onDismissRequest = cancelar,
        text = { Text(pregunta, style = MaterialTheme.typography.bodyLarge) },
        confirmButton = {
            TextButton(confirmar, modifier = Modifier.heightIn(min = 48.dp)) { Text(textoConfirmar) }
        },
        dismissButton = {
            TextButton(cancelar, modifier = Modifier.heightIn(min = 48.dp)) { Text(stringResource(R.string.cancelar)) }
        },
    )
}

/** Casilla con toda la fila tocable (al menos 48 dp), como el resto de los controles. */
@Composable
fun Casilla(texto: String, marcada: Boolean, cambiar: (Boolean) -> Unit) {
    Row(
        verticalAlignment = Alignment.CenterVertically,
        modifier = Modifier.fillMaxWidth().heightIn(min = 48.dp)
            .toggleable(value = marcada, role = Role.Checkbox, onValueChange = cambiar),
    ) {
        androidx.compose.material3.Checkbox(checked = marcada, onCheckedChange = null)
        Text(texto, modifier = Modifier.padding(start = 12.dp), style = MaterialTheme.typography.bodyLarge)
    }
}

/** Tipo de etiqueta: informativa, positiva o de atención. */
enum class Tono { Neutro, Bien, Atencion }

/** Etiqueta corta de estado (Material 3), con ícono para que no dependa solo del color. */
@Composable
fun Etiqueta(texto: String, tono: Tono = Tono.Neutro) {
    val c = MaterialTheme.colorScheme
    val (fondo, frente) = when (tono) {
        Tono.Neutro -> c.secondaryContainer to c.onSecondaryContainer
        Tono.Bien -> c.primaryContainer to c.onPrimaryContainer
        Tono.Atencion -> c.errorContainer to c.onErrorContainer
    }
    androidx.compose.material3.Surface(color = fondo, contentColor = frente, shape = MaterialTheme.shapes.small) {
        Row(Modifier.padding(horizontal = 10.dp, vertical = 4.dp), verticalAlignment = Alignment.CenterVertically) {
            if (tono == Tono.Atencion) Icon(androidx.compose.material.icons.Icons.Filled.Warning, null, Modifier.padding(end = 6.dp))
            if (tono == Tono.Bien) Icon(androidx.compose.material.icons.Icons.Filled.Check, null, Modifier.padding(end = 6.dp))
            Text(texto, style = MaterialTheme.typography.labelLarge)
        }
    }
}

/** Botón de contorno: alternativa de menor peso junto a una acción principal. */
@Composable
fun BotonContorno(texto: String, alPresionar: () -> Unit) {
    androidx.compose.material3.OutlinedButton(alPresionar, modifier = Modifier.fillMaxWidth().heightIn(min = ALTO_TACTIL)) { Text(texto) }
}
