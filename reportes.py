# reportes.py : módulo de visualización de los data marts
#   Internet Sales  -> hecho_ventas_internet
#   Reseller Sales  -> hecho_ventas_revendedor
# Cada reporte consulta la BODEGA, muestra la tabla en pantalla y guarda
# una gráfica (.png) y una hoja de Excel en la carpeta "reportes".
#
# Uso:
#   python reportes.py                 -> menú interactivo
#   python reportes.py --todos         -> genera todos los reportes
#   python reportes.py --todos --anio 2013
import sys
import matplotlib
matplotlib.use("Agg")  # dibuja en archivos, sin abrir ventanas
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter
import pandas as pd
from etl import conexion

CARPETA_REPORTES = conexion.CARPETA_PROYECTO / "reportes"
AZUL, NARANJA = "#257de0", "#f47230"   # colores de las series
GRIS_TEXTO = "#666666"

HECHOS = {"internet": "hecho_ventas_internet", "revendedor": "hecho_ventas_revendedor"}
NOMBRE_CANAL = {"internet": "Internet", "revendedor": "Revendedores"}


# ------------------------------------------------------------------
# Consultas SQL de cada reporte
# ------------------------------------------------------------------

# Filtro opcional por año (int() evita que se cuele texto raro en el SQL)
def filtro_anio(anio):
    return f"WHERE f.anio = {int(anio)}" if anio else ""


# Ventas agrupadas por un campo de una dimensión, para un canal
def sql_agrupado(canal, campo, join_dim="", anio=None, limite=None, orden="ventas DESC"):
    hecho = HECHOS[canal]
    # En SQL Server el "solo los primeros N" se escribe TOP N
    top_sql = f"TOP {int(limite)}" if limite else ""
    return f"""
        SELECT {top_sql} {campo} AS grupo,
               COUNT(DISTINCT h.numero_orden) AS pedidos,
               SUM(h.cantidad) AS unidades,
               SUM(h.monto_venta) AS ventas,
               SUM(h.monto_venta - h.costo_total_producto) AS utilidad_bruta
        FROM {hecho} h
        JOIN dim_fecha f ON h.key_fecha_pedido = f.key_dim_fecha
        {join_dim}
        {filtro_anio(anio)}
        GROUP BY {campo}
        ORDER BY {orden}"""


JOIN_PRODUCTO = "JOIN dim_producto p ON h.key_dim_producto = p.key_dim_producto"
JOIN_TERRITORIO = "JOIN dim_territorio t ON h.key_dim_territorio = t.key_dim_territorio"
JOIN_CLIENTE = "JOIN dim_cliente c ON h.key_dim_cliente = c.key_dim_cliente"
JOIN_REVENDEDOR = "JOIN dim_revendedor r ON h.key_dim_revendedor = r.key_dim_revendedor"
JOIN_EMPLEADO = "JOIN dim_empleado e ON h.key_dim_empleado = e.key_dim_empleado"


# Lista de reportes: (título, función que arma el SQL, tipo de gráfica)
def lista_reportes():
    reportes = []
    for canal in ["internet", "revendedor"]:
        n = NOMBRE_CANAL[canal]
        reportes += [
            (f"{n}: ventas por año",
             lambda a, c=canal: sql_agrupado(c, "f.anio", anio=a, orden="grupo"), "columnas"),
            (f"{n}: ventas por mes",
             lambda a, c=canal: sql_agrupado(c, "f.anio_mes", anio=a, orden="grupo"), "linea"),
            (f"{n}: ventas por categoría de producto",
             lambda a, c=canal: sql_agrupado(c, "p.categoria", JOIN_PRODUCTO, a), "barras"),
            (f"{n}: top 10 productos",
             lambda a, c=canal: sql_agrupado(c, "p.nombre", JOIN_PRODUCTO, a, 10), "barras"),
            (f"{n}: ventas por territorio",
             lambda a, c=canal: sql_agrupado(c, "t.region", JOIN_TERRITORIO, a), "barras"),
        ]
    reportes += [
        ("Internet: top 10 clientes",
         lambda a: sql_agrupado("internet", "c.nombre_completo", JOIN_CLIENTE, a, 10), "barras"),
        ("Revendedores: top 10 revendedores",
         lambda a: sql_agrupado("revendedor", "r.nombre_revendedor", JOIN_REVENDEDOR, a, 10), "barras"),
        ("Revendedores: ventas por vendedor",
         lambda a: sql_agrupado("revendedor", "e.nombre_completo", JOIN_EMPLEADO, a), "barras"),
        ("Comparativo: Internet vs Revendedores por año", None, "comparativo"),
    ]
    return reportes


