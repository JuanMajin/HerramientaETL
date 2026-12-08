# transformar.py : la "T" del ETL. Limpia, une y calcula los datos.
import pandas as pd
from datetime import date


# ------------------------------------------------------------------
# Funciones de ayuda
# ------------------------------------------------------------------

# Quita espacios sobrantes y cambia los textos vacíos o nulos por un texto fijo
def limpiar_textos(tabla, texto_vacio="Sin dato"):
    tabla = tabla.copy()
    for columna in tabla.columns:
        # Solo tocamos las columnas de texto
        if pd.api.types.is_object_dtype(tabla[columna]) or pd.api.types.is_string_dtype(tabla[columna]):
            # Quitamos espacios ("R " se vuelve "R"); lo que no es texto se deja igual
            tabla[columna] = tabla[columna].map(lambda v: v.strip() if isinstance(v, str) else v)
            tabla[columna] = tabla[columna].replace("", texto_vacio).fillna(texto_vacio)
    return tabla


# Agrega la columna de control con la fecha de hoy
def agregar_fecha_carga(tabla):
    tabla["fecha_carga"] = date.today()
    return tabla


# Convierte una columna de códigos a número entero que acepta vacíos (Int64)
def a_entero(columna):
    return pd.to_numeric(columna, errors="coerce").astype("Int64")


# Une nombre, segundo nombre y apellido en un solo texto
def armar_nombre(personas):
    partes = personas[["firstname", "middlename", "lastname"]].fillna("")
    nombre = partes["firstname"] + " " + partes["middlename"] + " " + partes["lastname"]
    # Quitamos los dobles espacios que quedan cuando no hay segundo nombre
    return nombre.str.split().str.join(" ")


# Devuelve una fila por entidad (persona o tienda) con su ciudad, estado y país
def direcciones_por_entidad(tablas):
    dir_entidad = tablas["businessentityaddress"].copy()
    # Si una entidad tiene varias direcciones, nos quedamos con una sola (la de menor tipo)
    dir_entidad = dir_entidad.sort_values(["businessentityid", "addresstypeid"])
    dir_entidad = dir_entidad.drop_duplicates(subset="businessentityid")

    direcciones = tablas["address"][["addressid", "city", "stateprovinceid", "postalcode"]]
    estados = tablas["stateprovince"][["stateprovinceid", "name", "countryregioncode"]]
    estados = estados.rename(columns={"name": "estado_provincia"})
    paises = tablas["countryregion"][["countryregioncode", "name"]].rename(columns={"name": "pais"})

    resultado = (dir_entidad[["businessentityid", "addressid"]]
                 .merge(direcciones, on="addressid", how="left")
                 .merge(estados, on="stateprovinceid", how="left")
                 .merge(paises, on="countryregioncode", how="left"))
    resultado = resultado.rename(columns={"city": "ciudad", "postalcode": "codigo_postal"})
    return resultado[["businessentityid", "ciudad", "estado_provincia", "pais", "codigo_postal"]]


# ------------------------------------------------------------------
# Dimensiones
# ------------------------------------------------------------------

# dim_producto: producto + subcategoría + categoría en una sola tabla (se "aplana")
def transformar_productos(tablas):
    productos = tablas["product"]
    subcategorias = tablas["productsubcategory"][["productsubcategoryid", "productcategoryid", "name"]]
    subcategorias = subcategorias.rename(columns={"name": "subcategoria"})
    categorias = tablas["productcategory"][["productcategoryid", "name"]]
    categorias = categorias.rename(columns={"name": "categoria"})

    dim = (productos.merge(subcategorias, on="productsubcategoryid", how="left")
                    .merge(categorias, on="productcategoryid", how="left"))
    dim = dim.rename(columns={
        "productid": "id_producto", "productnumber": "numero_producto", "name": "nombre",
        "color": "color", "size": "tamano", "productline": "linea", "class": "clase",
        "style": "estilo", "standardcost": "costo_estandar", "listprice": "precio_lista",
    })
    columnas = ["id_producto", "numero_producto", "nombre", "color", "tamano", "linea",
                "clase", "estilo", "subcategoria", "categoria", "costo_estandar", "precio_lista"]
    dim = dim[columnas].drop_duplicates(subset="id_producto")
    # Los productos sin categoría (piezas internas) quedan como "Sin dato"
    dim = limpiar_textos(dim, "Sin dato")
    return agregar_fecha_carga(dim)


