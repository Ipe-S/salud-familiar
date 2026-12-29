package cl.familia.salud.ui.documentos

import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import cl.familia.salud.api.models.Documento
import cl.familia.salud.datos.Resultado
import cl.familia.salud.datos.local.DaoLocal
import cl.familia.salud.datos.local.Sincronizador
import cl.familia.salud.ui.BotonSecundario
import cl.familia.salud.ui.Confirmar
import cl.familia.salud.ui.MensajeError
import cl.familia.salud.ui.Opcion
import cl.familia.salud.ui.Subtitulo
import cl.familia.salud.ui.agenda.cuando
import cl.familia.salud.ui.agenda.textoTipo
import kotlinx.coroutines.launch

/** Vincular a una atención y enviar a la papelera (se recupera durante 30 días). */
@Composable
fun AccionesDocumento(
    d: Documento,
    dao: DaoLocal,
    vincular: suspend (String) -> Resultado<*>,
    eliminar: suspend () -> Resultado<*>,
    listo: () -> Unit,
) {
    val alcance = rememberCoroutineScope()
    var eligiendo by rememberSaveable { mutableStateOf(false) }
    var borrar by rememberSaveable { mutableStateOf(false) }
    var mensaje by rememberSaveable { mutableStateOf<String?>(null) }
    val atenciones by dao.atencionesDe(d.integranteId.toString()).collectAsState(emptyList())
    val vinculadas = d.vinculos.filter { it.tipo.value == "atencion" }.map { it.id.toString() }.toSet()
    atenciones.filter { it.id in vinculadas }.map(Sincronizador::atencion).forEach { a ->
        Text("Vinculado a: ${textoTipo(a.tipo)}, ${cuando(a)}")
    }
    if (eligiendo) {
        Subtitulo("¿A qué atención corresponde?")
        atenciones.map(Sincronizador::atencion).filter { it.id.toString() !in vinculadas }.forEach { a ->
            Opcion("${textoTipo(a.tipo)}, ${cuando(a)}" + (a.especialidad?.let { " · $it" } ?: ""), false) {
                alcance.launch {
                    mensaje = if (vincular(a.id.toString()) is Resultado.Ok) "Vinculado." else "No se pudo vincular. Revisa la conexión."
                    eligiendo = false
                }
            }
        }
        BotonSecundario("Cancelar", { eligiendo = false })
    } else {
        BotonSecundario("Vincular a una atención", { eligiendo = true })
    }
    BotonSecundario("Enviar a la papelera", { borrar = true })
    MensajeError(mensaje)
    if (borrar) Confirmar("¿Enviar «${d.titulo}» a la papelera? Se puede recuperar durante 30 días, con sus vínculos.", "Enviar a la papelera", {
        borrar = false
        alcance.launch { if (eliminar() is Resultado.Ok) listo() else mensaje = "No se pudo. Revisa la conexión." }
    }, { borrar = false })
}