# El comparativo une los dos data marts (comparten dim_fecha: dimensión conformada)
def datos_comparativo(bodega, anio):
    partes = []
    for canal in ["internet", "revendedor"]:
        tabla = conexion.consultar(bodega, sql_agrupado(canal, "f.anio", anio=anio, orden="grupo"))
        partes.append(tabla[["grupo", "ventas"]].rename(columns={"ventas": NOMBRE_CANAL[canal]}))
    return partes[0].merge(partes[1], on="grupo", how="outer").fillna(0)


# ------------------------------------------------------------------
# Gráficas
# ------------------------------------------------------------------

# Escribe los montos como $1.2M o $350K
def formato_dinero(valor, _=None):
    if abs(valor) >= 1e6:
        return f"${valor / 1e6:,.1f}M"
    if abs(valor) >= 1e3:
        return f"${valor / 1e3:,.0f}K"
    return f"${valor:,.0f}"


def estilo_basico(ejes, titulo):
    ejes.set_title(titulo, loc="left", fontsize=13, color="#191919")
    for borde in ["top", "right"]:
        ejes.spines[borde].set_visible(False)
    ejes.tick_params(colors=GRIS_TEXTO)
    ejes.set_axisbelow(True)


def graficar(tabla, titulo, tipo, ruta_png):
    figura, ejes = plt.subplots(figsize=(10, 5.5))
    estilo_basico(ejes, titulo)
    if tipo == "barras":
        # Barras horizontales: la más grande arriba
        datos = tabla.iloc[::-1]
        ejes.barh(datos["grupo"].astype(str), datos["ventas"], color=AZUL, height=0.6)
        ejes.xaxis.set_major_formatter(FuncFormatter(formato_dinero))
        ejes.grid(axis="x", color="#e6e6e6")
        for y, valor in enumerate(datos["ventas"]):
            ejes.text(valor, y, " " + formato_dinero(valor), va="center", fontsize=8, color=GRIS_TEXTO)
    elif tipo == "columnas":
        ejes.bar(tabla["grupo"].astype(str), tabla["ventas"], color=AZUL, width=0.6)
        ejes.yaxis.set_major_formatter(FuncFormatter(formato_dinero))
        ejes.grid(axis="y", color="#e6e6e6")
    elif tipo == "linea":
        ejes.plot(tabla["grupo"].astype(str), tabla["ventas"], color=AZUL, linewidth=2,
                  marker="o", markersize=4)
        ejes.yaxis.set_major_formatter(FuncFormatter(formato_dinero))
        ejes.grid(axis="y", color="#e6e6e6")
        # Mostramos una etiqueta de cada 3 meses para que no se amontonen
        etiquetas = tabla["grupo"].astype(str).tolist()
        ejes.set_xticks(range(0, len(etiquetas), 3))
        ejes.set_xticklabels(etiquetas[::3], rotation=45, ha="right")
    elif tipo == "comparativo":
        posiciones = range(len(tabla))
        ancho = 0.38
        ejes.bar([p - ancho / 2 for p in posiciones], tabla["Internet"], ancho,
                 color=AZUL, label="Internet")
        ejes.bar([p + ancho / 2 for p in posiciones], tabla["Revendedores"], ancho,
                 color=NARANJA, label="Revendedores")
        ejes.set_xticks(list(posiciones))
        ejes.set_xticklabels(tabla["grupo"].astype(str))
        ejes.yaxis.set_major_formatter(FuncFormatter(formato_dinero))
        ejes.grid(axis="y", color="#e6e6e6")
        ejes.legend(frameon=False)
    figura.tight_layout()
    figura.savefig(ruta_png, dpi=120)
    plt.close(figura)


