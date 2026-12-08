# Documentación de los data marts: Internet Sales y Reseller Sales

**Fuente:** base operacional (OLTP) AdventureWorks, montada en SQL Server.
**Destino:** base `bodega_adventureworks`, con un modelo dimensional en **constelación**:
dos tablas de hechos que comparten dimensiones (dimensiones conformadas).

| Data mart | Tabla de hechos | De dónde salen las filas |
|---|---|---|
| Ventas por internet (Internet Sales) | `hecho_ventas_internet` | líneas de pedido (`Sales.SalesOrderDetail`) cuyo pedido tiene `OnlineOrderFlag = 1` |
| Ventas por revendedores (Reseller Sales) | `hecho_ventas_revendedor` | líneas de pedido cuyo pedido tiene `OnlineOrderFlag = 0` |

Además hay una tabla auxiliar, `trans_venta`, que junta todas las líneas de pedido de los dos
canales antes de convertirlas en hechos (equivale a `trans_servicio` de la guía del profesor).

---

## 1. ¿Cuáles son las dimensiones que participan?

| Dimensión | Una fila es… | Tablas origen (OLTP) | Internet | Revendedor |
|---|---|---|:-:|:-:|
| `dim_fecha` | un día del calendario | se genera con pandas (rango de las ventas) | ✔ (3 roles) | ✔ (3 roles) |
| `dim_producto` | un producto | `Production.Product` + `ProductSubcategory` + `ProductCategory` | ✔ | ✔ |
| `dim_promocion` | una oferta especial | `Sales.SpecialOffer` | ✔ | ✔ |
| `dim_territorio` | un territorio de ventas | `Sales.SalesTerritory` + `Person.CountryRegion` | ✔ | ✔ |
| `dim_moneda` | una moneda | `Sales.Currency` (la del pedido sale de `Sales.CurrencyRate`) | ✔ | ✔ |
| `dim_cliente` | un cliente persona | `Sales.Customer` (con `PersonID` y sin `StoreID`) + `Person.Person` + direcciones | ✔ | |
| `dim_revendedor` | una tienda revendedora | `Sales.Customer` (con `StoreID`) + `Sales.Store` + direcciones | | ✔ |
| `dim_empleado` | un vendedor | `Sales.SalesPerson` + `HumanResources.Employee` + `Person.Person` | | ✔ |

- **Dimensiones conformadas (compartidas):** fecha, producto, promoción, territorio y moneda.
  Gracias a ellas se pueden comparar los dos canales en un mismo reporte.
- **Dimensión de rol:** `dim_fecha` se usa tres veces en cada hecho: fecha de pedido,
  fecha de vencimiento y fecha de envío.
- **Dimensiones degeneradas:** `numero_orden` y `numero_linea` se guardan dentro del hecho
  (no tienen tabla propia) para poder rastrear cada fila hasta su pedido.
- **Producto aplanado (desnormalizado):** en el OLTP producto → subcategoría → categoría son
  3 tablas (copo de nieve); en la bodega quedan en una sola dimensión (estrella).

Atributos principales de cada dimensión:

| Dimensión | Llave subrogada | Llave natural | Atributos |
|---|---|---|---|
| dim_fecha | key_dim_fecha | fecha | anio, semestre, trimestre, mes, nombre_mes, anio_mes, dia, dia_semana, nombre_dia, es_fin_semana |
| dim_producto | key_dim_producto | id_producto | numero_producto, nombre, color, tamano, linea, clase, estilo, subcategoria, categoria, costo_estandar, precio_lista |
| dim_cliente | key_dim_cliente | id_cliente | nombre, apellido, nombre_completo, ciudad, estado_provincia, pais, codigo_postal |
| dim_revendedor | key_dim_revendedor | id_cliente | id_tienda, nombre_revendedor, ciudad, estado_provincia, pais |
| dim_empleado | key_dim_empleado | id_empleado | nombre_completo, cargo, territorio, cuota_ventas |
| dim_promocion | key_dim_promocion | id_promocion | descripcion, porcentaje_descuento, tipo, categoria, fecha_inicio, fecha_fin |
| dim_territorio | key_dim_territorio | id_territorio | region, pais, grupo |
| dim_moneda | key_dim_moneda | codigo_moneda | nombre |

