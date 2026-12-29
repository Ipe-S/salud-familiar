package cl.familia.salud.ui.avisos

import android.Manifest
import android.app.AlarmManager
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Build
import android.os.PowerManager
import android.provider.Settings
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.platform.LocalContext
import androidx.core.content.ContextCompat
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.compose.LocalLifecycleOwner
import androidx.lifecycle.repeatOnLifecycle
import cl.familia.salud.alarmas.Alarma
import cl.familia.salud.alarmas.ProgramadorAlarmas
import cl.familia.salud.ui.BotonPrincipal
import cl.familia.salud.ui.BotonSecundario
import cl.familia.salud.ui.BotonVolver
import cl.familia.salud.ui.Pantalla
import cl.familia.salud.ui.Tarjeta
import cl.familia.salud.ui.Titulo
import java.time.Instant

/** Lo que puede impedir que suene una alarma (spec notifications: estado de los avisos). */
data class EstadoPermisos(val notificaciones: Boolean, val alarmasExactas: Boolean, val sinAhorroBateria: Boolean) {
    val completo get() = notificaciones && alarmasExactas && sinAhorroBateria
}

fun estadoPermisos(c: Context): EstadoPermisos = EstadoPermisos(
    notificaciones = Build.VERSION.SDK_INT < Build.VERSION_CODES.TIRAMISU ||
        ContextCompat.checkSelfPermission(c, Manifest.permission.POST_NOTIFICATIONS) == PackageManager.PERMISSION_GRANTED,
    alarmasExactas = Build.VERSION.SDK_INT < Build.VERSION_CODES.S || c.getSystemService(AlarmManager::class.java).canScheduleExactAlarms(),
    sinAhorroBateria = c.getSystemService(PowerManager::class.java).isIgnoringBatteryOptimizations(c.packageName),
)

/** Advertencia permanente en las pantallas principales mientras falte un permiso. */
@Composable
fun AdvertenciaPermisos(abrir: () -> Unit) {
    val contexto = LocalContext.current
    var estado by remember { mutableStateOf(estadoPermisos(contexto)) }
    val ciclo = LocalLifecycleOwner.current
    LaunchedEffect(ciclo) { ciclo.repeatOnLifecycle(Lifecycle.State.RESUMED) { estado = estadoPermisos(contexto) } }
    if (!estado.completo) {
        Tarjeta(abrir, "Revisar permisos") {
            Text("Las alarmas podrían no sonar", style = MaterialTheme.typography.titleMedium, color = MaterialTheme.colorScheme.error)
            Text("Toca aquí para revisar los permisos del teléfono.")
        }
    }
}

@Composable
fun PantallaEstadoAvisos(
    volver: () -> Unit,
    preferencias: (@Composable () -> Unit)? = null,
    avisos: (@Composable () -> Unit)? = null,
) {
    val contexto = LocalContext.current
    var revision by remember { mutableIntStateOf(0) }
    var prueba by remember { mutableStateOf<String?>(null) }
    val estado = remember(revision) { estadoPermisos(contexto) }
    val ciclo = LocalLifecycleOwner.current
    LaunchedEffect(ciclo) { ciclo.repeatOnLifecycle(Lifecycle.State.RESUMED) { revision++ } }
    val pedir = rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission()) { revision++ }
    fun abrir(accion: String, conPaquete: Boolean = true) = runCatching {
        contexto.startActivity(Intent(accion).apply { if (conPaquete) data = Uri.parse("package:${contexto.packageName}") })
    }
    Pantalla {
        BotonVolver(volver)
        avisos?.invoke()
        Titulo("Que las alarmas suenen")
        Text("Revisa estos tres puntos una vez, al instalar la app.")
        Text(cl.familia.salud.alarmas.Diagnostico.texto(contexto), color = MaterialTheme.colorScheme.onSurfaceVariant)
        Fila("Notificaciones", estado.notificaciones, "Activar notificaciones") {
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) pedir.launch(Manifest.permission.POST_NOTIFICATIONS)
        }
        Fila("Alarmas a la hora exacta", estado.alarmasExactas, "Permitir alarmas exactas") {
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) abrir(Settings.ACTION_REQUEST_SCHEDULE_EXACT_ALARM)
        }
        Fila("Sin restricción de batería", estado.sinAhorroBateria, "Quitar la restricción de batería") {
            abrir(Settings.ACTION_REQUEST_IGNORE_BATTERY_OPTIMIZATIONS)
        }
        Text("Algunas marcas tienen además su propio ahorro de energía. La guía por marca está en la app de la familia (docs/avisos.md).")
        BotonPrincipal("Probar una alarma (suena en 1 minuto)", {
            ProgramadorAlarmas(contexto).programar(Alarma("prueba:${Instant.now()}", "prueba", "prueba",
                Instant.now().plusSeconds(60), "Alarma de prueba", "Si la escuchaste, las alarmas funcionan en este teléfono.", false))
            prueba = "Listo. Bloquea el teléfono y espera un minuto."
        })
        prueba?.let { Text(it) }
        preferencias?.invoke()
    }
}

@Composable
private fun Fila(nombre: String, listo: Boolean, accion: String, corregir: () -> Unit) {
    Tarjeta {
        Text(nombre, style = MaterialTheme.typography.titleMedium)
        Text(if (listo) "Listo" else "Falta", color = if (listo) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.error)
        if (!listo) BotonSecundario(accion, corregir)
    }
}
