# ETL AdventureWorks (SQL Server): data marts Internet Sales y Reseller Sales

Proyecto basado en la guía "Cómo hacer un ETL" del curso. Usa la misma estructura de carpetas y
las mismas reglas: no perder datos, no duplicar, cargar primero las dimensiones y después los hechos,
y agregar la columna `fecha_carga`.

La explicación del modelo (dimensiones, grano y medidas) está en **DOCUMENTACION.md**.

## Estructura

```
etl_adventureworks/
├── configuracion.yml   ← servidor, nombre de las bases y forma de entrar
├── requisitos.txt      ← librerías
├── crear_tablas.sql    ← tablas de la bodega (T-SQL; el ETL lo ejecuta solo)
├── principal.py        ← corre el ETL completo
├── reportes.py         ← módulo de visualización (gráficas + Excel)
└── etl/
    ├── conexion.py     ← lee la configuración y conecta a SQL Server
    ├── extraer.py      ← E: lee las tablas del OLTP (columnas exactas de cada tabla)
    ├── transformar.py  ← T: dimensiones, trans_venta y los dos hechos
    ├── cargar.py       ← L: crea, vacía y llena la bodega
    └── utilidades.py   ← verificaciones (conteo y dinero) y datos nuevos
```

## Pasos

1. **Crea la bodega vacía.** En SQL Server Management Studio (SSMS), haz clic en *New Query* y ejecuta:
   ```sql
   CREATE DATABASE bodega_adventureworks;
   ```
   No le crees tablas: el ETL las crea solo.
2. **Llena `configuracion.yml`:**
   - `servidor`: el *Server name* que pones al conectarte en SSMS (por ejemplo `localhost\SQLEXPRESS`).
   - `base_datos` (origen): el nombre de tu AdventureWorks tal como aparece en SSMS
     (`AdventureWorks2022`, `AdventureWorks2019`, ...).
   - `autenticacion_windows`: `true` si en SSMS entras con *Windows Authentication*. Si entras con
     usuario y contraseña (*SQL Server Authentication*), pon `false` y llena `usuario` y `contrasena`.
   - `driver`: el driver ODBC que tengas instalado. Para verlo, busca en Windows
     "Orígenes de datos ODBC (64 bits)" → pestaña *Controladores*. Si no tienes
     "ODBC Driver 17/18 for SQL Server", descárgalo de Microsoft.
3. **Crea el entorno e instala las librerías** (Python 3.12):
   ```
   py -3.12 -m venv venv
   .\venv\Scripts\Activate.ps1
   pip install -r requisitos.txt
   ```
4. **Ejecuta el ETL:**
   ```
   python principal.py
   ```
   Al final todas las verificaciones deben mostrar `OK`.
5. **Saca los reportes:**
   ```
   python reportes.py                    (menú)
   python reportes.py --todos            (todos los reportes)
   python reportes.py --todos --anio 2013
   ```
   Las gráficas (.png) y el Excel quedan en la carpeta `reportes/`.

## Errores comunes

| Mensaje | Qué hacer |
|---|---|
| `Data source name not found and no default driver specified` | El `driver` de `configuracion.yml` no es el que tienes instalado (revisa el paso 2) |
| `Login failed for user` | Revisa `autenticacion_windows`, `usuario` y `contrasena` |
| `Cannot open database "..."` | El nombre en `base_datos` no coincide con el de SSMS |
| `Named Pipes Provider ... server was not found` | El `servidor` está mal escrito o el servicio de SQL Server está apagado |
| `Invalid object name 'Sales.SalesOrderHeader'` | Estás apuntando a una base que no es AdventureWorks OLTP (por ejemplo AdventureWorksDW) |

Con `forzar_carga: true` el ETL recarga todo en cada ejecución (útil mientras pruebas).
Con `false` solo recarga si hay pedidos más nuevos que los de la bodega.
