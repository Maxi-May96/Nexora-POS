from pydantic import BaseModel, EmailStr, Field
from typing import Optional, List
from datetime import datetime

# Token Schemas
class Token(BaseModel):
    access_token: str
    token_type: str

class TokenData(BaseModel):
    email: Optional[str] = None
    rol: Optional[str] = None
    usuario_id: Optional[int] = None
    comercio_id: Optional[int] = None
    sucursal_id: Optional[int] = None

# Comercio Schemas
class ComercioBase(BaseModel):
    nombre: str
    propietario: str
    plan: Optional[str] = "Basic"

class ComercioCreate(ComercioBase):
    pass

class ComercioResponse(ComercioBase):
    id: int
    estado: str
    created_at: datetime
    
    class Config:
        from_attributes = True

# Sucursal Schemas
class SucursalBase(BaseModel):
    nombre: str
    direccion: Optional[str] = None

class SucursalCreate(SucursalBase):
    comercio_id: int

class SucursalResponse(SucursalBase):
    id: int
    comercio_id: int
    created_at: datetime
    
    class Config:
        from_attributes = True

# Usuario Schemas
class UsuarioBase(BaseModel):
    nombre: str
    email: EmailStr
    rol: str = "Cajero"  # SuperAdmin, Admin, Cajero, Supervisor
    estado: str = "Activo"
    comercio_id: Optional[int] = None
    sucursal_id: Optional[int] = None

class UsuarioCreate(UsuarioBase):
    password: str

class UsuarioResponse(UsuarioBase):
    id: int
    created_at: datetime
    
    class Config:
        from_attributes = True

class UsuarioLogin(BaseModel):
    email: EmailStr
    password: str

# Categoria Schemas
class CategoriaBase(BaseModel):
    nombre: str

class CategoriaCreate(CategoriaBase):
    comercio_id: int

class CategoriaResponse(CategoriaBase):
    id: int
    comercio_id: int
    created_at: datetime
    
    class Config:
        from_attributes = True

# Producto Schemas
class ProductoBase(BaseModel):
    nombre: str
    sku: Optional[str] = None
    codigo_barras: Optional[str] = None
    descripcion: Optional[str] = None
    precio_compra: float = 0.0
    precio_venta: float = 0.0
    stock: float = 0.0
    stock_minimo: float = 5.0
    stock_maximo: float = 100.0
    imagen_url: Optional[str] = None
    categoria_id: int
    sucursal_id: int

class ProductoCreate(ProductoBase):
    pass

class ProductoUpdate(BaseModel):
    nombre: Optional[str] = None
    sku: Optional[str] = None
    codigo_barras: Optional[str] = None
    descripcion: Optional[str] = None
    precio_compra: Optional[float] = None
    precio_venta: Optional[float] = None
    stock: Optional[float] = None
    stock_minimo: Optional[float] = None
    stock_maximo: Optional[float] = None
    imagen_url: Optional[str] = None
    categoria_id: Optional[int] = None
    estado: Optional[str] = None

class ProductoResponse(ProductoBase):
    id: int
    margen: float
    estado: str
    created_at: datetime
    categoria: Optional[CategoriaResponse] = None
    
    class Config:
        from_attributes = True

# Cliente Schemas
class ClienteBase(BaseModel):
    nombre: str
    documento: Optional[str] = None
    telefono: Optional[str] = None
    email: Optional[EmailStr] = None
    credito_disponible: float = 0.0
    puntos: int = 0

class ClienteCreate(ClienteBase):
    comercio_id: int

class ClienteResponse(ClienteBase):
    id: int
    comercio_id: int
    created_at: datetime
    
    class Config:
        from_attributes = True

# Movimiento Caja Schemas
class MovimientoCajaBase(BaseModel):
    tipo: str  # Ingreso, Egreso
    monto: float
    descripcion: str

class MovimientoCajaCreate(MovimientoCajaBase):
    caja_id: int

class MovimientoCajaResponse(MovimientoCajaBase):
    id: int
    caja_id: int
    fecha: datetime
    
    class Config:
        from_attributes = True

# Caja Schemas
class CajaBase(BaseModel):
    monto_apertura: float

class CajaCreate(CajaBase):
    sucursal_id: int

class CajaClose(BaseModel):
    monto_cierre: float

class CajaResponse(BaseModel):
    id: int
    sucursal_id: int
    usuario_id: int
    monto_apertura: float
    monto_cierre: Optional[float] = None
    estado: str
    apertura: datetime
    cierre: Optional[datetime] = None
    
    class Config:
        from_attributes = True

class CajaDetalleResponse(CajaResponse):
    movimientos: List[MovimientoCajaResponse] = []
    
    class Config:
        from_attributes = True

# Venta Detalle Schemas
class VentaDetalleBase(BaseModel):
    producto_id: int
    cantidad: float

class VentaDetalleCreate(VentaDetalleBase):
    pass

class VentaDetalleResponse(BaseModel):
    id: int
    producto_id: int
    cantidad: float
    precio_unitario: float
    subtotal: float
    producto_nombre: Optional[str] = None
    
    class Config:
        from_attributes = True

# Venta Schemas
class VentaBase(BaseModel):
    cliente_id: Optional[int] = None
    metodo_pago: str  # Efectivo, Tarjeta, Transferencia, QR, Mixto, Credito
    pagado_con: Optional[float] = 0.0
    vuelto: Optional[float] = 0.0

class VentaCreate(VentaBase):
    detalles: List[VentaDetalleCreate]

class VentaResponse(VentaBase):
    id: int
    usuario_id: int
    sucursal_id: int
    caja_id: Optional[int] = None
    total: float
    fecha: datetime
    detalles: List[VentaDetalleResponse] = []
    
    class Config:
        from_attributes = True

# Dashboard Metrics Schema
class DashboardMetrics(BaseModel):
    ventas_hoy: float
    ventas_mes: float
    ganancia_neta: float
    ticket_promedio: float
    total_ventas_cantidad: int
    productos_bajo_stock: List[dict]
    metodos_pago_populares: List[dict]
    ultimas_ventas: List[dict]
