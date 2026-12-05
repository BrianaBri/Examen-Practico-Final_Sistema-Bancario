"""Pruebas del sistema bancario.

    python pruebasSB.py               ejecuta las pruebas automáticas (unittest)
    python pruebasSB.py --evidencia   ejecuta las pruebas mínimas del examen y escribe
                                      "Evidencia de Pruebas.md" con lo esperado y lo obtenido
"""
import json
import platform
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from databaseSB import GestorBaseDatos
from modelosSB import (
    CuentaNoEncontradaError,
    Dinero,
    ErrorBancario,
    ErrorPersistencia,
    ImporteInvalidoError,
    SaldoInsuficienteError,
    TipoMovimiento,
    TitularInvalidoError,
    validar_titular,
)
from serviciosSB import ServicioBancario

CARPETA = Path(__file__).resolve().parent


class PruebasDinero(unittest.TestCase):
    def test_importes_validos(self):
        casos = {"1000": 100000, "1,000.50": 100050, "$650": 65000, "0.01": 1, "12.5": 1250, " 99.99 ": 9999}
        for texto, centavos in casos.items():
            with self.subTest(texto=texto):
                self.assertEqual(Dinero.desde_texto(texto).centavos, centavos)

    def test_importes_invalidos(self):
        for texto in ["", "   ", "abc", "-5", "0", "0.00", "10.999", "1e3", "1,00", "NaN", "5.", ".5",
                      "1,0000", "٣٠", "1 000", "$", "10$", "1.000.000", "99999999999"]:
            with self.subTest(texto=texto):
                with self.assertRaises(ImporteInvalidoError):
                    Dinero.desde_texto(texto)

    def test_formato(self):
        self.assertEqual(str(Dinero(0)), "$0.00")
        self.assertEqual(str(Dinero(65000)), "$650.00")
        self.assertEqual(str(Dinero(123456789)), "$1,234,567.89")

    def test_no_permite_dinero_negativo(self):
        with self.assertRaises(ValueError):
            Dinero(5) - Dinero(10)


class PruebasTitular(unittest.TestCase):
    def test_nombres_validos(self):
        self.assertEqual(validar_titular("  María   de los Ángeles Pérez "), "María de los Ángeles Pérez")
        self.assertEqual(validar_titular("Ana López"), "Ana López")
        self.assertEqual(validar_titular("José A. Núñez-O'Brien"), "José A. Núñez-O'Brien")

    def test_nombres_invalidos(self):
        for texto in ["", "   ", "Ana", "A B", "Ana 123", "Ana López@", "x" * 81, "Ana'); DROP TABLE cuentas;--"]:
            with self.subTest(texto=texto):
                with self.assertRaises(TitularInvalidoError):
                    validar_titular(texto)


class BaseConBD(unittest.TestCase):
    def setUp(self):
        self.carpeta = Path(tempfile.mkdtemp())
        self.ruta = self.carpeta / "prueba.db"
        self.gestor = GestorBaseDatos(self.ruta)
        self.gestor.conectar()
        self.servicio = ServicioBancario(self.gestor)

    def tearDown(self):
        self.gestor.cerrar()
        shutil.rmtree(self.carpeta, ignore_errors=True)

    def reiniciar(self):
        """Cierra y vuelve a abrir la base, como si se reiniciara la aplicación."""
        self.gestor.cerrar()
        self.gestor = GestorBaseDatos(self.ruta)
        self.gestor.conectar()
        self.servicio = ServicioBancario(self.gestor)

    def contar(self, tabla):
        return self.gestor.conexion.execute(f"SELECT COUNT(*) FROM {tabla}").fetchone()[0]


