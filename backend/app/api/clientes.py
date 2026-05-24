from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_
from typing import List, Optional

from app.core.database import get_db
from app.api.deps import get_current_user
from app.models.models import Cliente, Usuario
from app.schemas.schemas import ClienteCreate, ClienteResponse

router = APIRouter()

@router.get("/", response_model=List[ClienteResponse])
async def list_clientes(
    q: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    current_user: Usuario = Depends(get_current_user)
):
    conditions = [Cliente.comercio_id == current_user.comercio_id]
    
    if q:
        conditions.append(Cliente.nombre.ilike(f"%{q}%"))
        
    query = select(Cliente).where(and_(*conditions))
    result = await db.execute(query)
    return result.scalars().all()

# Schema simple
from pydantic import BaseModel
class ClienteCreateSimple(BaseModel):
    nombre: str
    documento: Optional[str] = None
    telefono: Optional[str] = None
    email: Optional[str] = None
    credito_disponible: float = 0.0

@router.post("/", response_model=ClienteResponse, status_code=status.HTTP_201_CREATED)
async def create_cliente(
    cliente_in: ClienteCreateSimple, # simple schema for quick creation
    db: AsyncSession = Depends(get_db),
    current_user: Usuario = Depends(get_current_user)
):
    # Verificar si ya existe por documento o email
    if cliente_in.documento:
        dup_query = select(Cliente).where(
            and_(
                Cliente.documento == cliente_in.documento,
                Cliente.comercio_id == current_user.comercio_id
            )
        )
        dup_res = await db.execute(dup_query)
        if dup_res.scalar_one_or_none():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Ya existe un cliente con este documento."
            )

    nuevo_cliente = Cliente(
        comercio_id=current_user.comercio_id,
        nombre=cliente_in.nombre,
        documento=cliente_in.documento,
        telefono=cliente_in.telefono,
        email=cliente_in.email,
        credito_disponible=cliente_in.credito_disponible,
        puntos=0
    )
    db.add(nuevo_cliente)
    await db.commit()
    await db.refresh(nuevo_cliente)
    return nuevo_cliente

