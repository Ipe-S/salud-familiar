package cl.familia.salud.ui

import cl.familia.salud.api.models.Centro
import cl.familia.salud.api.models.Prevision
import java.time.LocalDate
import java.time.OffsetDateTime
import java.time.ZoneId
import java.time.format.DateTimeFormatter

private val FECHA = DateTimeFormatter.ofPattern("dd-MM-yyyy")
private val FECHA_HORA = DateTimeFormatter.ofPattern("dd-MM-yyyy 'a las' HH:mm")

fun fecha(d: LocalDate): String = d.format(FECHA)

fun fechaHora(d: OffsetDateTime, zona: ZoneId = ZoneId.systemDefault()): String = d.atZoneSameInstant(zona).format(FECHA_HORA)

fun textoAcceso(acceso: String): String = when (acceso) {
    "gestionar" -> "Puedes ver y gestionar"
    "ver" -> "Puedes ver"
    else -> "Solo nombre y parentesco"
}

fun textoNivel(nivel: String): String = if (nivel == "gestionar") "Puede ver y gestionar" else "Puede ver"

fun textoPrevision(p: Prevision): String {
    val base = when (p.tipo) {
        Prevision.Tipo.fonasa -> "Fonasa" + (p.tramo?.let { " tramo ${it.value}" } ?: "")
        Prevision.Tipo.isapre -> "Isapre ${p.isapre.orEmpty()}" + (p.plan?.let { ", plan $it" } ?: "")
        Prevision.Tipo.ffaa -> "Fuerzas Armadas y de Orden" + (p.detalle?.let { " ($it)" } ?: "")
        Prevision.Tipo.particular -> "Particular"
        Prevision.Tipo.otra -> p.detalle ?: "Otra"
    }
    return "$base, desde el ${fecha(p.desde)}"
}

fun textoTipoCentro(t: Centro.Tipo): String = when (t) {
    Centro.Tipo.cesfam -> "CESFAM"
    Centro.Tipo.cecosf -> "CECOSF"
    Centro.Tipo.posta -> "Posta"
    Centro.Tipo.sapu_sar -> "SAPU o SAR"
    Centro.Tipo.cosam -> "COSAM"
    Centro.Tipo.hospital -> "Hospital"
    Centro.Tipo.crs_cdt -> "CRS o CDT"
    Centro.Tipo.clinica -> "Clínica"
    Centro.Tipo.centro_privado -> "Centro privado"
    Centro.Tipo.laboratorio -> "Laboratorio"
    Centro.Tipo.farmacia -> "Farmacia"
}
