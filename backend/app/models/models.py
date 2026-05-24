from sqlalchemy import Column, Integer, String, Float, DateTime, ForeignKey, Text
from sqlalchemy.orm import relationship
from datetime import datetime
from app.core.database import Base

class Comercio(Base):
    __tablename__ = "comercios"

    id = Column(Integer, primary_key=True, index=True)
    nombre = Column(String(100), nullable=False)
    propietario = Column(String(100), nullable=False)
    plan = Column(String(20), default="Basic")  # Basic, Premium, Enterprise
    estado = Column(String(20), default="Activo")  # Activo, Suspendido
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relaciones
    sucursales = relationship("Sucursal", back_populates="comercio", cascade="all, delete-orphan")
    categorias = relationship("Categoria", back_populates="comercio", cascade="all, delete-orphan")
    clientes = relationship("Cliente", back_populates="comercio", cascade="all, delete-orphan")
    usuarios = relationship("Usuario", back_populates="comercio", cascade="all, delete-orphan")

class Sucursal(Base):
    __tablename__ = "sucursales"

    id = Column(Integer, primary_key=True, index=True)
    comercio_id = Column(Integer, ForeignKey("comercios.id"), nullable=False)
    nombre = Column(String(100), nullable=False)
    direccion = Column(String(200), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relaciones
    comercio = relationship("Comercio", back_populates="sucursales")
    productos = relationship("Producto", back_populates="sucursal", cascade="all, delete-orphan")
    cajas = relationship("Caja", back_populates="sucursal", cascade="all, delete-orphan")
    ventas = relationship("Venta", back_populates="sucursal")
    usuarios = relationship("Usuario", back_populates="sucursal")

class Usuario(Base):
    __tablename__ = "usuarios"

    id = Column(Integer, primary_key=True, index=True)
    comercio_id = Column(Integer, ForeignKey("comercios.id"), nullable=True)  # Nullable para SuperAdmins
    sucursal_id = Column(Integer, ForeignKey("sucursales.id"), nullable=True)  # Nullable
    nombre = Column(String(100), nullable=False)
    email = Column(String(100), unique=True, index=True, nullable=False)
    password = Column(String(100), nullable=False)
    rol = Column(String(20), default="Cajero")  # SuperAdmin, Admin, Cajero, Supervisor
    estado = Column(String(20), default="Activo")  # Activo, Inactivo
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relaciones
    comercio = relationship("Comercio", back_populates="usuarios")
    sucursal = relationship("Sucursal", back_populates="usuarios")
    cajas = relationship("Caja", back_populates="usuario")
    ventas = relationship("Venta", back_populates="usuario")

class Categoria(Base):
    __tablename__ = "categorias"

    id = Column(Integer, primary_key=True, index=True)
    comercio_id = Column(Integer, ForeignKey("comercios.id"), nullable=False)
    nombre = Column(String(100), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relaciones
    comercio = relationship("Comercio", back_populates="categorias")
    productos = relationship("Producto", back_populates="categoria")

class Producto(Base):
    __tablename__ = "productos"

    id = Column(Integer, primary_key=True, index=True)
    sucursal_id = Column(Integer, ForeignKey("sucursales.id"), nullable=False)
    categoria_id = Column(Integer, ForeignKey("categorias.id"), nullable=False)
    nombre = Column(String(150), nullable=False)
    sku = Column(String(50), index=True, nullable=True)
    codigo_barras = Column(String(50), index=True, nullable=True)
    descripcion = Column(Text, nullable=True)
    precio_compra = Column(Float, default=0.0)
    precio_venta = Column(Float, default=0.0)
    margen = Column(Float, default=0.0)
    stock = Column(Float, default=0.0)
    stock_minimo = Column(Float, default=5.0)
    stock_maximo = Column(Float, default=100.0)
    imagen_url = Column(String(250), nullable=True)
    estado = Column(String(20), default="Activo")  # Activo, Inactivo
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relaciones
    sucursal = relationship("Sucursal", back_populates="productos")
    categoria = relationship("Categoria", back_populates="productos")
    venta_detalles = relationship("VentaDetalle", back_populates="producto")

class Cliente(Base):
    __tablename__ = "clientes"

    id = Column(Integer, primary_key=True, index=True)
    comercio_id = Column(Integer, ForeignKey("comercios.id"), nullable=False)
    nombre = Column(String(100), nullable=False)
    documento = Column(String(20), nullable=True)
    telefono = Column(String(30), nullable=True)
    email = Column(String(100), nullable=True)
    credito_disponible = Column(Float, default=0.0)
    puntos = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relaciones
    comercio = relationship("Comercio", back_populates="clientes")
    ventas = relationship("Venta", back_populates="cliente")

class Caja(Base):
    __tablename__ = "cajas"

    id = Column(Integer, primary_key=True, index=True)
    sucursal_id = Column(Integer, ForeignKey("sucursales.id"), nullable=False)
    usuario_id = Column(Integer, ForeignKey("usuarios.id"), nullable=False)
    monto_apertura = Column(Float, nullable=False)
    monto_cierre = Column(Float, nullable=True)
    estado = Column(String(20), default="Abierta")  # Abierta, Cerrada
    apertura = Column(DateTime, default=datetime.utcnow)
    cierre = Column(DateTime, nullable=True)

    # Relaciones
    sucursal = relationship("Sucursal", back_populates="cajas")
    usuario = relationship("Usuario", back_populates="cajas")
    movimientos = relationship("MovimientoCaja", back_populates="caja", cascade="all, delete-orphan")
    ventas = relationship("Venta", back_populates="caja")

class MovimientoCaja(Base):
    __tablename__ = "movimientos_caja"

    id = Column(Integer, primary_key=True, index=True)
    caja_id = Column(Integer, ForeignKey("cajas.id"), nullable=False)
    tipo = Column(String(20), nullable=False)  # Ingreso, Egreso
    monto = Column(Float, nullable=False)
    descripcion = Column(String(200), nullable=False)
    fecha = Column(DateTime, default=datetime.utcnow)

    # Relaciones
    caja = relationship("Caja", back_populates="movimientos")

class Venta(Base):
    __tablename__ = "ventas"

    id = Column(Integer, primary_key=True, index=True)
    usuario_id = Column(Integer, ForeignKey("usuarios.id"), nullable=False)
    cliente_id = Column(Integer, ForeignKey("clientes.id"), nullable=True)
    sucursal_id = Column(Integer, ForeignKey("sucursales.id"), nullable=False)
    caja_id = Column(Integer, ForeignKey("cajas.id"), nullable=True)  # Nullable para ventas offline o sin caja
    total = Column(Float, nullable=False)
    metodo_pago = Column(String(50), nullable=False)  # Efectivo, Tarjeta, Transferencia, QR, Mixto, Credito
    pagado_con = Column(Float, nullable=True)
    vuelto = Column(Float, nullable=True)
    fecha = Column(DateTime, default=datetime.utcnow)

    # Relaciones
    usuario = relationship("Usuario", back_populates="ventas")
    cliente = relationship("Cliente", back_populates="ventas")
    sucursal = relationship("Sucursal", back_populates="ventas")
    caja = relationship("Caja", back_populates="ventas")
    detalles = relationship("VentaDetalle", back_populates="venta", cascade="all, delete-orphan")

class VentaDetalle(Base):
    __tablename__ = "venta_detalles"

    id = Column(Integer, primary_key=True, index=True)
    venta_id = Column(Integer, ForeignKey("ventas.id"), nullable=False)
    producto_id = Column(Integer, ForeignKey("productos.id"), nullable=False)
    cantidad = Column(Float, nullable=False)
    precio_unitario = Column(Float, nullable=False)
    subtotal = Column(Float, nullable=False)

    # Relaciones
    venta = relationship("Venta", back_populates="detalles")
    producto = relationship("Producto", back_populates="venta_detalles")
