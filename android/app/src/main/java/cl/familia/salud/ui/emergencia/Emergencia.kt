package cl.familia.salud.ui.emergencia

import android.content.Intent
import android.net.Uri
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.produceState
import androidx.compose.ui.platform.LocalContext
import cl.familia.salud.api.models.CampoEmergencia
import cl.familia.salud.api.models.ContactoEmergencia
import cl.familia.salud.datos.local.DaoLocal
import cl.familia.salud.datos.local.Sincronizador
import cl.familia.salud.ui.BotonPrincipal
import cl.familia.salud.ui.BotonSecundario
import cl.familia.salud.ui.BotonVolver
import cl.familia.salud.ui.Dato
import cl.familia.salud.ui.Pantalla
import cl.familia.salud.ui.Subtitulo
import cl.familia.salud.ui.Tarjeta
import cl.familia.salud.ui.Titulo
import java.time.OffsetDateTime
import java.time.ZoneId
import java.time.format.DateTimeFormatter

/** Números de emergencia de Chile (spec emergency-card). */
val NUMEROS_EMERGENCIA = listOf("SAMU" to "131", "Bomberos" to "132", "Carabineros" to "133")
const val NO_REEMPLAZA = "Esta app no reemplaza a los servicios de urgencia. Ante una emergencia, llama."
private val FECHA = DateTimeFormatter.ofPattern("dd-MM-yyyy HH:mm")

/** Abre el marcador con el número listo; no llama sola y no necesita permisos ni conexión. */
fun intentMarcar(numero: String): Intent =
    Intent(Intent.ACTION_DIAL, Uri.parse("tel:" + Uri.encode(numero.filter { it.isDigit() || it == '+' || it == '*' })))

fun fechaLocal(f: OffsetDateTime): String = f.atZoneSameInstant(ZoneId.systemDefault()).format(FECHA)

@Composable
fun BotonesEmergencia(contactos: List<ContactoEmergencia>) {
    val contexto = LocalContext.current
    Subtitulo("Llamar")
    Text(NO_REEMPLAZA)
    NUMEROS_EMERGENCIA.forEach { (nombre, numero) ->
        BotonPrincipal("Llamar al $numero ($nombre)", { contexto.startActivity(intentMarcar(numero)) })
    }
    contactos.forEach { c ->
        BotonSecundario("Llamar a ${c.nombre}" + (c.relacion?.let { " ($it)" } ?: ""), { contexto.startActivity(intentMarcar(c.telefono)) })
    }
}

@Composable
private fun Campos(campos: List<CampoEmergencia>) = campos.forEach { Dato(it.etiqueta, it.valor) }

@Composable
fun PantallaFichaEmergencia(dao: DaoLocal, integranteId: String, volver: () -> Unit, editar: (() -> Unit)? = null) {
    val local by dao.ficha(integranteId).collectAsState(null)
    Pantalla {
        BotonVolver(volver)
        val f = local?.let(Sincronizador::ficha)
        if (f == null) {
            Titulo("Ficha de emergencia")
            Text("Esta ficha aún no está en el teléfono. Se descarga en la próxima sincronización.")
            BotonesEmergencia(emptyList())
            return@Pantalla
        }
        Titulo("Ficha de emergencia de ${f.nombre}")
        Text("Actualizada el ${fechaLocal(f.actualizada)}", color = MaterialTheme.colorScheme.onSurfaceVariant)
        if (f.sinRevisar) Text("Ficha sin revisar en los últimos 6 meses: confirma que esté al día.", color = MaterialTheme.colorScheme.error)
        Campos(f.campos)
        f.contactos.forEach { Dato("Contacto: ${it.nombre}", it.telefono) }
        editar?.let { BotonSecundario("Editar la ficha", it) }
        BotonesEmergencia(f.contactos)
    }
}

/** Acceso de emergencia sin desbloquear: solo las fichas reducidas que el titular habilitó. */
@Composable
fun PantallaEmergenciaBloqueada(dao: DaoLocal, volver: () -> Unit) {
    val fichas by produceState(emptyList<cl.familia.salud.datos.local.FichaLocal>()) { value = dao.fichasReducidas() }
    Pantalla {
        BotonVolver(volver)
        Titulo("Emergencia")
        fichas.mapNotNull(Sincronizador::fichaReducida).forEach { f ->
            Tarjeta {
                Text(f.nombre, style = MaterialTheme.typography.titleLarge)
                Text("Actualizada el ${fechaLocal(f.actualizada)}", color = MaterialTheme.colorScheme.onSurfaceVariant)
                Campos(f.campos)
                f.contactos.forEach { Dato("Contacto: ${it.nombre}", it.telefono) }
            }
        }
        BotonesEmergencia(fichas.mapNotNull(Sincronizador::fichaReducida).flatMap { it.contactos }.distinctBy { it.telefono })
    }
}
