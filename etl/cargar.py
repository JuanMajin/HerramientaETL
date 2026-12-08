# cargar.py : la "L" del ETL. Guarda las tablas transformadas en la bodega.
from etl import conexion as cx

# Orden para borrar: primero los hechos (dependen de las demás) y al final las dimensiones
TABLAS_BODEGA = ["hecho_ventas_internet", "hecho_ventas_revendedor", "trans_venta",
                 "dim_fecha", "dim_producto", "dim_cliente", "dim_revendedor",
                 "dim_empleado", "dim_promocion", "dim_territorio", "dim_moneda"]


# Ejecuta crear_tablas.sql
def crear_tablas(bodega):
    instrucciones = (cx.CARPETA_PROYECTO / "crear_tablas.sql").read_text(encoding="utf-8")
    cx.ejecutar_sql(bodega, instrucciones)
    print("  Tablas de la bodega creadas.")


# Crea las tablas de la bodega si todavía no existen
def crear_tablas_si_no_existen(bodega):
    if "hecho_ventas_internet" in cx.tablas_existentes(bodega):
        print("  Las tablas de la bodega ya existen.")
    else:
        crear_tablas(bodega)


# Deja la bodega vacía antes de una carga completa (para no duplicar datos).
# En SQL Server no se puede hacer TRUNCATE a tablas con llaves foráneas, así que
# borramos las tablas y las volvemos a crear: así las llaves vuelven a empezar en 1.
def vaciar_bodega(bodega):
    borrar = "\nGO\n".join(f"DROP TABLE IF EXISTS {tabla}" for tabla in TABLAS_BODEGA)
    cx.ejecutar_sql(bodega, borrar)
    crear_tablas(bodega)
    print("  Bodega vaciada (lista para una carga completa).")


# Guarda un DataFrame en una tabla de la bodega
def cargar_tabla(tabla, nombre_tabla, bodega):
    # append = agregar filas a la tabla ya creada; index=False porque las llaves
    # las pone SQL Server (IDENTITY); chunksize = enviar de a 1.000 filas
    tabla.to_sql(nombre_tabla, bodega, if_exists="append", index=False, chunksize=1000)
    print(f"  Cargada {nombre_tabla}: {len(tabla)} filas")
