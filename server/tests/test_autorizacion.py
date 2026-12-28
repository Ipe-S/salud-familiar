import uuid

import pytest

from app.familia.autorizacion import (
    Contexto, Nivel, Privacidad, authorize, puede_administrar_permisos, puede_ver_basico,
)
from tests.conftest import dar_permiso

CUENTA, INTEGRANTE, OTRO = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()


def ctx(rol: str, adulto: bool = True, tiene_cuenta: bool = True) -> Contexto:
    titular = rol.startswith("titular")
    return Contexto(
        cuenta_id=CUENTA, cuenta_integrante_id=INTEGRANTE if titular else OTRO, es_admin=rol.startswith("admin"),
        integrante_id=INTEGRANTE, integrante_adulto=adulto, integrante_tiene_cuenta=tiene_cuenta,
        nivel_otorgado={"ver": Nivel.VER, "gestionar": Nivel.GESTIONAR}.get(rol.split("_")[-1], Nivel.NINGUNO),
    )


ROLES = {
    "titular_adulto": ctx("titular", adulto=True),
    "titular_menor": ctx("titular", adulto=False),
    "admin_sin_permiso": ctx("admin_sin"),
    "admin_con_ver": ctx("admin_ver"),
    "familiar_ver": ctx("familiar_ver"),
    "familiar_gestionar": ctx("familiar_gestionar"),
    "familiar_sin_permiso": ctx("familiar_sin"),
}
PRIVACIDAD = {
    "normal": None,
    "privado": Privacidad(privado=True),
    "privado_compartido": Privacidad(privado=True, cuentas_permitidas=frozenset({CUENTA})),
}
# (rol, acción): resultado para (normal, privado, privado_compartido)
MATRIZ = {
    ("titular_adulto", "ver"): (True, True, True),
    ("titular_adulto", "gestionar"): (True, True, True),
    ("titular_menor", "ver"): (True, True, True),
    ("titular_menor", "gestionar"): (False, False, False),
    ("admin_sin_permiso", "ver"): (False, False, False),
    ("admin_sin_permiso", "gestionar"): (False, False, False),
    ("admin_con_ver", "ver"): (True, False, True),
    ("admin_con_ver", "gestionar"): (False, False, False),
    ("familiar_ver", "ver"): (True, False, True),
    ("familiar_ver", "gestionar"): (False, False, False),
    ("familiar_gestionar", "ver"): (True, False, True),
    ("familiar_gestionar", "gestionar"): (True, False, True),
    ("familiar_sin_permiso", "ver"): (False, False, False),
    ("familiar_sin_permiso", "gestionar"): (False, False, False),
}


@pytest.mark.parametrize("rol, accion, privacidad", [
    (r, a, p) for r in ROLES for a in ("ver", "gestionar") for p in PRIVACIDAD
])
def test_matriz_authorize(rol, accion, privacidad):
    esperado = MATRIZ[(rol, accion)][list(PRIVACIDAD).index(privacidad)]
    assert authorize(ROLES[rol], accion, PRIVACIDAD[privacidad]) is esperado


def test_la_matriz_cubre_todos_los_casos():
    assert set(MATRIZ) == {(r, a) for r in ROLES for a in ("ver", "gestionar")}


@pytest.mark.parametrize("rol, esperado", [
    ("titular_adulto", True), ("admin_sin_permiso", True), ("familiar_ver", True), ("familiar_sin_permiso", False),
])
def test_nombre_y_parentesco(rol, esperado):
    assert puede_ver_basico(ROLES[rol]) is esperado


# Quién administra los permisos según el tipo de integrante
ADMINISTRA = {
    "adulto_con_cuenta": {"titular_adulto": True, "admin_sin_permiso": False, "familiar_gestionar": False,
                          "familiar_ver": False, "familiar_sin_permiso": False},
    "adulto_sin_cuenta": {"admin_sin_permiso": True, "familiar_gestionar": True, "familiar_ver": False,
                          "familiar_sin_permiso": False},
    "menor_con_cuenta": {"titular_menor": False, "admin_sin_permiso": True, "familiar_gestionar": True,
                         "familiar_ver": False},
}
TIPOS = {"adulto_con_cuenta": (True, True), "adulto_sin_cuenta": (True, False), "menor_con_cuenta": (False, True)}