# dim_cliente: clientes que son PERSONAS (compran por internet)
def transformar_clientes(tablas):
    clientes = tablas["customer"]
    # Cliente persona = tiene personid y NO tiene tienda
    clientes = clientes[clientes["personid"].notna() & clientes["storeid"].isna()].copy()
    clientes["personid"] = a_entero(clientes["personid"])

    personas = tablas["person"].copy()
    personas["nombre_completo"] = armar_nombre(personas)
    personas = personas[["businessentityid", "firstname", "lastname", "nombre_completo"]]

    dim = clientes.merge(personas, left_on="personid", right_on="businessentityid", how="left")
    dim = dim.drop(columns=["businessentityid"])
    dim = dim.merge(direcciones_por_entidad(tablas), left_on="personid",
                    right_on="businessentityid", how="left")
    dim = dim.rename(columns={"customerid": "id_cliente", "firstname": "nombre",
                              "lastname": "apellido"})
    columnas = ["id_cliente", "nombre", "apellido", "nombre_completo", "ciudad",
                "estado_provincia", "pais", "codigo_postal"]
    dim = dim[columnas].drop_duplicates(subset="id_cliente")
    dim = limpiar_textos(dim, "Sin dato")
    return agregar_fecha_carga(dim)


# dim_revendedor: clientes que son TIENDAS (compran como revendedores)
def transformar_revendedores(tablas):
    clientes = tablas["customer"]
    clientes = clientes[clientes["storeid"].notna()].copy()
    clientes["storeid"] = a_entero(clientes["storeid"])

    tiendas = tablas["store"][["businessentityid", "name"]]
    dim = clientes.merge(tiendas, left_on="storeid", right_on="businessentityid", how="left")
    dim = dim.drop(columns=["businessentityid"])
    dim = dim.merge(direcciones_por_entidad(tablas), left_on="storeid",
                    right_on="businessentityid", how="left")
    dim = dim.rename(columns={"customerid": "id_cliente", "storeid": "id_tienda",
                              "name": "nombre_revendedor"})
    columnas = ["id_cliente", "id_tienda", "nombre_revendedor", "ciudad",
                "estado_provincia", "pais"]
    dim = dim[columnas].drop_duplicates(subset="id_cliente")
    dim = limpiar_textos(dim, "Sin dato")
    return agregar_fecha_carga(dim)


# dim_empleado: los vendedores (salesperson) con su nombre, cargo y territorio
def transformar_empleados(tablas):
    vendedores = tablas["salesperson"][["businessentityid", "territoryid", "salesquota"]]
    empleados = tablas["employee"][["businessentityid", "jobtitle"]]
    personas = tablas["person"].copy()
    personas["nombre_completo"] = armar_nombre(personas)
    personas = personas[["businessentityid", "nombre_completo"]]
    territorios = tablas["salesterritory"][["territoryid", "name"]].rename(columns={"name": "territorio"})

    dim = (vendedores.merge(empleados, on="businessentityid", how="left")
                     .merge(personas, on="businessentityid", how="left")
                     .merge(territorios, on="territoryid", how="left"))
    dim = dim.rename(columns={"businessentityid": "id_empleado", "jobtitle": "cargo",
                              "salesquota": "cuota_ventas"})
    columnas = ["id_empleado", "nombre_completo", "cargo", "territorio", "cuota_ventas"]
    dim = dim[columnas].drop_duplicates(subset="id_empleado")
    # Los vendedores sin territorio quedan como "No aplica"
    dim = limpiar_textos(dim, "No aplica")
    return agregar_fecha_carga(dim)


