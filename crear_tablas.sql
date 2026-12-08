-- ============================================================
-- crear_tablas.sql : crea las tablas vacías de la bodega AdventureWorks (SQL Server)
-- El ETL lo ejecuta solo; también se puede correr en SSMS sobre bodega_adventureworks
-- Dos data marts que comparten dimensiones (dimensiones conformadas):
--   * hecho_ventas_internet   (Internet Sales)
--   * hecho_ventas_revendedor (Reseller Sales)
-- Primero las dimensiones, después la tabla auxiliar y al final los hechos
-- ============================================================

-- Dimensión fecha: un registro por cada día del calendario
CREATE TABLE dim_fecha (
  key_dim_fecha INT IDENTITY(1,1) PRIMARY KEY,      -- llave subrogada
  fecha DATE UNIQUE,                     -- el día que representa la fila
  anio INTEGER,
  semestre INTEGER,
  trimestre INTEGER,
  mes INTEGER,
  nombre_mes NVARCHAR(20),
  anio_mes NVARCHAR(7),                   -- texto aaaa-mm, útil para reportes
  dia INTEGER,
  dia_semana INTEGER,                    -- 0 = lunes ... 6 = domingo
  nombre_dia NVARCHAR(20),
  es_fin_semana BIT,
  fecha_carga DATE                       -- columna de control
);
GO

-- Dimensión producto (con su subcategoría y categoría "aplanadas")
CREATE TABLE dim_producto (
  key_dim_producto INT IDENTITY(1,1) PRIMARY KEY,
  id_producto INTEGER UNIQUE,            -- llave natural (productid)
  numero_producto NVARCHAR(40),
  nombre NVARCHAR(100),
  color NVARCHAR(30),
  tamano NVARCHAR(10),
  linea NVARCHAR(20),
  clase NVARCHAR(20),
  estilo NVARCHAR(20),
  subcategoria NVARCHAR(60),
  categoria NVARCHAR(60),
  costo_estandar NUMERIC(14,4),
  precio_lista NUMERIC(14,4),
  fecha_carga DATE
);
GO

-- Dimensión cliente: personas que compran por internet
CREATE TABLE dim_cliente (
  key_dim_cliente INT IDENTITY(1,1) PRIMARY KEY,
  id_cliente INTEGER UNIQUE,             -- llave natural (customerid)
  nombre NVARCHAR(60),
  apellido NVARCHAR(60),
  nombre_completo NVARCHAR(160),
  ciudad NVARCHAR(60),
  estado_provincia NVARCHAR(60),
  pais NVARCHAR(60),
  codigo_postal NVARCHAR(20),
  fecha_carga DATE
);
GO

-- Dimensión revendedor: tiendas que le compran a AdventureWorks
CREATE TABLE dim_revendedor (
  key_dim_revendedor INT IDENTITY(1,1) PRIMARY KEY,
  id_cliente INTEGER UNIQUE,             -- llave natural (customerid de la tienda)
  id_tienda INTEGER,
  nombre_revendedor NVARCHAR(100),
  ciudad NVARCHAR(60),
  estado_provincia NVARCHAR(60),
  pais NVARCHAR(60),
  fecha_carga DATE
);
GO

-- Dimensión empleado: vendedores que atienden a los revendedores
CREATE TABLE dim_empleado (
  key_dim_empleado INT IDENTITY(1,1) PRIMARY KEY,
  id_empleado INTEGER UNIQUE,            -- llave natural (businessentityid)
  nombre_completo NVARCHAR(160),
  cargo NVARCHAR(60),
  territorio NVARCHAR(60),
  cuota_ventas NUMERIC(14,2),
  fecha_carga DATE
);
GO

-- Dimensión promoción (ofertas especiales y descuentos)
CREATE TABLE dim_promocion (
  key_dim_promocion INT IDENTITY(1,1) PRIMARY KEY,
  id_promocion INTEGER UNIQUE,
  descripcion NVARCHAR(255),
  porcentaje_descuento NUMERIC(10,4),
  tipo NVARCHAR(60),
  categoria NVARCHAR(60),
  fecha_inicio DATE,
  fecha_fin DATE,
  fecha_carga DATE
);
GO

-- Dimensión territorio de ventas
CREATE TABLE dim_territorio (
  key_dim_territorio INT IDENTITY(1,1) PRIMARY KEY,
  id_territorio INTEGER UNIQUE,
  region NVARCHAR(60),
  pais NVARCHAR(60),
  grupo NVARCHAR(60),                     -- North America, Europe, Pacific
  fecha_carga DATE
);
GO

-- Dimensión moneda
CREATE TABLE dim_moneda (
  key_dim_moneda INT IDENTITY(1,1) PRIMARY KEY,
  codigo_moneda NVARCHAR(3) UNIQUE,
  nombre NVARCHAR(60),
  fecha_carga DATE
);
GO