@pytest.mark.parametrize("tipo, rol", [(t, r) for t, roles in ADMINISTRA.items() for r in roles])
def test_quien_administra_permisos(tipo, rol):
    adulto, tiene_cuenta = TIPOS[tipo]
    c = ctx("titular" if rol.startswith("titular") else rol, adulto=adulto, tiene_cuenta=tiene_cuenta)
    assert puede_administrar_permisos(c) is ADMINISTRA[tipo][rol]


# --- Escenarios de access-control a través de la API ---

def test_gestionar_permite_registrar_y_ver_solo_lectura_rechaza(client, familia):
    abuela, hija, primo = familia["abuela"], familia["t"]["hija.prueba"], familia["t"]["primo.prueba"]
    dar_permiso(client, familia, abuela, "hija.prueba", "gestionar")
    dar_permiso(client, familia, abuela, "primo.prueba", "ver")
    url = f"/integrantes/{abuela}/prevision"
    assert client.post(url, json={"tipo": "fonasa", "tramo": "A", "desde": "2025-01-01"}, headers=hija).status_code == 201

    r = client.post(url, json={"tipo": "particular", "desde": "2026-01-01"}, headers=primo)
    assert r.status_code == 403
    assert [p["tipo"] for p in client.get(url, headers=primo).json()] == ["fonasa"]
    assert client.patch(f"/integrantes/{abuela}", json={"nacimiento": "1950-01-01"}, headers=primo).status_code == 404


def test_sin_permiso_responde_como_si_no_existiera(client, familia):
    primo = familia["t"]["primo.prueba"]
    existente = client.get(f"/integrantes/{familia['abuela']}/prevision", headers=primo)
    inexistente = client.get(f"/integrantes/{uuid.uuid4()}/prevision", headers=primo)
    assert existente.status_code == inexistente.status_code == 404
    assert existente.json() == inexistente.json()
    assert [i["nombre"] for i in client.get("/integrantes", headers=primo).json()] == ["Integrante ficticio primo.prueba"]


def test_titular_revoca_y_el_familiar_pierde_acceso(client, familia):
    hija = familia["cuentas"]["hija.prueba"]
    t_hija, t_primo = familia["t"]["hija.prueba"], familia["t"]["primo.prueba"]
    yo = hija.member_id
    assert dar_permiso(client, familia, yo, "primo.prueba", "ver", como="hija.prueba").status_code == 204
    assert client.get(f"/integrantes/{yo}", headers=t_primo).status_code == 200

    assert client.delete(f"/integrantes/{yo}/permisos/{familia['cuentas']['primo.prueba'].id}", headers=t_hija).status_code == 204
    assert client.get(f"/integrantes/{yo}", headers=t_primo).status_code == 404


def test_administrador_sin_acceso_clinico_a_adulto_con_cuenta(client, familia):
    admin, hija = familia["t"]["admin.prueba"], familia["cuentas"]["hija.prueba"]
    ficha = client.get(f"/integrantes/{hija.member_id}", headers=admin).json()
    assert {k for k, v in ficha.items() if v is not None} == {"id", "nombre", "parentesco", "acceso", "archivado"} and ficha["acceso"] == "basico"
    assert client.get(f"/integrantes/{hija.member_id}/prevision", headers=admin).status_code == 404
    assert dar_permiso(client, familia, hija.member_id, "admin.prueba", "ver").status_code == 403
    assert client.get(f"/integrantes/{hija.member_id}/permisos", headers=admin).status_code == 403

    assert dar_permiso(client, familia, hija.member_id, "admin.prueba", "ver", como="hija.prueba").status_code == 204
    assert client.get(f"/integrantes/{hija.member_id}", headers=admin).json()["acceso"] == "ver"