# dim_promocion: ofertas especiales
def transformar_promociones(ofertas):
    dim = ofertas.rename(columns={
        "specialofferid": "id_promocion", "description": "descripcion",
        "discountpct": "porcentaje_descuento", "type": "tipo", "category": "categoria",
        "startdate": "fecha_inicio", "enddate": "fecha_fin",
    })
    columnas = ["id_promocion", "descripcion", "porcentaje_descuento", "tipo",
                "categoria", "fecha_inicio", "fecha_fin"]
    dim = dim[columnas].copy()
    dim["fecha_inicio"] = pd.to_datetime(dim["fecha_inicio"]).dt.date
    dim["fecha_fin"] = pd.to_datetime(dim["fecha_fin"]).dt.date
    dim = limpiar_textos(dim, "Sin dato")
    return agregar_fecha_carga(dim)


# dim_territorio: territorios de venta con el nombre del país
def transformar_territorios(tablas):
    territorios = tablas["salesterritory"]
    paises = tablas["countryregion"][["countryregioncode", "name"]].rename(columns={"name": "pais"})
    dim = territorios.merge(paises, on="countryregioncode", how="left")
    dim = dim.rename(columns={"territoryid": "id_territorio", "name": "region", "group": "grupo"})
    dim = dim[["id_territorio", "region", "pais", "grupo"]]
    dim = limpiar_textos(dim, "Sin dato")
    return agregar_fecha_carga(dim)


# dim_moneda: código y nombre de cada moneda
def transformar_monedas(monedas):
    dim = monedas.rename(columns={"currencycode": "codigo_moneda", "name": "nombre"})
    dim = limpiar_textos(dim[["codigo_moneda", "nombre"]], "Sin dato")
    return agregar_fecha_carga(dim)


# dim_fecha: un registro por cada día entre dos fechas (no se lee de la base)
def crear_dim_fecha(fecha_inicio, fecha_fin):
    dias = pd.date_range(start=fecha_inicio, end=fecha_fin, freq="D")
    dim = pd.DataFrame({"fecha": dias})
    dim["anio"] = dim["fecha"].dt.year
    dim["mes"] = dim["fecha"].dt.month
    dim["semestre"] = (dim["mes"] - 1) // 6 + 1
    dim["trimestre"] = dim["fecha"].dt.quarter
    dim["dia"] = dim["fecha"].dt.day
    dim["dia_semana"] = dim["fecha"].dt.weekday
    meses = {1: "Enero", 2: "Febrero", 3: "Marzo", 4: "Abril", 5: "Mayo", 6: "Junio",
             7: "Julio", 8: "Agosto", 9: "Septiembre", 10: "Octubre", 11: "Noviembre",
             12: "Diciembre"}
    dias_semana = {0: "Lunes", 1: "Martes", 2: "Miércoles", 3: "Jueves", 4: "Viernes",
                   5: "Sábado", 6: "Domingo"}
    dim["nombre_mes"] = dim["mes"].map(meses)
    dim["nombre_dia"] = dim["dia_semana"].map(dias_semana)
    dim["anio_mes"] = dim["fecha"].dt.strftime("%Y-%m")
    dim["es_fin_semana"] = dim["dia_semana"] >= 5
    dim["fecha"] = dim["fecha"].dt.date
    columnas = ["fecha", "anio", "semestre", "trimestre", "mes", "nombre_mes", "anio_mes",
                "dia", "dia_semana", "nombre_dia", "es_fin_semana"]
    return agregar_fecha_carga(dim[columnas])


