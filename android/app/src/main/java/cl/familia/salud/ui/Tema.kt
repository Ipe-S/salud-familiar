package cl.familia.salud.ui

import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Typography
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.sp

private val colores = lightColorScheme(
    primary = Color(0xFF0B5C8E),
    onPrimary = Color.White,
    secondary = Color(0xFF2E6B4F),
    error = Color(0xFFB3261E),
)

/** Texto un poco más grande que el estándar; igual escala con el tamaño de letra del sistema. */
private val tipografia = Typography().run {
    copy(
        bodyLarge = bodyLarge.copy(fontSize = 18.sp, lineHeight = 26.sp),
        bodyMedium = bodyMedium.copy(fontSize = 16.sp, lineHeight = 24.sp),
        labelLarge = labelLarge.copy(fontSize = 18.sp),
    )
}

@Composable
fun TemaSalud(contenido: @Composable () -> Unit) {
    MaterialTheme(colorScheme = colores, typography = tipografia, content = contenido)
}
