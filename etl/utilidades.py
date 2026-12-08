# utilidades.py : verificaciones de calidad y detección de datos nuevos
from etl import conexion as cx


# Compara filas de entrada contra filas de salida (no se debe perder ni duplicar nada)
def verificar_conteo(filas_origen, bodega, nombre_tabla):
    filas_bodega = cx.consultar_valor(bodega, f"SELECT COUNT(*) FROM {nombre_tabla}")
    estado = "OK    " if filas_origen == filas_bodega else "ALERTA"
    print(f"  {estado} {nombre_tabla}: origen={filas_origen} bodega={filas_bodega}")
    return filas_origen == filas_bodega


# Compara el dinero: el total vendido en el origen debe ser igual al de la bodega
def verificar_suma(total_origen, bodega, nombre_tabla, columna="monto_venta"):
    total_bodega = float(cx.consultar_valor(bodega, f"SELECT SUM({columna}) FROM {nombre_tabla}") or 0)
    coincide = abs(float(total_origen) - total_bodega) < 1  # tolerancia de 1 dólar por redondeo
    estado = "OK    " if coincide else "ALERTA"
    print(f"  {estado} {nombre_tabla}.{columna}: origen={float(total_origen):,.2f} "
          f"bodega={total_bodega:,.2f}")
    return coincide


# ¿Hay pedidos en el origen más nuevos que los que ya están en la bodega?
def hay_datos_nuevos(origen, bodega):
    ultima_origen = cx.consultar_valor(origen, "SELECT MAX(orderdate) FROM Sales.SalesOrderHeader")
    ultima_bodega = cx.consultar_valor(bodega, "SELECT MAX(fecha_pedido) FROM trans_venta")
    # Si la bodega está vacía, sí hay que cargar
    if ultima_bodega is None:
        return True
    print(f"  Último pedido en origen: {ultima_origen}")
    print(f"  Último pedido en bodega: {ultima_bodega}")
    return str(ultima_origen)[:10] > str(ultima_bodega)[:10]
