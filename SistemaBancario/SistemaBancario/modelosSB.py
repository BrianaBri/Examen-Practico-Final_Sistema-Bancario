"""Modelos y reglas del negocio bancario (no saben nada de Tkinter ni de SQLite).

Aquí viven:
  * Los errores propios, con mensajes pensados para mostrarse al usuario.
  * Dinero: un importe exacto, guardado en centavos para no arrastrar errores de float.
  * Cuenta: conoce su saldo y es la única que lo modifica (depositar / retirar).
  * Movimiento: el registro de una operación ya realizada.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from enum import Enum
from typing import Optional

# --------------------------------------------------------------------- errores


class ErrorBancario(Exception):
    """Base de los errores de negocio; su mensaje se puede mostrar tal cual."""


class TitularInvalidoError(ErrorBancario):
    """El nombre del titular está vacío o incompleto."""


class ImporteInvalidoError(ErrorBancario):
    """El importe no es positivo, no es numérico o trae más de dos decimales."""


class CuentaNoEncontradaError(ErrorBancario):
    """No existe una cuenta con el número indicado."""


class SaldoInsuficienteError(ErrorBancario):
    """El retiro pide más dinero del que hay en la cuenta."""


class ErrorPersistencia(ErrorBancario):
    """Falló algo al leer o escribir en la base de datos."""


# ----------------------------------------------------------------------- dinero

CENTAVOS_POR_PESO = 100
IMPORTE_MAXIMO_CENTAVOS = 1_000_000_000 * CENTAVOS_POR_PESO  # mil millones por operación

# Enteros simples (1000) o con comas de millar bien puestas (1,000), y decimales opcionales.
_PATRON_IMPORTE = re.compile(r"(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.(\d+))?", re.ASCII)


@dataclass(frozen=True, order=True)
class Dinero:
    """Importe en pesos, almacenado como número entero de centavos."""

    centavos: int = 0

    def __post_init__(self) -> None:
        if not isinstance(self.centavos, int) or self.centavos < 0:
            raise ValueError("El dinero se guarda como centavos enteros y no negativos.")

    @classmethod
    def cero(cls) -> "Dinero":
        return cls(0)

    @classmethod
    def desde_texto(cls, texto: str) -> "Dinero":
        """Convierte lo que escribió la persona en un importe válido y positivo.

        Acepta "1000", "1,000.50", "$650" o "0.01". Rechaza vacíos, letras, negativos,
        cero, más de dos decimales y cantidades absurdamente grandes.
        """
        limpio = (texto or "").strip()
        if limpio.startswith("$"):
            limpio = limpio[1:].strip()
        if not limpio:
            raise ImporteInvalidoError("Escribe un importe para continuar.")
        if limpio.startswith("-"):
            raise ImporteInvalidoError(
                "El importe debe ser mayor que cero; no se aceptan valores negativos."
            )

        coincidencia = _PATRON_IMPORTE.fullmatch(limpio)
        if coincidencia is None:
            raise ImporteInvalidoError(
                "Importe inválido. Usa solo números, por ejemplo 1000 o 1,000.50."
            )
        decimales = coincidencia.group(1) or ""
        if len(decimales) > 2:
            raise ImporteInvalidoError("El importe admite como máximo dos decimales.")

        parte_entera = limpio.split(".")[0].replace(",", "")
        centavos = int(parte_entera) * CENTAVOS_POR_PESO + int(decimales.ljust(2, "0"))
        if centavos == 0:
            raise ImporteInvalidoError("El importe debe ser mayor que cero.")
        if centavos > IMPORTE_MAXIMO_CENTAVOS:
            raise ImporteInvalidoError(
                f"El importe máximo por operación es {cls(IMPORTE_MAXIMO_CENTAVOS)}."
            )
        return cls(centavos)

    def __add__(self, otro: "Dinero") -> "Dinero":
        return Dinero(self.centavos + otro.centavos)

    def __sub__(self, otro: "Dinero") -> "Dinero":
        return Dinero(self.centavos - otro.centavos)  # lanza ValueError si quedara negativo

    def __str__(self) -> str:
        pesos, centavos = divmod(self.centavos, CENTAVOS_POR_PESO)
        return f"${pesos:,}.{centavos:02d}"


def validar_titular(texto: str) -> str:
    """Devuelve el nombre normalizado o lanza TitularInvalidoError si está incompleto.

    "Completo" significa al menos nombre y apellido, escritos solo con letras
    (se permiten acentos, ñ, guiones, apóstrofos y un punto en iniciales).
    """
    nombre = " ".join((texto or "").split())
    if not nombre:
        raise TitularInvalidoError("Escribe el nombre completo del titular.")
    if len(nombre) > 80:
        raise TitularInvalidoError("El nombre del titular no puede pasar de 80 caracteres.")

    palabras = nombre.split(" ")
    for palabra in palabras:
        solo_letras = palabra.replace("-", "").replace("'", "").replace("’", "").rstrip(".")
        if not solo_letras or not solo_letras.isalpha():
            raise TitularInvalidoError(
                "El nombre solo puede llevar letras, espacios, guiones y apóstrofos."
            )
    palabras_reales = [p for p in palabras if len(p.rstrip(".")) >= 2]
    if len(palabras) < 2 or len(palabras_reales) < 2:
        raise TitularInvalidoError(
            "El nombre está incompleto: escribe al menos nombre y apellido."
        )
    return nombre


# ---------------------------------------------------------------- cuenta y movimiento


class TipoMovimiento(str, Enum):
    DEPOSITO = "DEPOSITO"
    RETIRO = "RETIRO"

    @property
    def etiqueta(self) -> str:
        return "Depósito" if self is TipoMovimiento.DEPOSITO else "Retiro"


@dataclass
class Cuenta:
    """Cuenta bancaria. Solo ella decide si un depósito o retiro es posible."""

    numero: str
    titular: str
    saldo: Dinero
    fecha_apertura: str
    id: Optional[int] = None

    def depositar(self, importe: Dinero) -> None:
        self._exigir_importe_positivo(importe)
        self.saldo = self.saldo + importe

    def retirar(self, importe: Dinero) -> None:
        self._exigir_importe_positivo(importe)
        if importe > self.saldo:
            raise SaldoInsuficienteError(
                f"Saldo insuficiente: intentas retirar {importe} y solo tienes {self.saldo} disponibles."
            )
        self.saldo = self.saldo - importe

    @staticmethod
    def _exigir_importe_positivo(importe: Dinero) -> None:
        if importe.centavos <= 0:
            raise ImporteInvalidoError("El importe debe ser mayor que cero.")


@dataclass
class Movimiento:
    """Una operación ya realizada sobre una cuenta."""

    cuenta_id: int
    tipo: TipoMovimiento
    importe: Dinero
    saldo_resultante: Dinero
    fecha: str
    id: Optional[int] = None
