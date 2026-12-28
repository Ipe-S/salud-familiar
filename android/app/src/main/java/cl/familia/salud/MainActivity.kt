package cl.familia.salud

import android.os.Bundle
import androidx.activity.compose.setContent
import androidx.fragment.app.FragmentActivity
import cl.familia.salud.ui.App
import cl.familia.salud.ui.TemaSalud

class MainActivity : FragmentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            TemaSalud { App(contenedor) }
        }
    }
}
