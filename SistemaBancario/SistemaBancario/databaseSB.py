"""Acceso a datos: conexión a SQLite, esquema, transacciones y repositorios.

Aquí (y solo aquí) se escribe SQL. Todas las consultas son parametrizadas (signos ?),
nunca se arma SQL con texto que escribió el usuario.
"""
from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator, List, Optional, Union

from modelosSB import Cuenta, Dinero, Movimiento, TipoMovimiento

# --------------------------------------------------------- inicialización de la BD
# Es seguro ejecutarlo varias veces: solo crea lo que todavía no existe.
ESQUEMA_SQL = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS cuentas (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    numero_cuenta    TEXT    NOT NULL UNIQUE,
    titular          TEXT    NOT NULL CHECK (length(trim(titular)) > 0),
    saldo_centavos   INTEGER NOT NULL DEFAULT 0 CHECK (saldo_centavos >= 0),
    fecha_apertura   TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS movimientos (
    id                         INTEGER PRIMARY KEY AUTOINCREMENT,
    cuenta_id                  INTEGER NOT NULL
                               REFERENCES cuentas(id) ON DELETE RESTRICT,
    tipo                       TEXT    NOT NULL CHECK (tipo IN ('DEPOSITO', 'RETIRO')),
    importe_centavos           INTEGER NOT NULL CHECK (importe_centavos > 0),
    saldo_resultante_centavos  INTEGER NOT NULL CHECK (saldo_resultante_centavos >= 0),
    fecha                      TEXT    NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_movimientos_cuenta ON movimientos (cuenta_id, id);
"""


class GestorBaseDatos:
    """Abre la base, crea las tablas si faltan y ofrece transacciones atómicas."""

    def __init__(self, ruta: Union[str, Path]) -> None:
        self._ruta = str(ruta)
        self._conexion: Optional[sqlite3.Connection] = None

    def conectar(self) -> None:
        """Abre la conexión e inicializa el esquema (si ya existe, no lo toca)."""
        if self._ruta != ":memory:":
            Path(self._ruta).parent.mkdir(parents=True, exist_ok=True)
        # isolation_level=None deja el control de BEGIN/COMMIT en nuestras manos.
        conexion = sqlite3.connect(self._ruta, isolation_level=None)
        conexion.row_factory = sqlite3.Row
        conexion.execute("PRAGMA foreign_keys = ON")
        conexion.executescript(ESQUEMA_SQL)
        self._conexion = conexion

    @property
    def conexion(self) -> sqlite3.Connection:
        if self._conexion is None:
            raise RuntimeError("La base de datos no está conectada; llama a conectar().")
        return self._conexion

    def cerrar(self) -> None:
        if self._conexion is not None:
            self._conexion.close()
            self._conexion = None

    @contextmanager
    def transaccion(self) -> Iterator[sqlite3.Connection]:
        """Todo lo que ocurra dentro se guarda junto o no se guarda nada.

        BEGIN IMMEDIATE reserva la escritura desde el inicio, de modo que la lectura
        del saldo y su actualización no se pueden mezclar con otra operación.
        """
        conexion = self.conexion
        conexion.execute("BEGIN IMMEDIATE")
        try:
            yield conexion
            conexion.execute("COMMIT")
        except BaseException:
            if conexion.in_transaction:
                conexion.execute("ROLLBACK")
            raise


# ----------------------------------------------------------------- repositorios

_COLUMNAS_CUENTA = "id, numero_cuenta, titular, saldo_centavos, fecha_apertura"


class CuentaRepositorio:
    def __init__(self, gestor: GestorBaseDatos) -> None:
        self._gestor = gestor

    def insertar(self, cuenta: Cuenta) -> Cuenta:
        cursor = self._gestor.conexion.execute(
            "INSERT INTO cuentas (numero_cuenta, titular, saldo_centavos, fecha_apertura) "
            "VALUES (?, ?, ?, ?)",
            (cuenta.numero, cuenta.titular, cuenta.saldo.centavos, cuenta.fecha_apertura),
        )
        cuenta.id = cursor.lastrowid
        return cuenta

    def existe_numero(self, numero: str) -> bool:
        fila = self._gestor.conexion.execute(
            "SELECT 1 FROM cuentas WHERE numero_cuenta = ?", (numero,)
        ).fetchone()
        return fila is not None

    def obtener_por_numero(self, numero: str) -> Optional[Cuenta]:
        fila = self._gestor.conexion.execute(
            f"SELECT {_COLUMNAS_CUENTA} FROM cuentas WHERE numero_cuenta = ?", (numero,)
        ).fetchone()
        return self._a_cuenta(fila) if fila else None

    def listar(self) -> List[Cuenta]:
        filas = self._gestor.conexion.execute(
            f"SELECT {_COLUMNAS_CUENTA} FROM cuentas ORDER BY id"
        ).fetchall()
        return [self._a_cuenta(fila) for fila in filas]

    def buscar(self, texto: str) -> List[Cuenta]:
        """Cuentas cuyo número o titular contienen el texto (búsqueda parcial)."""
        escapado = texto.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        patron = f"%{escapado}%"
        filas = self._gestor.conexion.execute(
            f"SELECT {_COLUMNAS_CUENTA} FROM cuentas "
            "WHERE numero_cuenta LIKE ? ESCAPE '\\' OR titular LIKE ? ESCAPE '\\' "
            "ORDER BY id",
            (patron, patron),
        ).fetchall()
        return [self._a_cuenta(fila) for fila in filas]

    def actualizar_saldo(self, cuenta: Cuenta) -> None:
        self._gestor.conexion.execute(
            "UPDATE cuentas SET saldo_centavos = ? WHERE id = ?",
            (cuenta.saldo.centavos, cuenta.id),
        )

    @staticmethod
    def _a_cuenta(fila: sqlite3.Row) -> Cuenta:
        return Cuenta(
            id=fila["id"],
            numero=fila["numero_cuenta"],
            titular=fila["titular"],
            saldo=Dinero(fila["saldo_centavos"]),
            fecha_apertura=fila["fecha_apertura"],
        )


class MovimientoRepositorio:
    def __init__(self, gestor: GestorBaseDatos) -> None:
        self._gestor = gestor

    def insertar(self, movimiento: Movimiento) -> Movimiento:
        cursor = self._gestor.conexion.execute(
            "INSERT INTO movimientos "
            "(cuenta_id, tipo, importe_centavos, saldo_resultante_centavos, fecha) "
            "VALUES (?, ?, ?, ?, ?)",
            (
                movimiento.cuenta_id,
                movimiento.tipo.value,
                movimiento.importe.centavos,
                movimiento.saldo_resultante.centavos,
                movimiento.fecha,
            ),
        )
        movimiento.id = cursor.lastrowid
        return movimiento

    def listar_por_cuenta(self, cuenta_id: int) -> List[Movimiento]:
        """Del más reciente al más antiguo."""
        filas = self._gestor.conexion.execute(
            "SELECT id, cuenta_id, tipo, importe_centavos, saldo_resultante_centavos, fecha "
            "FROM movimientos WHERE cuenta_id = ? ORDER BY id DESC",
            (cuenta_id,),
        ).fetchall()
        return [
            Movimiento(
                id=f["id"],
                cuenta_id=f["cuenta_id"],
                tipo=TipoMovimiento(f["tipo"]),
                importe=Dinero(f["importe_centavos"]),
                saldo_resultante=Dinero(f["saldo_resultante_centavos"]),
                fecha=f["fecha"],
            )
            for f in filas
        ]
