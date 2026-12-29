"""Textos de los avisos de atenciones. Solo se muestran dentro de la app, a quien tiene acceso."""

from zoneinfo import ZoneInfo

from app.atenciones import recordatorios as r
from app.models import CareEvent

TIPOS = {
    "control": "control", "consulta": "consulta", "terapia": "sesión de terapia", "examen": "examen",
    "procedimiento": "procedimiento", "dental": "atención dental", "vacuna": "vacuna", "urgencia": "urgencia",
}


def _local(instante, zona: str) -> str:
    return instante.astimezone(ZoneInfo(zona)).strftime("%d-%m a las %H:%M")


def mensaje(tipo: str, ev: CareEvent, nombre: str, centro: str | None) -> str:
    que = TIPOS.get(ev.kind, ev.kind)
    cuando = _local(ev.starts_at, ev.timezone) if ev.starts_at else None
    lugar = f" en {centro}" if centro else (" por telemedicina" if ev.modality == "telemedicina" else "")
    if tipo == r.ATENCION:
        partes = [f"{nombre}: {que} el {cuando}{lugar}."]
        if ev.preparation:
            partes.append(f"Preparación: {ev.preparation}.")
        if ev.items_to_bring:
            partes.append(f"Llevar: {ev.items_to_bring}.")
        return " ".join(partes)
    if tipo == r.PREPARACION:
        desde = _local(ev.preparation_starts_at, ev.timezone)
        return f"{nombre}: la preparación para el {que} del {cuando} empieza el {desde}. {ev.preparation or ''}".strip()
    if tipo == r.SIN_ACOMPANANTE:
        return f"El {que} de {nombre} del {cuando} necesita acompañante y nadie se ha asignado."
    if tipo == r.RESULTADO:
        return f"Ya debería estar el resultado del {que} de {nombre}. Recuerda retirarlo o descargarlo."
    if tipo == r.POR_AGENDAR:
        return f"Se acerca la fecha del próximo {que} de {nombre}. Pide la hora con anticipación."
    return "Hay un aviso familiar."