Todas las tablas llevan al final la columna de control `fecha_carga`.

### Modelo (constelación)

```
                         dim_cliente                          dim_revendedor   dim_empleado
                              |                                      \            /
dim_fecha (x3) ---- hecho_ventas_internet          hecho_ventas_revendedor ---- dim_fecha (x3)
                     /    |      |     \             /     |      |      \
           dim_producto  dim_promocion  dim_territorio  dim_moneda   (compartidas por los dos hechos)
```

---

## 2. ¿Cuál es el nivel de granularidad de los datos?

**Grano transaccional: una fila del hecho = una línea de un pedido de venta**
(un producto dentro de una orden: `numero_orden` + `numero_linea`).

- `hecho_ventas_internet`: una fila por cada línea de un pedido hecho por internet.
- `hecho_ventas_revendedor`: una fila por cada línea de un pedido hecho por un revendedor.

Es el nivel más fino que existe en el OLTP (`Sales.SalesOrderDetail`), así que desde aquí se puede
resumir a cualquier nivel (pedido, día, mes, año, producto, categoría, país…).

**Regla de verificación:** como el grano es transaccional, el número de filas de entrada es igual al
de salida. El ETL lo comprueba al final:

- líneas de `SalesOrderDetail` = filas de `trans_venta`
- líneas de pedidos por internet = filas de `hecho_ventas_internet`
- líneas de pedidos de revendedores = filas de `hecho_ventas_revendedor`
- además compara el **dinero**: suma de `SubTotal` de los pedidos = suma de `monto_venta` del hecho.

(En la AdventureWorks original deberían salir del orden de 60.398 líneas de internet y
60.919 de revendedores, 121.317 en total; si tu versión de la base es otra, los números cambian.)

---

## 3. ¿Cuáles son los indicadores (medidas) de cada tabla de hechos?

Las dos tablas de hechos tienen **las mismas medidas** (así se pueden comparar los canales):

| Medida | Cómo se calcula | Tipo |
|---|---|---|
| `cantidad` | `OrderQty` de la línea | aditiva |
| `precio_unitario` | `UnitPrice` de la línea | no aditiva (se promedia) |
| `monto_extendido` | cantidad × precio_unitario | aditiva |
| `porcentaje_descuento` | `UnitPriceDiscount` de la línea | no aditiva (se promedia) |
| `monto_descuento` | monto_extendido × porcentaje_descuento | aditiva |
| `costo_estandar_producto` | `StandardCost` del producto | no aditiva |
| `costo_total_producto` | cantidad × costo_estandar_producto | aditiva |
| `monto_venta` | monto_extendido − monto_descuento | aditiva |
| `impuesto` | impuesto del pedido repartido según el peso de la línea en el subtotal | aditiva |
| `flete` | flete del pedido repartido de la misma forma | aditiva |

Indicadores derivados que se calculan en los reportes:

- **Utilidad bruta** = monto_venta − costo_total_producto
- **Número de pedidos** = COUNT(DISTINCT numero_orden)
- **Ticket promedio** = monto_venta / número de pedidos

Decisiones a explicar en la sustentación:

- El impuesto y el flete vienen por **pedido** en `SalesOrderHeader`, pero el grano es la **línea**.
  Por eso se reparten (prorratean) entre las líneas; la suma del hecho sigue dando el total del pedido.
- El costo estándar se toma del producto (`Production.Product.StandardCost`). Una versión más precisa
  usaría el costo vigente en la fecha del pedido (`Production.ProductCostHistory`).
- Las ventas por internet no tienen vendedor; por eso `dim_empleado` solo está en el hecho de revendedores.
