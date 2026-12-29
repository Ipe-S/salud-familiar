package cl.familia.salud.ui.avisos

import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.produceState
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import cl.familia.salud.api.infrastructure.Serializer
import cl.familia.salud.api.models.Aviso
import cl.familia.salud.datos.local.DaoLocal
import cl.familia.salud.datos.local.Sincronizador
import cl.familia.salud.ui.BotonSecundario
import cl.familia.salud.ui.Subtitulo
import cl.familia.salud.ui.Tarjeta
import java.time.ZoneId
import java.time.format.DateTimeFormatter
import kotlinx.coroutines.launch

private val HORA = DateTimeFormatter.ofPattern("dd-MM HH:mm")

@Composable
fun ListaAvisos(dao: DaoLocal, marcarLeido: suspend (Aviso) -> Unit) {
    val avisos by produceState(emptyList<Aviso>()) {
        value = dao.meta(Sincronizador.AVISOS)?.let { Serializer.kotlinxSerializationJson.decodeFromString<List<Aviso>>(it) }.orEmpty()
    }
    var leidos by rememberSaveable { mutableStateOf(setOf<String>()) }
    val alcance = rememberCoroutineScope()
    Subtitulo("Avisos")
    val pendientes = avisos.filter { it.id.toString() !in leidos }
    if (pendientes.isEmpty()) Text("No tienes avisos pendientes.")
    pendientes.forEach { a ->
        Tarjeta {
            Text(a.mensaje, style = MaterialTheme.typography.bodyLarge,
                color = if (a.critico == true) MaterialTheme.colorScheme.error else MaterialTheme.colorScheme.onSurface)
            Text(a.creado.atZoneSameInstant(ZoneId.systemDefault()).format(HORA), color = MaterialTheme.colorScheme.onSurfaceVariant)
            BotonSecundario("Entendido", { alcance.launch { marcarLeido(a); leidos = leidos + a.id.toString() } })
        }
    }
}
