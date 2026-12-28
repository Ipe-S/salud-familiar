package cl.familia.salud.ui.ingreso

import androidx.compose.runtime.Composable
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.input.KeyboardType
import cl.familia.salud.R
import cl.familia.salud.ui.BotonPrincipal
import cl.familia.salud.ui.BotonSecundario
import cl.familia.salud.ui.Campo
import cl.familia.salud.ui.CampoContrasena
import cl.familia.salud.ui.MensajeError
import cl.familia.salud.ui.Pantalla
import cl.familia.salud.ui.Titulo

@Composable
fun PantallaIngreso(vm: FormularioViewModel, aviso: String?, irAInvitacion: () -> Unit) {
    val f = vm.formulario
    Pantalla {
        Titulo(stringResource(R.string.ingreso_titulo))
        MensajeError(aviso)
        Campo(f.usuario, { vm.cambiar(f.copy(usuario = it)) }, stringResource(R.string.usuario), tipo = KeyboardType.Email)
        CampoContrasena(f.contrasena, { vm.cambiar(f.copy(contrasena = it)) })
        Campo(f.dispositivo, { vm.cambiar(f.copy(dispositivo = it)) }, stringResource(R.string.dispositivo),
            ayuda = stringResource(R.string.dispositivo_ayuda), ultimo = true)
        MensajesFormulario(vm)
        BotonPrincipal(stringResource(if (vm.enviando) R.string.ingresando else R.string.ingresar), vm::confirmar, !vm.enviando)
        BotonSecundario(stringResource(R.string.tengo_invitacion), irAInvitacion)
    }
}

@Composable
fun PantallaInvitacion(vm: FormularioViewModel, volver: () -> Unit) {
    val f = vm.formulario
    Pantalla {
        Titulo(stringResource(R.string.invitacion_titulo))
        androidx.compose.material3.Text(stringResource(R.string.invitacion_ayuda))
        Campo(f.codigo, { vm.cambiar(f.copy(codigo = it.uppercase())) }, stringResource(R.string.codigo))
        Campo(f.usuario, { vm.cambiar(f.copy(usuario = it)) }, stringResource(R.string.usuario), tipo = KeyboardType.Email)
        CampoContrasena(f.contrasena, { vm.cambiar(f.copy(contrasena = it)) })
        CampoContrasena(f.repetir, { vm.cambiar(f.copy(repetir = it)) }, stringResource(R.string.repetir_contrasena))
        Campo(f.dispositivo, { vm.cambiar(f.copy(dispositivo = it)) }, stringResource(R.string.dispositivo),
            ayuda = stringResource(R.string.dispositivo_ayuda), ultimo = true)
        MensajesFormulario(vm)
        BotonPrincipal(stringResource(if (vm.enviando) R.string.creando else R.string.crear_cuenta), vm::confirmar, !vm.enviando)
        BotonSecundario(stringResource(R.string.volver_ingreso), volver)
    }
}
