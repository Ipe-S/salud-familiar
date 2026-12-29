"""Resumen en PDF para una consulta (spec data-export). Solo lo que la persona eligió y puede ver."""

from datetime import timedelta
from zoneinfo import ZoneInfo

from fpdf import FPDF
from sqlalchemy import select
from sqlalchemy.orm import Session

from app import clock
from app.atenciones import servicio as atenciones
from app.atenciones.textos import TIPOS
from app.emergencia import servicio as emergencia
from app.familia.autorizacion import Contexto
from app.medicamentos import servicio as medicamentos
from app.medicamentos import textos as textos_med
from app.models import CareEvent, Dose, Medication, Member

SECCIONES = ("antecedentes", "medicamentos", "adherencia", "atenciones", "preguntas")
TITULOS = {"antecedentes": "Antecedentes", "medicamentos": "Medicamentos vigentes", "adherencia": "Registro de tomas (30 días)",
           "atenciones": "Atenciones recientes", "preguntas": "Preguntas para el profesional"}
ACLARACION = ("Datos registrados por la familia en Salud Familiar. No reemplazan la ficha clínica ni las indicaciones "
              "del profesional tratante.")


def _texto(valor: str) -> str:
    """Las fuentes estándar del PDF usan Latin-1: alcanza para el español."""
    return valor.encode("latin-1", "replace").decode("latin-1")


class _Pdf(FPDF):
    def __init__(self, pie: str):
        super().__init__(format="A4")
        self.pie = pie
        self.set_compression(False)
        self.set_auto_page_break(True, margin=18)

    def footer(self):
        self.set_y(-14)
        self.set_font("Helvetica", size=8)
        self.multi_cell(0, 4, _texto(f"{self.pie}  -  Página {self.page_no()}"), align="C", new_x="LMARGIN", new_y="NEXT")


def _antecedentes(db: Session, member: Member) -> list[str]:
    card = emergencia.ficha(db, member)
    return [f"{etiqueta}: {valor}" for _, etiqueta, valor in emergencia.campos(db, member, card)
            if etiqueta != "Medicamentos vigentes"]


def _medicamentos(db: Session, member: Member) -> list[str]:
    meds = db.scalars(select(Medication).where(Medication.member_id == member.id, Medication.status == "activo")
                      .order_by(Medication.name))
    return [f"{m.name}: {m.dose_text}, {textos_med.horario(m.schedule, m.timezone)}."
            + (f" Indicaciones: {m.instructions}." if m.instructions else "") for m in meds] or ["Sin medicamentos registrados."]


def _adherencia(db: Session, member: Member) -> list[str]:
    t = clock.now()
    lineas = []
    for m in db.scalars(select(Medication).where(Medication.member_id == member.id, Medication.status == "activo")
                        .order_by(Medication.name)):
        previstas = medicamentos.previstas(m, t - timedelta(days=30), t)
        if not previstas:
            continue
        registros = {d.id: d.status for d in db.scalars(select(Dose).where(Dose.id.in_([p.id for p in previstas])))}
        tomadas = sum(1 for p in previstas if registros.get(p.id) == "tomada")
        omitidas = sum(1 for p in previstas if registros.get(p.id) == "omitida")
        lineas.append(f"{m.name}: {len(previstas)} tomas previstas; {tomadas} confirmadas, {omitidas} registradas como "
                      f"omitidas y {len(previstas) - tomadas - omitidas} sin confirmación.")
    return lineas or ["Sin tomas con horario en los últimos 30 días."]


def _atenciones(db: Session, member: Member, ctx: Contexto) -> list[str]:
    desde = clock.now() - timedelta(days=180)
    eventos = atenciones.visibles(db, member, ctx, [CareEvent.starts_at >= desde, CareEvent.starts_at <= clock.now(),
                                                    CareEvent.status.in_(("realizada", "confirmada", "agendada"))])
    return [f"{e.starts_at.astimezone(ZoneInfo(e.timezone)):%d-%m-%Y}: {TIPOS.get(e.kind, e.kind)}"
            + (f" de {e.specialty}" if e.specialty else "") + (f". {e.notes}" if e.notes else "")
            for e in eventos if not e.private] or ["Sin atenciones en los últimos 6 meses."]


def generar(db: Session, member: Member, ctx: Contexto, secciones: list[str], preguntas: str | None) -> bytes:
    generado = clock.now().astimezone(ZoneInfo(member.timezone))
    pdf = _Pdf(f"Generado el {generado:%d-%m-%Y %H:%M}. {ACLARACION}")
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 16)
    pdf.multi_cell(0, 9, _texto(f"Resumen de salud de {member.name}"), new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", size=10)
    pdf.multi_cell(0, 5, _texto(f"Generado el {generado:%d-%m-%Y a las %H:%M}. {ACLARACION}"), new_x="LMARGIN", new_y="NEXT")
    contenido = {
        "antecedentes": lambda: _antecedentes(db, member), "medicamentos": lambda: _medicamentos(db, member),
        "adherencia": lambda: _adherencia(db, member), "atenciones": lambda: _atenciones(db, member, ctx),
        "preguntas": lambda: [linea for linea in (preguntas or "").splitlines() if linea.strip()] or ["Sin preguntas."],
    }
    for seccion in SECCIONES:
        if seccion not in secciones:
            continue
        pdf.ln(4)
        pdf.set_font("Helvetica", "B", 13)
        pdf.multi_cell(0, 7, _texto(TITULOS[seccion]), new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Helvetica", size=11)
        for linea in contenido[seccion]():
            pdf.multi_cell(0, 6, _texto(f"- {linea}"), new_x="LMARGIN", new_y="NEXT")
    return bytes(pdf.output())
