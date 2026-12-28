import re

_FORMATO = re.compile(r"^(\d{1,8})-?([\dK])$")


class RunInvalido(ValueError):
    def __init__(self) -> None:
        super().__init__("El RUN no es válido. Revisa los números y el dígito verificador.")


def digito_verificador(cuerpo: int) -> str:
    suma, factor = 0, 2
    while cuerpo:
        suma += (cuerpo % 10) * factor
        cuerpo //= 10
        factor = 2 if factor == 7 else factor + 1
    resto = 11 - suma % 11
    return {11: "0", 10: "K"}.get(resto, str(resto))


def normalizar_run(valor: str) -> str:
    """Acepta 12.345.678-5, 12345678-5 o 123456785 (K mayúscula o minúscula). Devuelve 12345678-5."""
    limpio = valor.strip().upper().replace(".", "").replace(" ", "")
    m = _FORMATO.match(limpio)
    if not m or int(m.group(1)) == 0 or digito_verificador(int(m.group(1))) != m.group(2):
        raise RunInvalido
    return f"{int(m.group(1))}-{m.group(2)}"
