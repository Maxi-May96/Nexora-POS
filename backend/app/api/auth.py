from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from datetime import timedelta

from app.core.database import get_db
from app.core.security import verify_password, get_password_hash, create_access_token, create_refresh_token
from app.core.config import settings
from app.models.models import Usuario, Comercio, Sucursal
from app.schemas.schemas import UsuarioCreate, UsuarioResponse, UsuarioLogin, Token

router = APIRouter()

@router.post("/register-commerce", response_model=UsuarioResponse, status_code=status.HTTP_201_CREATED)
async def register_commerce(
    comercio_nombre: str,
    propietario: str,
    user_in: UsuarioCreate,
    db: AsyncSession = Depends(get_db)
):
    # Verificar si el usuario ya existe
    query = select(Usuario).where(Usuario.email == user_in.email)
    result = await db.execute(query)
    existing_user = result.scalar_one_or_none()
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Ya existe un usuario registrado con este correo electrónico."
        )

    # 1. Crear el Comercio
    nuevo_comercio = Comercio(
        nombre=comercio_nombre,
        propietario=propietario,
        plan="Basic",
        estado="Activo"
    )
    db.add(nuevo_comercio)
    await db.flush()  # Para obtener el id del comercio

    # 2. Crear la Sucursal Principal por defecto
    nueva_sucursal = Sucursal(
        comercio_id=nuevo_comercio.id,
        nombre="Casa Central",
        direccion="Dirección principal"
    )
    db.add(nueva_sucursal)
    await db.flush()  # Para obtener el id de la sucursal

    # 3. Crear el Usuario Administrador del Comercio
    hashed_password = get_password_hash(user_in.password)
    nuevo_usuario = Usuario(
        nombre=user_in.nombre,
        email=user_in.email,
        password=hashed_password,
        rol="Admin",  # Administrador de Comercio
        comercio_id=nuevo_comercio.id,
        sucursal_id=nueva_sucursal.id,
        estado="Activo"
    )
    db.add(nuevo_usuario)
    await db.commit()
    await db.refresh(nuevo_usuario)
    
    return nuevo_usuario

@router.post("/login", response_model=Token)
async def login(
    user_in: UsuarioLogin,
    db: AsyncSession = Depends(get_db)
):
    query = select(Usuario).where(Usuario.email == user_in.email)
    result = await db.execute(query)
    usuario = result.scalar_one_or_none()
    
    if not usuario or not verify_password(user_in.password, usuario.password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Correo electrónico o contraseña incorrectos",
        )
    
    if usuario.estado != "Activo":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="El usuario está inactivo, contacte al administrador"
        )
        
    # Crear token de acceso
    access_token_expires = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        subject=usuario.email,
        rol=usuario.rol,
        usuario_id=usuario.id,
        comercio_id=usuario.comercio_id,
        sucursal_id=usuario.sucursal_id,
        expires_delta=access_token_expires
    )
    
    return {
        "access_token": access_token,
        "token_type": "bearer"
    }

@router.get("/me", response_model=UsuarioResponse)
async def get_me(
    current_user: Usuario = Depends(get_db)  # Wait, get_current_user
):
    from app.api.deps import get_current_user
    # Para evitar imports circulares, importamos get_current_user aquí o lo inyectamos directamente
    pass

# Corregimos get_me para usar get_current_user importado normalmente
from app.api.deps import get_current_user
@router.get("/me", response_model=UsuarioResponse)
async def read_users_me(current_user: Usuario = Depends(get_current_user)):
    return current_user
