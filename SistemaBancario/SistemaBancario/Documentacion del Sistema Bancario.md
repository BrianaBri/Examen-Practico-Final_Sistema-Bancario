# Documentación del Sistema Bancario · Banco Olivo

Contenido: [1. Manual de usuario](#1-manual-de-usuario) · [2. Instalación y ejecución](#2-instalación-y-ejecución-desde-cero) · [3. Diseño del sistema](#3-diseño-del-sistema)

---

## 1. Manual de usuario

Banco Olivo maneja cuentas de ejemplo: se abre una cuenta, se deposita, se retira y se revisa el historial.

### La ventana

- **Izquierda:** la lista de **Cuentas**, el buscador y el botón **+ Nueva**.
- **Derecha, arriba:** la tarjeta con el **saldo disponible** de la cuenta elegida y los botones **Depositar** y **Retirar**.
- **Derecha, abajo:** el historial de **Movimientos**.

El formulario de nueva cuenta y el panel de depósito o retiro **solo aparecen cuando se necesitan**. Con la tecla **Esc** se cierran.

### Abrir una cuenta

1. Pulsa **+ Nueva**.
2. Escribe el **nombre completo** del titular (al menos nombre y apellido), por ejemplo `Ana López Ruiz`.
3. Pulsa **Crear cuenta** (o Enter).

La aplicación genera un número de cuenta de 10 dígitos, la deja con saldo **$0.00** y la selecciona sola. Si el nombre está vacío, incompleto o lleva números o símbolos, aparece un aviso y la cuenta no se crea.

### Elegir o buscar una cuenta

- **Elegir:** haz clic en una fila de la lista.
- **Buscar:** escribe en el buscador parte del número o del nombre y la lista se filtra al instante. Si escribes un número de cuenta completo y pulsas Enter, esa cuenta se abre; si no existe, aparece el aviso *No existe una cuenta con el número…*.

### Depositar y retirar

1. Selecciona una cuenta (mientras no haya una, los botones están desactivados).
2. Pulsa **Depositar** o **Retirar**: aparece el panel del importe.
3. Escribe el importe, por ejemplo `1000`, `1,000.50` o `$650`, y pulsa **Confirmar** (o Enter).

El saldo cambia con una pequeña animación, el historial agrega una fila y una franja verde confirma la operación con el nuevo saldo. Retirar exactamente todo el saldo lo deja en $0.00.

### Qué rechaza la aplicación

Cuando algo se rechaza aparece un aviso con la explicación y **no cambia nada**: ni el saldo ni el historial. El importe queda escrito para que lo corrijas.

| Situación | Ejemplo |
|---|---|
| Importe vacío o con letras | `abc` |
| Importe cero o negativo | `0`, `-50` |
| Más de dos decimales | `10.999` |
| Retiro mayor al saldo | Retirar $700 con $650 |
| Cuenta que no existe | Buscar `0000000000` |
| Nombre incompleto | `Ana` |

### Historial

Muestra los movimientos de la cuenta elegida, del más reciente al más antiguo: fecha y hora, operación, importe y el saldo que quedó después. Los depósitos llevan **+** en verde olivo y los retiros **−** en terracota. Si la cuenta no tiene movimientos, la tabla muestra un mensaje en lugar de quedar vacía.

### Cerrar y volver a abrir

Las cuentas, saldos y movimientos se guardan en `banco.db`, así que al abrir de nuevo el programa todo sigue como lo dejaste.

---

## 2. Instalación y ejecución desde cero

### Instalar Python (3.9 o superior)

- **Windows:** descarga el instalador de <https://www.python.org/downloads/> y marca **Add python.exe to PATH**. Ya incluye Tkinter.
- **macOS:** instalador oficial de python.org (incluye Tkinter).
- **Linux (Ubuntu/Debian):** `sudo apt update && sudo apt install python3 python3-tk`

Comprueba que funciona:
```bash
python --version
python -m tkinter
```
La segunda línea abre una ventanita de prueba. En macOS y Linux puede que el comando sea `python3`.

### Descargar el proyecto

```bash
git clone <URL-DEL-REPOSITORIO>
cd SistemaBancario
```
O descarga el ZIP del repositorio y descomprímelo.

### Ejecutar

```bash
python mainSB.py
```
La base de datos `banco.db` se crea sola la primera vez (el esquema está en `databaseSB.py`, en `ESQUEMA_SQL`).

### Ejecutar las pruebas

```bash
python pruebasSB.py               # pruebas automáticas
python pruebasSB.py --evidencia   # actualiza "Evidencia de Pruebas.md"
```

### Empezar de cero

Cierra la aplicación y borra el archivo `banco.db`; se vuelve a crear vacío al abrirla.

### Problemas frecuentes

| Síntoma | Qué hacer |
|---|---|
| `No se encontró Tkinter` | En Linux: `sudo apt install python3-tk`. En Windows o macOS reinstala Python con el instalador oficial. |
| `python` no se reconoce | En Windows reinstala marcando *Add python.exe to PATH*. En macOS/Linux usa `python3`. |
| La ventana muestra un error inesperado | Revisa `banco.log`, ahí queda el detalle. |

---

## 3. Diseño del sistema

El código se divide en capas; cada una solo conoce a la de abajo.

```
interfazSB.py (BancoApp)  →  serviciosSB.py (ServicioBancario)  →  modelosSB.py (Cuenta, Dinero, Movimiento)
                                                              →  databaseSB.py (repositorios + SQLite)
```

| Clase | Archivo | Responsabilidad |
|---|---|---|
| `Dinero` | `modelosSB.py` | Importe en centavos enteros; lo interpreta desde texto y lo muestra como `$1,000.00` |
| `Cuenta` | `modelosSB.py` | Guarda titular y saldo; es la única que lo cambia con `depositar()` y `retirar()` |
| `Movimiento` | `modelosSB.py` | Registro de una operación: tipo, importe, saldo resultante y fecha |
| `ServicioBancario` | `serviciosSB.py` | Coordina abrir cuenta, depositar, retirar, consultar y buscar; abre la transacción |
| `CuentaRepositorio`, `MovimientoRepositorio` | `databaseSB.py` | Único lugar con SQL, siempre con consultas parametrizadas |
| `GestorBaseDatos` | `databaseSB.py` | Abre SQLite, crea las tablas y ofrece `transaccion()` |
| `BancoApp` | `interfazSB.py` | Dibuja la ventana, llama al servicio y muestra resultados o avisos |

### Cómo colaboran: el caso de un retiro

1. En la ventana se pulsa **Retirar** y se confirma el importe: `BancoApp` llama a `servicio.retirar(numero, "350")`.
2. `ServicioBancario` convierte el texto con `Dinero.desde_texto`. Si no es válido, termina y no toca la base.
3. Abre `gestor.transaccion()` y pide la cuenta al repositorio.
4. `Cuenta.retirar()` comprueba el saldo; si no alcanza, lanza `SaldoInsuficienteError`.
5. Los repositorios actualizan el saldo e insertan el movimiento **en la misma transacción**.
6. Se confirma (`COMMIT`). Si algo falló, se revierte (`ROLLBACK`) y nada cambia.
7. La ventana actualiza saldo, historial y mensaje.

### Base de datos

```
cuentas                                   movimientos
-------------------------                 ------------------------------------
id               PK                       id                        PK
numero_cuenta    UNIQUE         1 ── N    cuenta_id                 FK → cuentas.id
titular                                   tipo                      DEPOSITO | RETIRO
saldo_centavos   >= 0                     importe_centavos          > 0
fecha_apertura                            saldo_resultante_centavos >= 0
                                          fecha
```

### Decisiones de diseño

- **Dinero en centavos enteros:** con `float`, diez depósitos de $0.10 no suman exactamente $1.00.
- **Atomicidad:** saldo y movimiento se guardan juntos; una prueba simula un fallo al registrar el movimiento y comprueba que el saldo se revierte.
- **Doble protección:** las reglas viven en el modelo, y la base además tiene restricciones (`CHECK`, `UNIQUE`, llaves foráneas).
- **Tamaño de ventana:** se limita al de la pantalla y el historial siempre conserva su espacio, para que nunca quede fuera de vista.
