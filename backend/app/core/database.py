from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy.orm import DeclarativeBase
from app.core.config import settings

from sqlalchemy import event
from sqlalchemy.engine import Engine

# Crear motor asíncrono configurado para SQLite
engine = create_async_engine(
    settings.DATABASE_URL,
    echo=False
)

# En SQLite es necesario activar las claves foráneas explícitamente en cada conexión
@event.listens_for(Engine, "connect")
def set_sqlite_pragma(dbapi_connection, connection_record):
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()

# Creador de sesiones asíncronas
SessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autocommit=False,
    autoflush=False
)

# Clase base declarativa (SQLAlchemy 2.0+)
class Base(DeclarativeBase):
    pass

# Dependencia para obtener la sesión de base de datos
async def get_db():
    async with SessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()
