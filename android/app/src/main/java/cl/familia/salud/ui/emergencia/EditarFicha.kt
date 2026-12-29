package cl.familia.salud.ui.emergencia

import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.text.input.KeyboardType
import cl.familia.salud.api.models.ContactoEmergencia
import cl.familia.salud.api.models.FichaEmergencia
import cl.familia.salud.api.models.FichaEmergenciaDatos
import cl.familia.salud.api.models.PantallaBloqueadaDatos
import cl.familia.salud.datos.Resultado
import cl.familia.salud.ui.BotonPrincipal
import cl.familia.salud.ui.BotonSecundario
import cl.familia.salud.ui.BotonVolver
import cl.familia.salud.ui.Campo
import cl.familia.salud.ui.Casilla
import cl.familia.salud.ui.MensajeError
import cl.familia.salud.ui.Opcion
import cl.familia.salud.ui.Pantalla
import cl.familia.salud.ui.Subtitulo
import cl.familia.salud.ui.Titulo
import kotlinx.coroutines.launch

private const val SIN_INFORMACION = "Sin información"
val CAMPOS_PANTALLA = listOf("edad" to "Edad", "prevision" to "Previsión", "grupo_sanguineo" to "Grupo sanguíneo",
    "alergias" to "Alergias", "condiciones" to "Condiciones relevantes", "medicamentos" to "Medicamentos vigentes",
    "dispositivos" to "Dispositivos implantados")

/** Un campo vacío se guarda vacío: la ficha mostrará "Sin información", nunca "no tiene". */
fun armarFicha(version: Int, grupo: String?, alergias: String, condiciones: String, dispositivos: String,
               contactos: List<Triple<String, String, String>>): Result<FichaEmergenciaDatos> = runCatching {
    val lista = contactos.filter { it.first.isNotBlank() || it.second.isNotBlank() }.map { (n, t, r) ->
        require(n.isNotBlank() && Regex("""^\+?[0-9 ()-]{3,20}$""").matches(t.trim())) { "Revisa el nombre y el teléfono de cada contacto." }
        ContactoEmergencia(n.trim(), t.trim(), r.trim().ifEmpty { null })
    }
    FichaEmergenciaDatos(version, grupo?.let { g -> FichaEmergenciaDatos.GrupoSanguineo.entries.first { it.value == g } },
        alergias.trim().ifEmpty { null }, condiciones.trim().ifEmpty { null }, dispositivos.trim().ifEmpty { null }, lista)
}

@Composable
fun PantallaEditarFicha(
    cargar: suspend () -> Resultado<FichaEmergencia>,
    guardar: suspend (FichaEmergenciaDatos) -> Resultado<*>,
    confirmar: suspend () -> Resultado<*>,
    pantallaBloqueada: suspend (PantallaBloqueadaDatos) -> Resultado<*>,
    volver: () -> Unit,
) {
    val alcance = rememberCoroutineScope()
    var ficha by androidx.compose.runtime.remember { mutableStateOf<FichaEmergencia?>(null) }
    var grupo by rememberSaveable { mutableStateOf<String?>(null) }
    var alergias by rememberSaveable { mutableStateOf("") }
    var condiciones by rememberSaveable { mutableStateOf("") }
    var dispositivos by rememberSaveable { mutableStateOf("") }
    var contactos by rememberSaveable { mutableStateOf(List(3) { Triple("", "", "") }) }
    var bloqueada by rememberSaveable { mutableStateOf(false) }
    var camposBloqueo by rememberSaveable { mutableStateOf(setOf("alergias", "condiciones")) }
    var mensaje by rememberSaveable { mutableStateOf<String?>(null) }
    LaunchedEffect(Unit) {
        when (val r = cargar()) {
            is Resultado.Error -> mensaje = r.mensaje
            is Resultado.Ok -> r.valor.let { f ->
                ficha = f
                val v = f.campos.associate { it.clave.value to it.valor.takeIf { x -> x != SIN_INFORMACION }.orEmpty() }
                grupo = v["grupo_sanguineo"]?.ifEmpty { null }
                alergias = v["alergias"].orEmpty(); condiciones = v["condiciones"].orEmpty(); dispositivos = v["dispositivos"].orEmpty()
                contactos = (f.contactos.map { Triple(it.nombre, it.telefono, it.relacion.orEmpty()) } + List(3) { Triple("", "", "") }).take(3)
                bloqueada = f.pantallaBloqueada
                if (f.camposPantallaBloqueada.isNotEmpty()) camposBloqueo = f.camposPantallaBloqueada.map { it.value }.toSet()
            }
        }
    }
    Pantalla {
        BotonVolver(volver)
        Titulo("Editar ficha de emergencia")
        val f = ficha ?: run { MensajeError(mensaje); Text("Cargando…"); return@Pantalla }
        Text("Deja vacío lo que no sepas: la ficha dirá «Sin información». Si no tiene alergias conocidas, escríbelo así.")
        Subtitulo("Grupo sanguíneo")
        Opcion("No sé", grupo == null) { grupo = null }
        FichaEmergenciaDatos.GrupoSanguineo.entries.forEach { g -> Opcion(g.value, grupo == g.value) { grupo = g.value } }
        Campo(alergias, { alergias = it }, "Alergias")
        Campo(condiciones, { condiciones = it }, "Condiciones relevantes", "Por ejemplo: diabetes, marcapasos")
        Campo(dispositivos, { dispositivos = it }, "Dispositivos implantados")
        Subtitulo("Contactos de emergencia")
        contactos.forEachIndexed { i, (n, t, r) ->
            fun cambiar(nuevo: Triple<String, String, String>) { contactos = contactos.toMutableList().also { it[i] = nuevo } }
            Campo(n, { cambiar(Triple(it, t, r)) }, "Nombre ${i + 1}")
            Campo(t, { cambiar(Triple(n, it, r)) }, "Teléfono ${i + 1}", tipo = KeyboardType.Phone)
            Campo(r, { cambiar(Triple(n, t, it)) }, "Relación ${i + 1} (opcional)")
        }
        MensajeError(mensaje)
        BotonPrincipal("Guardar", {
            armarFicha(f.version, grupo, alergias, condiciones, dispositivos, contactos).onFailure { mensaje = it.message }.onSuccess { d ->
                alcance.launch { mensaje = if (guardar(d) is Resultado.Ok) { volver(); null } else "No se pudo guardar. Revisa la conexión." }
            }
        })
        BotonSecundario("Confirmar que la ficha está al día", {
            alcance.launch { mensaje = if (confirmar() is Resultado.Ok) "Ficha confirmada." else "No se pudo confirmar." }
        })
        if (f.puedeCambiarPantallaBloqueada) {
            Subtitulo("Sin desbloquear la app")
            Text("Permite que alguien vea estos datos y los contactos desde el botón «Emergencia», sin tu huella.",
                color = MaterialTheme.colorScheme.onSurfaceVariant)
            Casilla("Mostrar una versión reducida", bloqueada) { bloqueada = it }
            if (bloqueada) CAMPOS_PANTALLA.forEach { (clave, texto) ->
                Casilla(texto, clave in camposBloqueo) { camposBloqueo = if (it) camposBloqueo + clave else camposBloqueo - clave }
            }
            BotonSecundario("Guardar lo que se ve sin desbloquear", {
                alcance.launch {
                    val datos = PantallaBloqueadaDatos(bloqueada, camposBloqueo.map { c -> PantallaBloqueadaDatos.Campos.entries.first { it.value == c } })
                    mensaje = if (pantallaBloqueada(datos) is Resultado.Ok) "Guardado." else "No se pudo guardar."
                }
            })
        }
    }
}