# ------------------------------------------------------------------
# Tabla auxiliar trans_venta: todas las líneas de pedido en una sola tabla
# ------------------------------------------------------------------
def transformar_trans_venta(tablas):
    encabezados = tablas["salesorderheader"].copy()
    detalles = tablas["salesorderdetail"].copy()
    tasas = tablas["currencyrate"][["currencyrateid", "tocurrencycode"]]

    # El canal sale de onlineorderflag: verdadero = internet, falso = revendedor
    encabezados["canal"] = encabezados["onlineorderflag"].astype(bool).map(
        {True: "internet", False: "revendedor"})
    # La moneda sale de la tasa de cambio del pedido; si no tiene, el pedido es en dólares
    encabezados = encabezados.merge(tasas, on="currencyrateid", how="left")
    encabezados["codigo_moneda"] = encabezados["tocurrencycode"].fillna("USD").str.strip()

    columnas_encabezado = ["salesorderid", "canal", "orderdate", "duedate", "shipdate",
                           "customerid", "salespersonid", "territoryid", "codigo_moneda",
                           "subtotal", "taxamt", "freight"]
    # Unimos cada línea (detalle) con su pedido (encabezado). left = no perder líneas
    trans = detalles.merge(encabezados[columnas_encabezado], on="salesorderid",
                           how="left", validate="many_to_one")

    # Número de orden "SO43659" y número de línea 1, 2, 3... dentro de cada pedido
    trans = trans.sort_values(["salesorderid", "salesorderdetailid"])
    trans["numero_orden"] = "SO" + trans["salesorderid"].astype(str)
    trans["numero_linea"] = trans.groupby("salesorderid").cumcount() + 1

    trans = trans.rename(columns={
        "orderdate": "fecha_pedido", "duedate": "fecha_vencimiento", "shipdate": "fecha_envio",
        "customerid": "id_cliente", "salespersonid": "id_empleado", "productid": "id_producto",
        "specialofferid": "id_promocion", "territoryid": "id_territorio",
        "orderqty": "cantidad", "unitprice": "precio_unitario",
        "unitpricediscount": "descuento_unitario", "subtotal": "subtotal_orden",
        "taxamt": "impuesto_orden", "freight": "flete_orden",
    })
    # Dejamos solo el día (sin hora) en las tres fechas
    for columna in ["fecha_pedido", "fecha_vencimiento", "fecha_envio"]:
        trans[columna] = pd.to_datetime(trans[columna]).dt.date
    for columna in ["id_cliente", "id_empleado", "id_producto", "id_promocion", "id_territorio"]:
        trans[columna] = a_entero(trans[columna])

    columnas = ["numero_orden", "numero_linea", "canal", "fecha_pedido", "fecha_vencimiento",
                "fecha_envio", "id_cliente", "id_empleado", "id_producto", "id_promocion",
                "id_territorio", "codigo_moneda", "cantidad", "precio_unitario",
                "descuento_unitario", "subtotal_orden", "impuesto_orden", "flete_orden"]
    trans = trans[columnas].reset_index(drop=True)
    return agregar_fecha_carga(trans)


# Rango de días que debe cubrir dim_fecha según las ventas
def rango_de_fechas(trans_venta):
    fechas = pd.concat([pd.to_datetime(trans_venta[c]) for c in
                        ["fecha_pedido", "fecha_vencimiento", "fecha_envio"]])
    return fechas.min().date(), fechas.max().date()


# ------------------------------------------------------------------
# Tablas de hechos
# ------------------------------------------------------------------

# Hace un merge "left" para traer la llave subrogada de una dimensión
def traer_llave(hecho, dimension, columna_hecho, columna_dim, llave, nuevo_nombre=None):
    parte = dimension[[llave, columna_dim]].copy()
    if nuevo_nombre:
        parte = parte.rename(columns={llave: nuevo_nombre})
    # validate="many_to_one": si la dimensión tuviera repetidos, sale error (no duplica ventas)
    hecho = hecho.merge(parte, left_on=columna_hecho, right_on=columna_dim,
                        how="left", validate="many_to_one", suffixes=("", "_dim"))
    # Borramos la columna de la dimensión que solo sirvió para unir
    if columna_dim != columna_hecho:
        hecho = hecho.drop(columns=[columna_dim])
    return hecho


