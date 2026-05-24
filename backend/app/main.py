from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from contextlib import asynccontextmanager
import os

from app.core.config import settings
from app.core.database import engine, Base, SessionLocal
from app.core.redis_client import init_redis, close_redis
from app.core.security import get_password_hash
from app.models.models import Comercio, Sucursal, Usuario, Categoria, Producto, Cliente
from app.services.websocket import socket_manager

# Importar routers
from app.api import auth, productos, categorias, cajas, ventas, clientes, dashboard

async def seed_data():
    async with SessionLocal() as db:
        # Verificar si ya hay comercios
        from sqlalchemy import select
        result = await db.execute(select(Comercio))
        if result.scalar_one_or_none():
            return # Ya sembrado
            
        # 1. Crear Comercio
        comercio = Comercio(
            nombre="Nexora Fit Gym",
            propietario="Mayol Studio",
            plan="Premium",
            estado="Activo"
        )
        db.add(comercio)
        await db.flush()
        
        # 2. Crear Sucursal
        sucursal = Sucursal(
            comercio_id=comercio.id,
            nombre="Sucursal Almagro",
            direccion="Av. Rivadavia 4500, CABA"
        )
        db.add(sucursal)
        await db.flush()
        
        # 3. Crear Categorías
        cat_suplementos = Categoria(comercio_id=comercio.id, nombre="Suplementos")
        cat_bebidas = Categoria(comercio_id=comercio.id, nombre="Bebidas")
        cat_accesorios = Categoria(comercio_id=comercio.id, nombre="Indumentaria y Accesorios")
        db.add_all([cat_suplementos, cat_bebidas, cat_accesorios])
        await db.flush()
        
        # 4. Crear Usuario Administrador
        usuario_admin = Usuario(
            comercio_id=comercio.id,
            sucursal_id=sucursal.id,
            nombre="Administrador Nexora",
            email="admin@nexorapos.com",
            password=get_password_hash("admin123"),
            rol="Admin",
            estado="Activo"
        )
        # Crear Usuario Cajero
        usuario_cajero = Usuario(
            comercio_id=comercio.id,
            sucursal_id=sucursal.id,
            nombre="Juan Cajero",
            email="cajero@nexorapos.com",
            password=get_password_hash("cajero123"),
            rol="Cajero",
            estado="Activo"
        )
        db.add_all([usuario_admin, usuario_cajero])
        await db.flush()
        
        # 5. Crear Productos iniciales
        prod1 = Producto(
            sucursal_id=sucursal.id,
            categoria_id=cat_suplementos.id,
            nombre="Proteína Whey Gold Standard 2lb",
            sku="WHEY-GS-2LB",
            codigo_barras="748927028614",
            descripcion="Suplemento de proteína de suero de leche de alta calidad.",
            precio_compra=25000.0,
            precio_venta=39900.0,
            margen=((39900 - 25000) / 39900),
            stock=15.0,
            stock_minimo=5.0,
            stock_maximo=50.0,
            imagen_url=None,
            estado="Activo"
        )
        prod2 = Producto(
            sucursal_id=sucursal.id,
            categoria_id=cat_bebidas.id,
            nombre="Bebida Isotónica Gatorade 500ml",
            sku="GAT-500-ISO",
            codigo_barras="779007041122",
            descripcion="Bebida isotónica sabor Manzana.",
            precio_compra=800.0,
            precio_venta=1500.0,
            margen=((1500 - 800) / 1500),
            stock=4.0, # Stock bajo para disparar alertas inmediatamente!
            stock_minimo=10.0,
            stock_maximo=100.0,
            imagen_url=None,
            estado="Activo"
        )
        prod3 = Producto(
            sucursal_id=sucursal.id,
            categoria_id=cat_accesorios.id,
            nombre="Shaker Nexora Metálico",
            sku="SHK-NEX-MET",
            codigo_barras="123456789012",
            descripcion="Vaso mezclador térmico de acero inoxidable.",
            precio_compra=5000.0,
            precio_venta=9500.0,
            margen=((9500 - 5000) / 9500),
            stock=25.0,
            stock_minimo=3.0,
            stock_maximo=50.0,
            imagen_url=None,
            estado="Activo"
        )
        db.add_all([prod1, prod2, prod3])
        
        # 6. Crear un cliente por defecto
        cliente_consumidor = Cliente(
            comercio_id=comercio.id,
            nombre="Consumidor Final",
            documento="99999999",
            telefono="",
            email="consumidor@final.com",
            credito_disponible=0.0,
            puntos=0
        )
        cliente_vip = Cliente(
            comercio_id=comercio.id,
            nombre="Carlos Pérez (Socio)",
            documento="35123456",
            telefono="1122334455",
            email="carlos@gmail.com",
            credito_disponible=50000.0,
            puntos=150
        )
        db.add_all([cliente_consumidor, cliente_vip])
        
        await db.commit()

import traceback

@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        print("Iniciando lifespan de FastAPI...", flush=True)
        # 1. Crear tablas en la base de datos si no existen
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        print("Tablas creadas/verificadas en la DB.", flush=True)
        
        # 2. Inicializar conexión a Redis
        await init_redis()
        print("Conexión a Redis inicializada.", flush=True)
        
        # 3. Sembrar datos de desarrollo si es necesario
        await seed_data()
        print("Datos sembrados con éxito.", flush=True)
        
        yield
        
        # Cerrar conexiones al apagar
        await close_redis()
    except Exception as e:
        err_msg = traceback.format_exc()
        print("FATAL ERROR EN LIFESPAN STARTUP:", flush=True)
        print(err_msg, flush=True)
        try:
            with open("app_startup_error.log", "w") as f:
                f.write(err_msg)
        except Exception as file_err:
            print(f"No se pudo guardar el log de error en archivo: {file_err}", flush=True)
        raise e

app = FastAPI(
    title=settings.PROJECT_NAME,
    lifespan=lifespan
)

# Configuración de CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Servir archivos estáticos (para subida de imágenes de productos)
os.makedirs("./static/uploads", exist_ok=True)
app.mount("/static", StaticFiles(directory="./static"), name="static")

# Incluir routers de la API
app.include_router(auth.router, prefix="/api/v1/auth", tags=["Autenticación"])
app.include_router(productos.router, prefix="/api/v1/productos", tags=["Productos"])
app.include_router(categorias.router, prefix="/api/v1/categorias", tags=["Categorías"])
app.include_router(cajas.router, prefix="/api/v1/cajas", tags=["Cajas"])
app.include_router(ventas.router, prefix="/api/v1/ventas", tags=["Ventas"])
app.include_router(clientes.router, prefix="/api/v1/clientes", tags=["Clientes"])
app.include_router(dashboard.router, prefix="/api/v1/dashboard", tags=["Dashboard"])

# Ruta WebSocket para notificaciones
@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await socket_manager.connect(websocket)
    try:
        while True:
            # Esperar mensajes si los hay, de lo contrario mantener la conexión
            data = await websocket.receive_text()
            # Se puede implementar lógica si el cliente envía datos (ej. pings o eventos)
    except WebSocketDisconnect:
        socket_manager.disconnect(websocket)
