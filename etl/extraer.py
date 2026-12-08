# extraer.py : la "E" del ETL. Solo LEE datos, no los cambia.
# AdventureWorks guarda sus tablas en esquemas: Sales, Production, Person,
# HumanResources. Por eso cada tabla se escribe como Esquema.Tabla
from etl import conexion as cx

# Columnas que leemos de cada tabla del origen.
# No usamos SELECT * porque algunas tablas de AdventureWorks tienen columnas
# geography, hierarchyid o xml que pyodbc no sabe leer (y además no las necesitamos).
COLUMNAS = {
    "Production.Product": "ProductID, Name, ProductNumber, Color, Size, ProductLine, "
                          "Class, Style, StandardCost, ListPrice, ProductSubcategoryID",
    "Production.ProductSubcategory": "ProductSubcategoryID, ProductCategoryID, Name",
    "Production.ProductCategory": "ProductCategoryID, Name",
    "Sales.Customer": "CustomerID, PersonID, StoreID, TerritoryID",
    "Person.Person": "BusinessEntityID, FirstName, MiddleName, LastName",
    "Person.BusinessEntityAddress": "BusinessEntityID, AddressID, AddressTypeID",
    "Person.Address": "AddressID, City, StateProvinceID, PostalCode",
    "Person.StateProvince": "StateProvinceID, Name, CountryRegionCode",
    "Person.CountryRegion": "CountryRegionCode, Name",
    "Sales.Store": "BusinessEntityID, Name",
    "Sales.SalesPerson": "BusinessEntityID, TerritoryID, SalesQuota",
    "HumanResources.Employee": "BusinessEntityID, JobTitle",
    "Sales.SalesTerritory": "TerritoryID, Name, CountryRegionCode, [Group]",  # Group es palabra reservada
    "Sales.SpecialOffer": "SpecialOfferID, Description, DiscountPct, Type, Category, StartDate, EndDate",
    "Sales.Currency": "CurrencyCode, Name",
    "Sales.CurrencyRate": "CurrencyRateID, ToCurrencyCode",
    "Sales.SalesOrderHeader": "SalesOrderID, OrderDate, DueDate, ShipDate, OnlineOrderFlag, "
                              "CustomerID, SalesPersonID, TerritoryID, CurrencyRateID, "
                              "SubTotal, TaxAmt, Freight",
    "Sales.SalesOrderDetail": "SalesOrderID, SalesOrderDetailID, OrderQty, ProductID, "
                              "SpecialOfferID, UnitPrice, UnitPriceDiscount",
}


# Lee UNA tabla (Esquema.Tabla) y muestra cuántas filas trajo
def extraer_tabla(nombre_completo, conexion):
    # Si la tabla está en el diccionario, pedimos solo esas columnas; si no, todas
    columnas = COLUMNAS.get(nombre_completo, "*")
    tabla = cx.consultar(conexion, f"SELECT {columnas} FROM {nombre_completo}")
    # Pasamos los nombres de columnas a minúscula (OrderDate -> orderdate)
    tabla.columns = [c.lower() for c in tabla.columns]
    print(f"  Extraída {nombre_completo}: {len(tabla)} filas")
    return tabla


# Lee VARIAS tablas y las guarda en un diccionario {nombre_corto: DataFrame}
def extraer_tablas(lista_tablas, conexion):
    tablas = {}
    for nombre_completo in lista_tablas:
        # La llave del diccionario es solo el nombre en minúscula, sin el esquema
        nombre_corto = nombre_completo.split(".")[-1].lower()
        tablas[nombre_corto] = extraer_tabla(nombre_completo, conexion)
    return tablas


# Tablas que necesita la dimensión producto
def extraer_productos(origen):
    return extraer_tablas(["Production.Product",
                           "Production.ProductSubcategory",
                           "Production.ProductCategory"], origen)


# Tablas de direcciones (las usan cliente y revendedor para ciudad / país)
TABLAS_DIRECCION = ["Person.BusinessEntityAddress", "Person.Address",
                    "Person.StateProvince", "Person.CountryRegion"]


# Tablas que necesita la dimensión cliente (compradores por internet)
def extraer_clientes(origen):
    return extraer_tablas(["Sales.Customer", "Person.Person"] + TABLAS_DIRECCION, origen)


# Tablas que necesita la dimensión revendedor (tiendas)
def extraer_revendedores(origen):
    return extraer_tablas(["Sales.Customer", "Sales.Store"] + TABLAS_DIRECCION, origen)


# Tablas que necesita la dimensión empleado (vendedores)
def extraer_empleados(origen):
    return extraer_tablas(["Sales.SalesPerson", "HumanResources.Employee",
                           "Person.Person", "Sales.SalesTerritory"], origen)


# Tablas de las dimensiones pequeñas
def extraer_promociones(origen):
    return extraer_tabla("Sales.SpecialOffer", origen)


def extraer_territorios(origen):
    return extraer_tablas(["Sales.SalesTerritory", "Person.CountryRegion"], origen)


def extraer_monedas(origen):
    return extraer_tabla("Sales.Currency", origen)


# Tablas de las ventas: encabezado del pedido, detalle (líneas) y tasa de cambio
def extraer_ventas(origen):
    return extraer_tablas(["Sales.SalesOrderHeader", "Sales.SalesOrderDetail",
                           "Sales.CurrencyRate"], origen)


# Lee DE LA BODEGA lo que necesitan los hechos (ya con llaves subrogadas)
def extraer_para_hechos(bodega):
    return extraer_tablas(["trans_venta", "dim_fecha", "dim_producto", "dim_cliente",
                           "dim_revendedor", "dim_empleado", "dim_promocion",
                           "dim_territorio", "dim_moneda"], bodega)