# Construye hecho_ventas_internet o hecho_ventas_revendedor
def transformar_hecho_ventas(tablas, canal):
    hecho = tablas["trans_venta"]
    hecho = hecho[hecho["canal"] == canal].copy()

    # --- Llaves de fecha (dim_fecha se usa 3 veces: dimensión de rol) ---
    fechas = tablas["dim_fecha"][["key_dim_fecha", "fecha"]].copy()
    fechas["fecha"] = pd.to_datetime(fechas["fecha"]).dt.normalize()
    for papel in ["pedido", "vencimiento", "envio"]:
        hecho[f"dia_{papel}"] = pd.to_datetime(hecho[f"fecha_{papel}"]).dt.normalize()
        hecho = traer_llave(hecho, fechas.rename(columns={"fecha": f"dia_{papel}"}),
                            f"dia_{papel}", f"dia_{papel}", "key_dim_fecha",
                            f"key_fecha_{papel}")

    # --- Llaves de las demás dimensiones (código natural -> llave subrogada) ---
    productos = tablas["dim_producto"].rename(columns={"costo_estandar": "costo_estandar_producto"})
    hecho = hecho.merge(productos[["key_dim_producto", "id_producto", "costo_estandar_producto"]],
                        on="id_producto", how="left", validate="many_to_one")
    hecho = traer_llave(hecho, tablas["dim_promocion"], "id_promocion", "id_promocion",
                        "key_dim_promocion")
    hecho = traer_llave(hecho, tablas["dim_territorio"], "id_territorio", "id_territorio",
                        "key_dim_territorio")
    hecho = traer_llave(hecho, tablas["dim_moneda"], "codigo_moneda", "codigo_moneda",
                        "key_dim_moneda")
    if canal == "internet":
        hecho = traer_llave(hecho, tablas["dim_cliente"], "id_cliente", "id_cliente",
                            "key_dim_cliente")
    else:
        hecho = traer_llave(hecho, tablas["dim_revendedor"], "id_cliente", "id_cliente",
                            "key_dim_revendedor")
        hecho = traer_llave(hecho, tablas["dim_empleado"], "id_empleado", "id_empleado",
                            "key_dim_empleado")

    # --- MEDIDAS ---
    for columna in ["precio_unitario", "descuento_unitario", "subtotal_orden",
                    "impuesto_orden", "flete_orden", "costo_estandar_producto"]:
        hecho[columna] = pd.to_numeric(hecho[columna], errors="coerce")
    hecho["porcentaje_descuento"] = hecho["descuento_unitario"]
    hecho["monto_extendido"] = hecho["cantidad"] * hecho["precio_unitario"]
    hecho["monto_descuento"] = hecho["monto_extendido"] * hecho["porcentaje_descuento"]
    hecho["monto_venta"] = hecho["monto_extendido"] - hecho["monto_descuento"]
    hecho["costo_total_producto"] = hecho["cantidad"] * hecho["costo_estandar_producto"]
    # El impuesto y el flete vienen por PEDIDO: se reparten entre sus líneas
    # según el peso de cada línea en el subtotal del pedido
    peso = (hecho["monto_venta"] / hecho["subtotal_orden"].replace(0, pd.NA)).fillna(0)
    hecho["impuesto"] = peso * hecho["impuesto_orden"]
    hecho["flete"] = peso * hecho["flete_orden"]

    # --- Dejar solo llaves, dimensiones degeneradas y medidas ---
    if canal == "internet":
        llaves_canal = ["key_dim_cliente"]
    else:
        llaves_canal = ["key_dim_revendedor", "key_dim_empleado"]
    llaves = (["key_trans_venta", "key_dim_producto"] + llaves_canal +
              ["key_dim_promocion", "key_dim_territorio", "key_dim_moneda",
               "key_fecha_pedido", "key_fecha_vencimiento", "key_fecha_envio"])
    medidas = ["cantidad", "precio_unitario", "monto_extendido", "porcentaje_descuento",
               "monto_descuento", "costo_estandar_producto", "costo_total_producto",
               "monto_venta", "impuesto", "flete"]
    hecho = hecho[llaves + ["numero_orden", "numero_linea"] + medidas].copy()
    for columna in llaves:
        hecho[columna] = hecho[columna].astype("Int64")
    for columna in medidas[1:]:
        hecho[columna] = hecho[columna].astype(float).round(4)
    return agregar_fecha_carga(hecho)