# ------------------------------------------------------------------
# Ejecutar reportes
# ------------------------------------------------------------------

def nombre_archivo(titulo):
    reemplazos = str.maketrans("áéíóúñ", "aeioun")
    limpio = titulo.lower().translate(reemplazos)
    return "".join(ch if ch.isalnum() else "_" for ch in limpio).strip("_")


def generar_reporte(bodega, reporte, anio=None):
    titulo, armar_sql, tipo = reporte
    if anio:
        titulo = f"{titulo} ({anio})"
    if tipo == "comparativo":
        tabla = datos_comparativo(bodega, anio)
    else:
        tabla = conexion.consultar(bodega, armar_sql(anio))
    if tabla.empty:
        print(f"\n{titulo}: no hay datos.")
        return titulo, tabla

    CARPETA_REPORTES.mkdir(exist_ok=True)
    ruta_png = CARPETA_REPORTES / f"{nombre_archivo(titulo)}.png"
    graficar(tabla, titulo, tipo, ruta_png)

    print(f"\n=== {titulo} ===")
    print(tabla.to_string(index=False, float_format=lambda v: f"{v:,.2f}"))
    print(f"Gráfica guardada en: {ruta_png}")
    return titulo, tabla


# Guarda varias tablas en un mismo Excel, una hoja por reporte
def guardar_excel(resultados, nombre="reportes_ventas.xlsx"):
    ruta = CARPETA_REPORTES / nombre
    with pd.ExcelWriter(ruta) as excel:
        for i, (titulo, tabla) in enumerate(resultados, start=1):
            if not tabla.empty:
                # Excel solo permite 31 caracteres en el nombre de la hoja
                tabla.to_excel(excel, sheet_name=f"{i}_{nombre_archivo(titulo)}"[:31], index=False)
    print(f"\nExcel guardado en: {ruta}")


def generar_todos(bodega, anio=None):
    resultados = [generar_reporte(bodega, r, anio) for r in lista_reportes()]
    guardar_excel(resultados)


def menu(bodega):
    reportes = lista_reportes()
    while True:
        print("\n========= REPORTES DATA MARTS ADVENTUREWORKS =========")
        for i, (titulo, _, _) in enumerate(reportes, start=1):
            print(f"  {i:2}. {titulo}")
        print("   T. Generar TODOS (gráficas + Excel)")
        print("   0. Salir")
        opcion = input("Elige una opción: ").strip().upper()
        if opcion == "0":
            break
        texto_anio = input("Año a filtrar (Enter = todos los años): ").strip()
        anio = int(texto_anio) if texto_anio.isdigit() else None
        if opcion == "T":
            generar_todos(bodega, anio)
        elif opcion.isdigit() and 1 <= int(opcion) <= len(reportes):
            titulo, tabla = generar_reporte(bodega, reportes[int(opcion) - 1], anio)
            guardar_excel([(titulo, tabla)], f"{nombre_archivo(titulo)}.xlsx")
        else:
            print("Opción no válida.")


if __name__ == "__main__":
    config = conexion.leer_configuracion()
    bodega = conexion.crear_conexion(config["bodega"], config["driver"])
    argumentos = sys.argv[1:]
    anio = None
    if "--anio" in argumentos:
        anio = int(argumentos[argumentos.index("--anio") + 1])
    if "--todos" in argumentos:
        generar_todos(bodega, anio)
    else:
        menu(bodega)
