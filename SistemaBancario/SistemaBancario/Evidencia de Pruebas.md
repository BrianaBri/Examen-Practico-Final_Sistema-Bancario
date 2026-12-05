# Evidencia de pruebas

Generado automáticamente el 05/12/2026 a las 15:22 con `python pruebasSB.py --evidencia`
(Python 3.12.3 en Linux).

## 1. Pruebas mínimas del examen

Cada paso se ejecuta contra una base SQLite temporal. El paso 6 abre la base desde un
**proceso de Python nuevo**, igual que si la aplicación se cerrara y se volviera a abrir.

| Paso | Acción | Resultado esperado | Resultado obtenido | Estado |
|---|---|---|---|---|
| 1 | Abrir una cuenta | Saldo inicial $0.00 | Saldo inicial $0.00 | ✅ Correcto |
| 2 | Depositar $1,000.00 | Saldo $1,000.00 | Saldo $1,000.00 | ✅ Correcto |
| 3 | Retirar $350.00 | Saldo $650.00 | Saldo $650.00 | ✅ Correcto |
| 4 | Intentar retirar $700.00 | Rechazada con un mensaje que menciona "insuficiente"; saldo $650.00 y 2 movimientos | Rechazada: Saldo insuficiente: intentas retirar $700.00 y solo tienes $650.00 disponibles.; saldo $650.00 y 2 movimientos | ✅ Correcto |
| 5 | Depositar un importe inválido ("abc") | Rechazada con un mensaje que menciona "inválido"; saldo $650.00 y 2 movimientos | Rechazada: Importe inválido. Usa solo números, por ejemplo 1000 o 1,000.50.; saldo $650.00 y 2 movimientos | ✅ Correcto |
| 6 | Reiniciar la aplicación (proceso nuevo) y consultar | Saldo $650.00 y 2 movimientos | Saldo $650.00 y 2 movimientos | ✅ Correcto |
| 7 | Retirar exactamente $650.00 | Saldo $0.00 | Saldo $0.00 | ✅ Correcto |
| 8 | Depositar en una cuenta que no existe (0000000000) | Rechazada con un mensaje que menciona "no existe" | Rechazada: No existe una cuenta con el número 0000000000. | ✅ Correcto |
| 9 | Abrir cuenta con nombre incompleto ("Ana") | Rechazada con un mensaje que menciona "incompleto" | Rechazada: El nombre está incompleto: escribe al menos nombre y apellido. | ✅ Correcto |
| 10 | Depositar $10.999 (tres decimales) | Rechazada con un mensaje que menciona "decimales" | Rechazada: El importe admite como máximo dos decimales. | ✅ Correcto |

**Resumen:** 10 de 10 pasos correctos — todas las pruebas pasaron.

## 2. Pruebas automáticas (unittest)

Comando: `python -m unittest pruebasSB -v`

```text
test_buscar_por_numero (pruebasSB.PruebasApertura.test_buscar_por_numero) ... ok
test_consulta_parametrizada_resiste_inyeccion (pruebasSB.PruebasApertura.test_consulta_parametrizada_resiste_inyeccion) ... ok
test_cuenta_inicia_en_cero (pruebasSB.PruebasApertura.test_cuenta_inicia_en_cero) ... ok
test_numeros_unicos (pruebasSB.PruebasApertura.test_numeros_unicos) ... ok
test_si_el_numero_se_repite_se_genera_otro (pruebasSB.PruebasApertura.test_si_el_numero_se_repite_se_genera_otro) ... ok
test_titular_incompleto_no_crea_cuenta (pruebasSB.PruebasApertura.test_titular_incompleto_no_crea_cuenta) ... ok
test_cuentas_persisten_tras_reiniciar (pruebasSB.PruebasBaseDeDatos.test_cuentas_persisten_tras_reiniciar) ... ok
test_la_base_rechaza_saldos_negativos (pruebasSB.PruebasBaseDeDatos.test_la_base_rechaza_saldos_negativos) ... ok
test_las_claves_foraneas_estan_activas (pruebasSB.PruebasBaseDeDatos.test_las_claves_foraneas_estan_activas) ... ok
test_filtrar_por_nombre_y_por_numero (pruebasSB.PruebasBusqueda.test_filtrar_por_nombre_y_por_numero) ... ok
test_formato (pruebasSB.PruebasDinero.test_formato) ... ok
test_importes_invalidos (pruebasSB.PruebasDinero.test_importes_invalidos) ... ok
test_importes_validos (pruebasSB.PruebasDinero.test_importes_validos) ... ok
test_no_permite_dinero_negativo (pruebasSB.PruebasDinero.test_no_permite_dinero_negativo) ... ok
test_cada_cuenta_tiene_su_propio_historial (pruebasSB.PruebasOperaciones.test_cada_cuenta_tiene_su_propio_historial) ... ok
test_cuenta_inexistente (pruebasSB.PruebasOperaciones.test_cuenta_inexistente) ... ok
test_decimales_exactos (pruebasSB.PruebasOperaciones.test_decimales_exactos) ... ok
test_flujo_minimo_del_examen (pruebasSB.PruebasOperaciones.test_flujo_minimo_del_examen) ... ok
test_historial_guarda_tipo_importe_fecha_y_orden (pruebasSB.PruebasOperaciones.test_historial_guarda_tipo_importe_fecha_y_orden) ... ok
test_rechazos_dejan_saldo_e_historial_intactos (pruebasSB.PruebasOperaciones.test_rechazos_dejan_saldo_e_historial_intactos) ... ok
test_retiro_por_todo_el_saldo_deja_cero (pruebasSB.PruebasOperaciones.test_retiro_por_todo_el_saldo_deja_cero) ... ok
test_saldo_y_movimiento_van_en_la_misma_transaccion (pruebasSB.PruebasOperaciones.test_saldo_y_movimiento_van_en_la_misma_transaccion)
Si falla el registro del movimiento, el saldo también se revierte. ... ok
test_nombres_invalidos (pruebasSB.PruebasTitular.test_nombres_invalidos) ... ok
test_nombres_validos (pruebasSB.PruebasTitular.test_nombres_validos) ... ok

----------------------------------------------------------------------
Ran 24 tests in 0.292s

OK
```

## 3. Capturas de la interfaz

Las pruebas anteriores validan las reglas bancarias y la base de datos. Para completar la evidencia
visual, ejecuta `python mainSB.py`, repite los pasos 1 a 7 desde la ventana y agrega las capturas
de pantalla aquí (cuenta nueva, depósito, retiro, saldo insuficiente, importe inválido, tras reiniciar
y saldo en cero).