class PruebasApertura(BaseConBD):
    def test_cuenta_inicia_en_cero(self):
        cuenta = self.servicio.abrir_cuenta("Ana López")
        self.assertEqual(str(cuenta.saldo), "$0.00")
        self.assertEqual(str(self.servicio.consultar_saldo(cuenta.numero)), "$0.00")

    def test_numeros_unicos(self):
        numeros = {self.servicio.abrir_cuenta(f"Persona Número{chr(65 + i)}").numero for i in range(25)}
        self.assertEqual(len(numeros), 25)

    def test_si_el_numero_se_repite_se_genera_otro(self):
        secuencia = iter(["4000000001", "4000000001", "4000000002"])
        servicio = ServicioBancario(self.gestor, generador_numeros=lambda: next(secuencia))
        primera = servicio.abrir_cuenta("Ana López")
        segunda = servicio.abrir_cuenta("Luis Mora")
        self.assertEqual((primera.numero, segunda.numero), ("4000000001", "4000000002"))

    def test_titular_incompleto_no_crea_cuenta(self):
        with self.assertRaises(TitularInvalidoError):
            self.servicio.abrir_cuenta("Ana")
        self.assertEqual(self.contar("cuentas"), 0)

    def test_buscar_por_numero(self):
        cuenta = self.servicio.abrir_cuenta("Ana López")
        self.assertEqual(self.servicio.buscar_cuenta(f"  {cuenta.numero} ").titular, "Ana López")
        with self.assertRaises(CuentaNoEncontradaError):
            self.servicio.buscar_cuenta("9999999999")
        with self.assertRaises(CuentaNoEncontradaError):
            self.servicio.buscar_cuenta("")

    def test_consulta_parametrizada_resiste_inyeccion(self):
        self.servicio.abrir_cuenta("Ana López")
        with self.assertRaises(CuentaNoEncontradaError):
            self.servicio.buscar_cuenta("' OR '1'='1")
        with self.assertRaises(CuentaNoEncontradaError):
            self.servicio.buscar_cuenta("1'; DROP TABLE cuentas;--")
        self.assertEqual(self.contar("cuentas"), 1)


