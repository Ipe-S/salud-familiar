# Genera android/app/src/test/resources/horarios-paridad.json con el generador del servidor:
#   docker compose -f server/docker-compose.test.yml run --rm --no-deps -T -v "$PWD/scripts/paridad-horarios.py:/srv/paridad.py:ro" tests python paridad.py > android/app/src/test/resources/horarios-paridad.json
import json
from datetime import date, datetime
from zoneinfo import ZoneInfo

from app.medicamentos.horarios import generar, validar

MED = "00000000-0000-4000-8000-000000000001"
CASOS = [
    ("diaria_fin_verano", {"tipo": "horas", "horas": ["08:00", "20:00"]}, "America/Santiago", "2026-04-01", None, "2026-04-03T00:00:00-03:00", "2026-04-08T00:00:00-04:00"),
    ("diaria_inicio_verano", {"tipo": "horas", "horas": ["00:30", "08:00"]}, "America/Santiago", "2026-09-01", None, "2026-09-04T00:00:00-04:00", "2026-09-09T00:00:00-03:00"),
    ("hora_repetida", {"tipo": "horas", "horas": ["23:30"]}, "America/Santiago", "2026-04-01", None, "2026-04-04T00:00:00-03:00", "2026-04-06T00:00:00-04:00"),
    ("bisiesto", {"tipo": "horas", "horas": ["08:00"]}, "America/Santiago", "2028-02-27", "2028-03-01", "2028-02-27T00:00:00-03:00", "2028-03-05T00:00:00-03:00"),
    ("dias_semana", {"tipo": "horas", "horas": ["09:00"], "dias": [1, 4]}, "America/Santiago", "2026-03-01", None, "2026-03-02T00:00:00-03:00", "2026-03-16T00:00:00-03:00"),
    ("ciclo", {"tipo": "ciclo", "horas": ["21:00"], "dias_activos": 3, "dias_descanso": 2}, "America/Santiago", "2026-03-01", None, "2026-03-01T00:00:00-03:00", "2026-03-12T00:00:00-03:00"),
    ("intervalo_8h", {"tipo": "intervalo", "cada_horas": 8, "desde": "2026-04-04T08:00:00-03:00"}, "America/Santiago", "2026-04-04", None, "2026-04-04T00:00:00-03:00", "2026-04-07T00:00:00-04:00"),
    ("intervalo_desde_medio", {"tipo": "intervalo", "cada_horas": 6, "desde": "2026-03-01T07:00:00-03:00"}, "America/Santiago", "2026-03-01", "2026-03-03", "2026-03-02T10:00:00-03:00", "2026-03-05T00:00:00-03:00"),
    ("isla_de_pascua", {"tipo": "horas", "horas": ["08:00"]}, "Pacific/Easter", "2026-04-01", None, "2026-04-03T00:00:00-05:00", "2026-04-07T00:00:00-06:00"),
    ("segun_necesidad", {"tipo": "segun_necesidad"}, "America/Santiago", "2026-03-01", None, "2026-03-01T00:00:00-03:00", "2026-03-05T00:00:00-03:00"),
]
salida = []
for nombre, horario, zona, inicio, fin, desde, hasta in CASOS:
    regla = validar(horario)
    tomas = generar(MED, regla, zona, date.fromisoformat(inicio), date.fromisoformat(fin) if fin else None,
                    datetime.fromisoformat(desde), datetime.fromisoformat(hasta))
    salida.append({"nombre": nombre, "horario": regla, "zona": zona, "inicio": inicio, "fin": fin,
                   "desde": desde, "hasta": hasta,
                   "tomas": [{"id": t.id, "cuando": t.cuando.strftime("%Y-%m-%dT%H:%M:%SZ")} for t in tomas]})
print(json.dumps({"medicamento": MED, "casos": salida}, indent=1, ensure_ascii=False))
