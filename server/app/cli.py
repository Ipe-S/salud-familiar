"""Comandos de administración. Uso: docker compose exec api python -m app.cli <comando> --help"""

import argparse
import getpass
import sys
from datetime import date

from sqlalchemy.orm import Session

from app import respaldos
from app.cuentas import servicio
from app.db import get_engine


def _leer_contrasena() -> str:
    if not sys.stdin.isatty():
        return sys.stdin.readline().rstrip("\n")
    primera = getpass.getpass("Contraseña (mínimo 12 caracteres): ")
    if getpass.getpass("Repite la contraseña: ") != primera:
        raise SystemExit("Las contraseñas no coinciden.")
    return primera


def _crear_cuenta(db: Session, args: argparse.Namespace) -> None:
    cuenta = servicio.create_account(
        db,
        username=args.usuario,
        password=_leer_contrasena(),
        name=args.nombre,
        birth_date=date.fromisoformat(args.nacimiento),
        relationship=args.parentesco,
        is_admin=args.admin,
    )
    tipo = "administradora" if cuenta.is_admin else "normal"
    print(f"Cuenta {tipo} creada: {cuenta.username}")


def _desactivar(db: Session, args: argparse.Namespace) -> None:
    servicio.set_status(db, args.usuario, "desactivada")
    print("Cuenta desactivada y sesiones cerradas en todos sus dispositivos.")


def _reactivar(db: Session, args: argparse.Namespace) -> None:
    servicio.set_status(db, args.usuario, "activa")
    print("Cuenta reactivada. Debe volver a ingresar en sus dispositivos.")


def _codigo(db: Session, args: argparse.Namespace) -> None:
    codigo, _ = servicio.create_recovery_code(db, args.usuario, created_by=None)
    minutos = int(servicio.RECOVERY_TTL.total_seconds() // 60)
    print(f"Código de recuperación: {codigo}")
    print(f"Sirve una sola vez y vence en {minutos} minutos.")


def _registrar_respaldo(db: Session, args: argparse.Namespace) -> None:
    respaldos.registrar(db, args.destino, args.estado == "ok", args.tamano,
                        None if args.verificacion is None else args.verificacion == "ok", args.error)
    print(f"Respaldo {args.destino} registrado: {args.estado}.")


def _cargar_ges(db: Session, args: argparse.Namespace) -> None:
    from pathlib import Path

    from app.ges import catalogo

    v = catalogo.cargar_archivo(db, Path(args.archivo), activar=not args.sin_activar)
    total = len(catalogo.json.loads(Path(args.archivo).read_text(encoding="utf-8"))["problemas"])
    print(f"Catálogo GES {v.version} cargado: {total} problemas" + ("" if args.sin_activar else ", ahora vigente") + ".")


def _verificar_documentos(db: Session, args: argparse.Namespace) -> None:
    """Descifra cada página y compara su huella. Se usa al restaurar y para revisar el almacén."""
    from sqlalchemy import select

    from app.documentos import almacen
    from app.models import DocumentPage

    correctas, danadas = 0, 0
    for p in db.scalars(select(DocumentPage)):
        try:
            almacen.leer(p.document_id, p.number, p.storage_name, p.sha256)
            correctas += 1
        except almacen.ArchivoDanado:
            danadas += 1
    print(f"Páginas de documentos verificadas: {correctas} correctas, {danadas} dañadas o faltantes.")
    if danadas:
        raise ValueError("Hay documentos que no se pueden abrir: revisa la clave y la carpeta de documentos.")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.cli", description="Administración de cuentas.")
    sub = parser.add_subparsers(dest="comando", required=True)

    crear = sub.add_parser("crear-cuenta", help="Crea un integrante con su cuenta. Pide la contraseña.")
    crear.add_argument("--usuario", required=True)
    crear.add_argument("--nombre", required=True)
    crear.add_argument("--nacimiento", required=True, help="Fecha de nacimiento, AAAA-MM-DD")
    crear.add_argument("--parentesco", required=True, help="Por ejemplo: madre, hijo, abuela")
    crear.add_argument("--admin", action="store_true", help="Administrador de la familia")
    crear.set_defaults(func=_crear_cuenta)

    for nombre, func, ayuda in (
        ("desactivar-cuenta", _desactivar, "Bloquea la cuenta y cierra todas sus sesiones."),
        ("reactivar-cuenta", _reactivar, "Vuelve a permitir el ingreso."),
        ("codigo-recuperacion", _codigo, "Emergencia: genera un código de recuperación de 1 hora."),
    ):
        p = sub.add_parser(nombre, help=ayuda)
        p.add_argument("--usuario", required=True)
        p.set_defaults(func=func)

    resp = sub.add_parser("registrar-respaldo", help="Lo usa el script de respaldo para informar el resultado.")
    resp.add_argument("--destino", required=True, choices=["local", "externo"])
    resp.add_argument("--estado", required=True, choices=["ok", "fallo"])
    resp.add_argument("--tamano", type=int, help="Bytes agregados al repositorio")
    resp.add_argument("--verificacion", choices=["ok", "fallo"], help="Resultado de restic check")
    resp.add_argument("--error", help="Código corto del paso que falló, sin datos personales")
    resp.set_defaults(func=_registrar_respaldo)

    ges = sub.add_parser("cargar-catalogo-ges", help="Carga una versión nueva del catálogo GES (docs/ges.md).")
    ges.add_argument("archivo", help="Archivo JSON con versión, decreto, fuente y problemas")
    ges.add_argument("--sin-activar", action="store_true", help="Cargarla sin reemplazar la vigente")
    ges.set_defaults(func=_cargar_ges)

    verificar = sub.add_parser("verificar-documentos", help="Comprueba que cada documento se puede descifrar y no fue alterado.")
    verificar.set_defaults(func=_verificar_documentos)

    args = parser.parse_args(argv)
    with Session(get_engine()) as db:
        try:
            args.func(db, args)
        except servicio.NoEncontrado:
            print("No existe una cuenta con ese usuario.", file=sys.stderr)
            return 1
        except ValueError as e:
            print(str(e), file=sys.stderr)
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
