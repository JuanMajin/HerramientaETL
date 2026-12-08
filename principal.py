# principal.py : el "director de orquesta". Ejecuta el ETL completo en orden.
from etl import conexion, extraer, transformar, cargar, utilidades


def ejecutar_etl():
    print("=== INICIO DEL ETL ADVENTUREWORKS ===")

    # ---------- 0. Preparación ----------
    config = conexion.leer_configuracion()
    origen = conexion.crear_conexion(config["origen"], config["driver"])
    bodega = conexion.crear_conexion(config["bodega"], config["driver"])
    cargar.crear_tablas_si_no_existen(bodega)

    # ---------- 1. ¿Hay algo nuevo que cargar? ----------
    if not config.get("forzar_carga", False) and not utilidades.hay_datos_nuevos(origen, bodega):
        print("No hay datos nuevos desde la última carga. Fin.")
        return
    cargar.vaciar_bodega(bodega)

    # ---------- 2. Dimensiones (siempre antes que los hechos) ----------
    print("-- Dimensiones --")
    cargar.cargar_tabla(transformar.transformar_productos(extraer.extraer_productos(origen)),
                        "dim_producto", bodega)
    cargar.cargar_tabla(transformar.transformar_clientes(extraer.extraer_clientes(origen)),
                        "dim_cliente", bodega)
    cargar.cargar_tabla(transformar.transformar_revendedores(extraer.extraer_revendedores(origen)),
                        "dim_revendedor", bodega)
    cargar.cargar_tabla(transformar.transformar_empleados(extraer.extraer_empleados(origen)),
                        "dim_empleado", bodega)
    cargar.cargar_tabla(transformar.transformar_promociones(extraer.extraer_promociones(origen)),
                        "dim_promocion", bodega)
    cargar.cargar_tabla(transformar.transformar_territorios(extraer.extraer_territorios(origen)),
                        "dim_territorio", bodega)
    cargar.cargar_tabla(transformar.transformar_monedas(extraer.extraer_monedas(origen)),
                        "dim_moneda", bodega)

    # ---------- 3. Tabla auxiliar con todas las líneas de pedido ----------
    print("-- Líneas de pedido (trans_venta) --")
    ventas = extraer.extraer_ventas(origen)
    trans_venta = transformar.transformar_trans_venta(ventas)
    cargar.cargar_tabla(trans_venta, "trans_venta", bodega)

    # Guardamos cuántas líneas y cuánto dinero hay en el ORIGEN por canal (para verificar)
    encabezados = ventas["salesorderheader"]
    en_linea = encabezados["onlineorderflag"].astype(bool)
    canal_por_pedido = en_linea.set_axis(encabezados["salesorderid"])
    linea_es_internet = ventas["salesorderdetail"]["salesorderid"].map(canal_por_pedido)
    lineas_origen = {"internet": int(linea_es_internet.sum()),
                     "revendedor": int((~linea_es_internet.astype(bool)).sum())}
    dinero_origen = {"internet": encabezados.loc[en_linea, "subtotal"].astype(float).sum(),
                     "revendedor": encabezados.loc[~en_linea, "subtotal"].astype(float).sum()}

    # ---------- 4. Dimensión fecha (con el rango exacto de las ventas) ----------
    inicio, fin = transformar.rango_de_fechas(trans_venta)
    cargar.cargar_tabla(transformar.crear_dim_fecha(inicio, fin), "dim_fecha", bodega)

    # ---------- 5. Tablas de hechos (leen las llaves desde la bodega) ----------
    print("-- Hechos --")
    tablas_bodega = extraer.extraer_para_hechos(bodega)
    hecho_internet = transformar.transformar_hecho_ventas(tablas_bodega, "internet")
    cargar.cargar_tabla(hecho_internet, "hecho_ventas_internet", bodega)
    hecho_revendedor = transformar.transformar_hecho_ventas(tablas_bodega, "revendedor")
    cargar.cargar_tabla(hecho_revendedor, "hecho_ventas_revendedor", bodega)

    # ---------- 6. Verificación: no se pierde ni se duplica nada ----------
    print("-- Verificación --")
    utilidades.verificar_conteo(len(ventas["salesorderdetail"]), bodega, "trans_venta")
    utilidades.verificar_conteo(lineas_origen["internet"], bodega, "hecho_ventas_internet")
    utilidades.verificar_conteo(lineas_origen["revendedor"], bodega, "hecho_ventas_revendedor")
    utilidades.verificar_suma(dinero_origen["internet"], bodega, "hecho_ventas_internet")
    utilidades.verificar_suma(dinero_origen["revendedor"], bodega, "hecho_ventas_revendedor")
    print("=== ETL TERMINADO ===")


if __name__ == "__main__":
    ejecutar_etl()
