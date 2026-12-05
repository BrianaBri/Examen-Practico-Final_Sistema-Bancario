"""Servicio bancario: coordina las reglas (modelosSB) con el acceso a datos (databaseSB).

La interfaz solo habla con esta clase. Aquí se decide el orden de cada operación y se
garantiza que saldo y movimiento se guarden en la misma transacción.
"""
from __future__ import annotations

import functools
import secrets
import sqlite3
from datetime import datetime
from typing import Callable, List, Optional

from databaseSB import CuentaRepositorio, GestorBaseDatos, MovimientoRepositorio
from modelosSB import (
    Cuenta,
    CuentaNoEncontradaError,
    Dinero,
    ErrorPersistencia,
    Movimiento,
    TipoMovimiento,
    validar_titular,
)

_INTENTOS_NUMERO_UNICO = 50


def _numero_aleatorio() -> str:
    """Número de cuenta de 10 dígitos que empieza con 40 (ficticio)."""
    return f"40{secrets.randbelow(10**8):08d}"


def _ahora() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _traducir_errores_bd(metodo):
    """Convierte cualquier fallo de SQLite en un ErrorPersistencia entendible."""

    @functools.wraps(metodo)
    def envoltura(*args, **kwargs):
        try:
            return metodo(*args, **kwargs)
        except sqlite3.Error as exc:
            raise ErrorPersistencia(
                "No se pudo completar la operación por un problema con la base de datos. "
                "No se hizo ningún cambio."
            ) from exc

    return envoltura


class ServicioBancario:
    def __init__(
        self,
        gestor: GestorBaseDatos,
        generador_numeros: Callable[[], str] = _numero_aleatorio,
        reloj: Callable[[], str] = _ahora,
    ) -> None:
        self._gestor = gestor
        self._cuentas = CuentaRepositorio(gestor)
        self._movimientos = MovimientoRepositorio(gestor)
        self._generador_numeros = generador_numeros
        self._reloj = reloj

    # --- cuentas ------------------------------------------------------------------
    @_traducir_errores_bd
    def abrir_cuenta(self, titular: str) -> Cuenta:
        """Crea una cuenta con saldo $0.00 y un número que nadie más tiene."""
        nombre = validar_titular(titular)
        with self._gestor.transaccion():
            cuenta = Cuenta(
                numero=self._generar_numero_unico(),
                titular=nombre,
                saldo=Dinero.cero(),
                fecha_apertura=self._reloj(),
            )
            return self._cuentas.insertar(cuenta)

    @_traducir_errores_bd
    def buscar_cuenta(self, numero: str) -> Cuenta:
        """Busca por número exacto; lanza CuentaNoEncontradaError si no existe."""
        numero = self._limpiar_numero(numero)
        cuenta = self._cuentas.obtener_por_numero(numero)
        if cuenta is None:
            raise CuentaNoEncontradaError(f"No existe una cuenta con el número {numero}.")
        return cuenta

    @_traducir_errores_bd
    def listar_cuentas(self) -> List[Cuenta]:
        return self._cuentas.listar()

    @_traducir_errores_bd
    def filtrar_cuentas(self, texto: str) -> List[Cuenta]:
        """Cuentas cuyo número o titular contienen el texto; sin texto, todas."""
        texto = (texto or "").strip()
        return self._cuentas.buscar(texto) if texto else self._cuentas.listar()

    @_traducir_errores_bd
    def consultar_saldo(self, numero: str) -> Dinero:
        return self.buscar_cuenta(numero).saldo

    # --- operaciones --------------------------------------------------------------
    @_traducir_errores_bd
    def depositar(self, numero: str, importe_texto: str) -> Movimiento:
        importe = Dinero.desde_texto(importe_texto)
        return self._aplicar(numero, importe, TipoMovimiento.DEPOSITO)

    @_traducir_errores_bd
    def retirar(self, numero: str, importe_texto: str) -> Movimiento:
        importe = Dinero.desde_texto(importe_texto)
        return self._aplicar(numero, importe, TipoMovimiento.RETIRO)

    @_traducir_errores_bd
    def historial(self, numero: str) -> List[Movimiento]:
        cuenta = self.buscar_cuenta(numero)
        return self._movimientos.listar_por_cuenta(cuenta.id)

    # --- internos -----------------------------------------------------------------
    def _aplicar(self, numero: str, importe: Dinero, tipo: TipoMovimiento) -> Movimiento:
        """Actualiza el saldo y registra el movimiento dentro de una sola transacción.

        Si algo falla (cuenta inexistente, saldo insuficiente, error de disco) se
        revierte todo y ni el saldo ni el historial cambian.
        """
        numero = self._limpiar_numero(numero)
        with self._gestor.transaccion():
            cuenta = self._cuentas.obtener_por_numero(numero)
            if cuenta is None:
                raise CuentaNoEncontradaError(f"No existe una cuenta con el número {numero}.")

            if tipo is TipoMovimiento.DEPOSITO:
                cuenta.depositar(importe)
            else:
                cuenta.retirar(importe)

            self._cuentas.actualizar_saldo(cuenta)
            movimiento = Movimiento(
                cuenta_id=cuenta.id,
                tipo=tipo,
                importe=importe,
                saldo_resultante=cuenta.saldo,
                fecha=self._reloj(),
            )
            return self._movimientos.insertar(movimiento)

    def _generar_numero_unico(self) -> str:
        for _ in range(_INTENTOS_NUMERO_UNICO):
            numero = self._generador_numeros()
            if not self._cuentas.existe_numero(numero):
                return numero
        raise ErrorPersistencia("No se pudo generar un número de cuenta único. Intenta de nuevo.")

    @staticmethod
    def _limpiar_numero(numero: Optional[str]) -> str:
        limpio = (numero or "").strip()
        if not limpio:
            raise CuentaNoEncontradaError("Escribe o selecciona un número de cuenta.")
        return limpio
