package cl.familia.salud.datos.local

import java.time.Instant

/** Confirmar una toma funciona sin conexión: se guarda local y se envía después (spec offline-sync). */
class RegistroTomas(private val base: BaseLocal, private val sincronizador: Sincronizador) {
    suspend fun registrar(integrante: String, medicamento: String, toma: String, estado: String, hasta: Instant?) {
        base.dao().guardarTomas(listOf(TomaLocal(toma, medicamento, estado, null, System.currentTimeMillis(), true)))
        val cuerpo = if (hasta != null) """{"estado":"$estado","hasta":"$hasta"}""" else """{"estado":"$estado"}"""
        sincronizador.encolar("PUT", "/integrantes/$integrante/medicamentos/$medicamento/tomas/$toma", cuerpo,
            if (estado == "tomada") "Confirmación de toma" else "Toma pospuesta")
    }
}
