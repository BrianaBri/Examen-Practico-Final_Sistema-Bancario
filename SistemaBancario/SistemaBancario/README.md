# Banco Olivo · Sistema bancario con Tkinter y SQLite

Aplicación de escritorio para el examen práctico final de Programación Orientada a Objetos. Permite abrir cuentas, depositar, retirar y consultar el saldo y el historial de movimientos. Todo se guarda en SQLite, así que la información sigue ahí al cerrar y volver a abrir el programa. Los datos son ficticios.

## Ejecutar

```bash
python mainSB.py
```

No hay que instalar paquetes: solo se necesita Python 3.9 o superior (con Tkinter). Los pasos completos están en la [documentación](Documentacion%20del%20Sistema%20Bancario.md).

## Archivos

| Archivo | Qué contiene |
|---|---|
| `mainSB.py` | Arranca la aplicación |
| `interfazSB.py` | La ventana (clase `BancoApp`), sin reglas bancarias ni SQL |
| `serviciosSB.py` | `ServicioBancario`: coordina cada operación |
| `modelosSB.py` | `Dinero`, `Cuenta`, `Movimiento`, validaciones y errores |
| `databaseSB.py` | Esquema de la base de datos, transacciones y todo el SQL |
| `pruebasSB.py` | Pruebas automáticas y generador de la evidencia |
| `Documentacion del Sistema Bancario.md` | Manual de usuario, guía de instalación y diseño |
| `Evidencia de Pruebas.md` | Resultados esperados y obtenidos |

## Pruebas

```bash
python pruebasSB.py               # pruebas automáticas
python pruebasSB.py --evidencia   # pruebas mínimas del examen → Evidencia de Pruebas.md
```