-- Tabla auxiliar: todas las líneas de pedido (internet y revendedor) juntas
CREATE TABLE trans_venta (
  key_trans_venta INT IDENTITY(1,1) PRIMARY KEY,
  numero_orden NVARCHAR(20),
  numero_linea INTEGER,
  canal NVARCHAR(20),                     -- internet o revendedor
  fecha_pedido DATE,
  fecha_vencimiento DATE,
  fecha_envio DATE,
  id_cliente INTEGER,
  id_empleado INTEGER,
  id_producto INTEGER,
  id_promocion INTEGER,
  id_territorio INTEGER,
  codigo_moneda NVARCHAR(3),
  cantidad INTEGER,
  precio_unitario NUMERIC(14,4),
  descuento_unitario NUMERIC(10,4),
  subtotal_orden NUMERIC(14,4),
  impuesto_orden NUMERIC(14,4),
  flete_orden NUMERIC(14,4),
  fecha_carga DATE,
  UNIQUE (numero_orden, numero_linea)    -- una línea no puede repetirse
);
GO

-- HECHO 1: ventas por internet. Grano: una línea de un pedido hecho por internet
CREATE TABLE hecho_ventas_internet (
  key_hecho_internet INT IDENTITY(1,1) PRIMARY KEY,
  key_trans_venta INTEGER REFERENCES trans_venta(key_trans_venta),
  key_dim_producto INTEGER REFERENCES dim_producto(key_dim_producto),
  key_dim_cliente INTEGER REFERENCES dim_cliente(key_dim_cliente),
  key_dim_promocion INTEGER REFERENCES dim_promocion(key_dim_promocion),
  key_dim_territorio INTEGER REFERENCES dim_territorio(key_dim_territorio),
  key_dim_moneda INTEGER REFERENCES dim_moneda(key_dim_moneda),
  key_fecha_pedido INTEGER REFERENCES dim_fecha(key_dim_fecha),
  key_fecha_vencimiento INTEGER REFERENCES dim_fecha(key_dim_fecha),
  key_fecha_envio INTEGER REFERENCES dim_fecha(key_dim_fecha),
  numero_orden NVARCHAR(20),              -- dimensión degenerada
  numero_linea INTEGER,                  -- dimensión degenerada
  cantidad INTEGER,                      -- medidas desde aquí
  precio_unitario NUMERIC(14,4),
  monto_extendido NUMERIC(14,4),
  porcentaje_descuento NUMERIC(10,4),
  monto_descuento NUMERIC(14,4),
  costo_estandar_producto NUMERIC(14,4),
  costo_total_producto NUMERIC(14,4),
  monto_venta NUMERIC(14,4),
  impuesto NUMERIC(14,4),
  flete NUMERIC(14,4),
  fecha_carga DATE
);
GO

-- HECHO 2: ventas a revendedores. Grano: una línea de un pedido de un revendedor
CREATE TABLE hecho_ventas_revendedor (
  key_hecho_revendedor INT IDENTITY(1,1) PRIMARY KEY,
  key_trans_venta INTEGER REFERENCES trans_venta(key_trans_venta),
  key_dim_producto INTEGER REFERENCES dim_producto(key_dim_producto),
  key_dim_revendedor INTEGER REFERENCES dim_revendedor(key_dim_revendedor),
  key_dim_empleado INTEGER REFERENCES dim_empleado(key_dim_empleado),
  key_dim_promocion INTEGER REFERENCES dim_promocion(key_dim_promocion),
  key_dim_territorio INTEGER REFERENCES dim_territorio(key_dim_territorio),
  key_dim_moneda INTEGER REFERENCES dim_moneda(key_dim_moneda),
  key_fecha_pedido INTEGER REFERENCES dim_fecha(key_dim_fecha),
  key_fecha_vencimiento INTEGER REFERENCES dim_fecha(key_dim_fecha),
  key_fecha_envio INTEGER REFERENCES dim_fecha(key_dim_fecha),
  numero_orden NVARCHAR(20),
  numero_linea INTEGER,
  cantidad INTEGER,
  precio_unitario NUMERIC(14,4),
  monto_extendido NUMERIC(14,4),
  porcentaje_descuento NUMERIC(10,4),
  monto_descuento NUMERIC(14,4),
  costo_estandar_producto NUMERIC(14,4),
  costo_total_producto NUMERIC(14,4),
  monto_venta NUMERIC(14,4),
  impuesto NUMERIC(14,4),
  flete NUMERIC(14,4),
  fecha_carga DATE
);
GO

-- Índices para que los reportes que unen hechos con dimensiones sean rápidos
CREATE INDEX idx_internet_producto ON hecho_ventas_internet (key_dim_producto);
GO
CREATE INDEX idx_internet_fecha ON hecho_ventas_internet (key_fecha_pedido);
GO
CREATE INDEX idx_revendedor_producto ON hecho_ventas_revendedor (key_dim_producto);
GO
CREATE INDEX idx_revendedor_fecha ON hecho_ventas_revendedor (key_fecha_pedido);
GO
