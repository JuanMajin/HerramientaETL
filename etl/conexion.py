# conexion.py : lee la configuración y crea las conexiones a SQL Server
import re
import yaml
import pandas as pd
from pathlib import Path
from sqlalchemy import create_engine, URL, text, inspect

# Carpeta principal del proyecto (la que contiene la carpeta "etl")
CARPETA_PROYECTO = Path(__file__).resolve().parent.parent


# Lee configuracion.yml y lo devuelve como diccionario
def leer_configuracion():
    ruta_archivo = CARPETA_PROYECTO / "configuracion.yml"
    with open(ruta_archivo, "r", encoding="utf-8") as archivo:
        return yaml.safe_load(archivo)


# Recibe los datos de una base (origen o bodega) y devuelve una conexión (engine)
def crear_conexion(datos, driver="ODBC Driver 17 for SQL Server"):
    # Cadena de conexión ODBC: la misma información que pones en SSMS para entrar
    cadena = (f"DRIVER={{{driver}}};"
              f"SERVER={datos['servidor']};"
              f"DATABASE={datos['base_datos']};"
              "TrustServerCertificate=yes;")   # evita el error de certificado en el PC local
    if datos.get("autenticacion_windows", True):
        cadena += "Trusted_Connection=yes;"
    else:
        cadena += f"UID={datos['usuario']};PWD={datos['contrasena']};"
    direccion = URL.create("mssql+pyodbc", query={"odbc_connect": cadena})
    # fast_executemany hace que guardar miles de filas sea mucho más rápido
    return create_engine(direccion, fast_executemany=True)


# ---- Pequeñas ayudas para hablar con la base de datos ----

# Ejecuta una consulta SELECT y devuelve el resultado como DataFrame
def consultar(conexion, sql):
    return pd.read_sql_query(sql, conexion)


# Ejecuta órdenes SQL que NO devuelven datos (CREATE, DROP...).
# Si el texto trae varias partes separadas por "GO" (como en SSMS), las ejecuta una por una.
def ejecutar_sql(conexion, sql):
    partes = [p.strip() for p in re.split(r"^\s*GO\s*$", sql, flags=re.MULTILINE | re.IGNORECASE)]
    # begin() guarda los cambios (commit) al terminar
    with conexion.begin() as transaccion:
        for parte in partes:
            if parte:
                transaccion.exec_driver_sql(parte)


# Ejecuta una consulta que devuelve un solo valor (por ejemplo COUNT(*))
def consultar_valor(conexion, sql):
    with conexion.connect() as con:
        return con.execute(text(sql)).scalar()


# Devuelve la lista de tablas que existen en una base
def tablas_existentes(conexion):
    return inspect(conexion).get_table_names()