class PruebasOperaciones(BaseConBD):
    def setUp(self):
        super().setUp()
        self.cuenta = self.servicio.abrir_cuenta("Ana López")
        self.numero = self.cuenta.numero

    def saldo(self):
        return str(self.servicio.consultar_saldo(self.numero))

    def test_flujo_minimo_del_examen(self):
        self.assertEqual(self.saldo(), "$0.00")
        self.servicio.depositar(self.numero, "1000.00")
        self.assertEqual(self.saldo(), "$1,000.00")
        self.servicio.retirar(self.numero, "350.00")
        self.assertEqual(self.saldo(), "$650.00")

        with self.assertRaises(SaldoInsuficienteError):
            self.servicio.retirar(self.numero, "700.00")
        with self.assertRaises(ImporteInvalidoError):
            self.servicio.depositar(self.numero, "abc")
        self.assertEqual(self.saldo(), "$650.00")
        self.assertEqual(len(self.servicio.historial(self.numero)), 2)

        self.reiniciar()
        self.assertEqual(self.saldo(), "$650.00")
        self.assertEqual(len(self.servicio.historial(self.numero)), 2)

        self.servicio.retirar(self.numero, "650.00")
        self.assertEqual(self.saldo(), "$0.00")

    def test_rechazos_dejan_saldo_e_historial_intactos(self):
        self.servicio.depositar(self.numero, "100")
        movimientos_antes = self.contar("movimientos")
        for texto in ["", "abc", "-1", "0", "1.234"]:
            with self.subTest(texto=texto):
                with self.assertRaises(ImporteInvalidoError):
                    self.servicio.depositar(self.numero, texto)
                with self.assertRaises(ImporteInvalidoError):
                    self.servicio.retirar(self.numero, texto)
        with self.assertRaises(SaldoInsuficienteError):
            self.servicio.retirar(self.numero, "100.01")
        self.assertEqual(self.saldo(), "$100.00")
        self.assertEqual(self.contar("movimientos"), movimientos_antes)

    def test_cuenta_inexistente(self):
        with self.assertRaises(CuentaNoEncontradaError):
            self.servicio.depositar("1234567890", "10")
        with self.assertRaises(CuentaNoEncontradaError):
            self.servicio.retirar("1234567890", "10")
        self.assertEqual(self.contar("movimientos"), 0)

    def test_retiro_por_todo_el_saldo_deja_cero(self):
        self.servicio.depositar(self.numero, "1,234.56")
        self.servicio.retirar(self.numero, "1234.56")
        self.assertEqual(self.saldo(), "$0.00")

    def test_decimales_exactos(self):
        for _ in range(10):
            self.servicio.depositar(self.numero, "0.10")
        self.assertEqual(self.saldo(), "$1.00")  # con float esto daría 0.9999999

    def test_historial_guarda_tipo_importe_fecha_y_orden(self):
        self.servicio.depositar(self.numero, "500")
        self.servicio.retirar(self.numero, "120.25")
        reciente, antiguo = self.servicio.historial(self.numero)
        self.assertEqual((reciente.tipo, str(reciente.importe), str(reciente.saldo_resultante)),
                         (TipoMovimiento.RETIRO, "$120.25", "$379.75"))
        self.assertEqual((antiguo.tipo, str(antiguo.importe)), (TipoMovimiento.DEPOSITO, "$500.00"))
        self.assertRegex(reciente.fecha, r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$")

    def test_saldo_y_movimiento_van_en_la_misma_transaccion(self):
        """Si falla el registro del movimiento, el saldo también se revierte."""
        self.servicio.depositar(self.numero, "100")

        def falla(_movimiento):
            raise sqlite3.OperationalError("disco lleno (simulado)")

        self.servicio._movimientos.insertar = falla
        with self.assertRaises(ErrorPersistencia):
            self.servicio.depositar(self.numero, "50")
        self.assertEqual(self.saldo(), "$100.00")
        self.assertEqual(self.contar("movimientos"), 1)

    def test_cada_cuenta_tiene_su_propio_historial(self):
        otra = self.servicio.abrir_cuenta("Luis Mora")
        self.servicio.depositar(self.numero, "10")
        self.servicio.depositar(otra.numero, "20")
        self.servicio.depositar(otra.numero, "30")
        self.assertEqual(len(self.servicio.historial(self.numero)), 1)
        self.assertEqual(len(self.servicio.historial(otra.numero)), 2)


class PruebasBaseDeDatos(BaseConBD):
    def test_las_claves_foraneas_estan_activas(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.gestor.conexion.execute(
                "INSERT INTO movimientos (cuenta_id, tipo, importe_centavos, saldo_resultante_centavos, fecha) "
                "VALUES (999, 'DEPOSITO', 100, 100, '2026-01-01 00:00:00')"
            )

    def test_la_base_rechaza_saldos_negativos(self):
        self.servicio.abrir_cuenta("Ana López")
        with self.assertRaises(sqlite3.IntegrityError):
            self.gestor.conexion.execute("UPDATE cuentas SET saldo_centavos = -1")

    def test_cuentas_persisten_tras_reiniciar(self):
        numero = self.servicio.abrir_cuenta("Ana López").numero
        self.reiniciar()
        self.assertEqual(self.servicio.buscar_cuenta(numero).titular, "Ana López")
        self.assertEqual(len(self.servicio.listar_cuentas()), 1)


class PruebasBusqueda(BaseConBD):
    def test_filtrar_por_nombre_y_por_numero(self):
        ana = self.servicio.abrir_cuenta("Ana López")
        luis = self.servicio.abrir_cuenta("Luis Mora")
        self.assertEqual([c.titular for c in self.servicio.filtrar_cuentas("mor")], ["Luis Mora"])
        self.assertEqual([c.numero for c in self.servicio.filtrar_cuentas(ana.numero[:6])], [ana.numero])
        self.assertEqual(len(self.servicio.filtrar_cuentas("")), 2)
        self.assertEqual(self.servicio.filtrar_cuentas("zzz"), [])
        self.assertEqual(self.servicio.filtrar_cuentas("%"), [])  # el comodín se trata como texto
        self.assertIn(luis.numero, [c.numero for c in self.servicio.filtrar_cuentas("")])


# ======================================================================= evidencia
def _intentar(funcion):
    try:
        funcion()
        return "Operación aceptada"
    except ErrorBancario as error:
        return f"Rechazada: {error}"


def _leer_en_proceso_nuevo(ruta_bd, numero):
    """Abre la base desde un proceso de Python nuevo, como si se reiniciara la aplicación."""
    codigo = (
        "import json,sys;sys.path.insert(0,sys.argv[1]);"
        "from databaseSB import GestorBaseDatos;from serviciosSB import ServicioBancario;"
        "g=GestorBaseDatos(sys.argv[2]);g.conectar();s=ServicioBancario(g);"
        "print(json.dumps({'saldo':str(s.consultar_saldo(sys.argv[3])),"
        "'movimientos':len(s.historial(sys.argv[3]))}));g.cerrar()"
    )
    salida = subprocess.run([sys.executable, "-c", codigo, str(CARPETA), str(ruta_bd), numero],
                            capture_output=True, text=True, check=True)
    return json.loads(salida.stdout)


def generar_evidencia():
    resultados = []

    def registrar(paso, accion, esperado, obtenido, ok=None):
        resultados.append((paso, accion, esperado, obtenido, esperado == obtenido if ok is None else ok))

    def registrar_rechazo(paso, accion, fragmento, resultado, estado_esperado=None, estado_real=None):
        ok = resultado.startswith("Rechazada") and fragmento in resultado.lower()
        esperado = f'Rechazada con un mensaje que menciona "{fragmento}"'
        obtenido = resultado
        if estado_esperado is not None:
            esperado += f"; {estado_esperado}"
            obtenido += f"; {estado_real}"
            ok = ok and estado_esperado == estado_real
        registrar(paso, accion, esperado, obtenido, ok)

    with tempfile.TemporaryDirectory() as carpeta:
        ruta = Path(carpeta) / "evidencia.db"
        gestor = GestorBaseDatos(ruta)
        gestor.conectar()
        s = ServicioBancario(gestor)

        n = s.abrir_cuenta("Ana Sofía Ramírez Cantú").numero
        registrar(1, "Abrir una cuenta", "Saldo inicial $0.00", f"Saldo inicial {s.consultar_saldo(n)}")
        s.depositar(n, "1000.00")
        registrar(2, "Depositar $1,000.00", "Saldo $1,000.00", f"Saldo {s.consultar_saldo(n)}")
        s.retirar(n, "350.00")
        registrar(3, "Retirar $350.00", "Saldo $650.00", f"Saldo {s.consultar_saldo(n)}")

        r4 = _intentar(lambda: s.retirar(n, "700.00"))
        estado = f"saldo {s.consultar_saldo(n)} y {len(s.historial(n))} movimientos"
        registrar_rechazo(4, "Intentar retirar $700.00", "insuficiente", r4, "saldo $650.00 y 2 movimientos", estado)

        r5 = _intentar(lambda: s.depositar(n, "abc"))
        estado = f"saldo {s.consultar_saldo(n)} y {len(s.historial(n))} movimientos"
        registrar_rechazo(5, 'Depositar un importe inválido ("abc")', "inválido", r5, "saldo $650.00 y 2 movimientos", estado)

        gestor.cerrar()
        leido = _leer_en_proceso_nuevo(ruta, n)
        registrar(6, "Reiniciar la aplicación (proceso nuevo) y consultar",
                  "Saldo $650.00 y 2 movimientos", f"Saldo {leido['saldo']} y {leido['movimientos']} movimientos")

        gestor = GestorBaseDatos(ruta)
        gestor.conectar()
        s = ServicioBancario(gestor)
        s.retirar(n, "650.00")
        registrar(7, "Retirar exactamente $650.00", "Saldo $0.00", f"Saldo {s.consultar_saldo(n)}")

        registrar_rechazo(8, "Depositar en una cuenta que no existe (0000000000)", "no existe",
                          _intentar(lambda: s.depositar("0000000000", "10")))
        registrar_rechazo(9, 'Abrir cuenta con nombre incompleto ("Ana")', "incompleto",
                          _intentar(lambda: s.abrir_cuenta("Ana")))
        registrar_rechazo(10, "Depositar $10.999 (tres decimales)", "decimales",
                          _intentar(lambda: s.depositar(n, "10.999")))
        gestor.cerrar()

    pruebas = subprocess.run([sys.executable, "-m", "unittest", "pruebasSB", "-v"],
                             cwd=CARPETA, capture_output=True, text=True)
    salida_pruebas = (pruebas.stderr or pruebas.stdout).strip()
    filas = "\n".join(f"| {p} | {a} | {e} | {o} | {'✅ Correcto' if ok else '❌ Falló'} |"
                      for p, a, e, o, ok in resultados)
    todos_ok = all(r[4] for r in resultados)
    documento = f"""# Evidencia de pruebas

Generado automáticamente el {datetime.now():%d/%m/%Y a las %H:%M} con `python pruebasSB.py --evidencia`
(Python {platform.python_version()} en {platform.system()}).

## 1. Pruebas mínimas del examen

Cada paso se ejecuta contra una base SQLite temporal. El paso 6 abre la base desde un
**proceso de Python nuevo**, igual que si la aplicación se cerrara y se volviera a abrir.

| Paso | Acción | Resultado esperado | Resultado obtenido | Estado |
|---|---|---|---|---|
{filas}

**Resumen:** {sum(r[4] for r in resultados)} de {len(resultados)} pasos correctos{' — todas las pruebas pasaron.' if todos_ok else ' — hay pasos con fallas, revisa la tabla.'}

## 2. Pruebas automáticas (unittest)

Comando: `python -m unittest pruebasSB -v`

```text
{salida_pruebas}
```

## 3. Capturas de la interfaz

Las pruebas anteriores validan las reglas bancarias y la base de datos. Para completar la evidencia
visual, ejecuta `python mainSB.py`, repite los pasos 1 a 7 desde la ventana y agrega las capturas
de pantalla aquí (cuenta nueva, depósito, retiro, saldo insuficiente, importe inválido, tras reiniciar
y saldo en cero).
"""
    destino = CARPETA / "Evidencia de Pruebas.md"
    destino.write_text(documento, encoding="utf-8")
    print(f"Evidencia escrita en {destino.name}")
    print("Todas las pruebas pasaron." if todos_ok else "ATENCIÓN: hay pasos que fallaron.")
    return 0 if todos_ok and pruebas.returncode == 0 else 1


if __name__ == "__main__":
    if "--evidencia" in sys.argv:
        sys.exit(generar_evidencia())
    unittest.main()
