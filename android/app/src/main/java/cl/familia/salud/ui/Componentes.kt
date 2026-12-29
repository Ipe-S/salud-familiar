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
    if (alPresionar == null) {
        Card(modifier) { columna() }
    } else {
        Card(alPresionar, modifier.semantics { onClick(label = accion) { alPresionar(); true } }) { columna() }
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
    TextButton(volver, modifier = Modifier.heightIn(min = 48.dp)) { Text("← " + stringResource(R.string.volver)) }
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
