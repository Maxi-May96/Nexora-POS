from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import List

from app.core.database import get_db
from app.api.deps import get_current_user, CheckRole
from app.models.models import Categoria, Usuario
from app.schemas.schemas import CategoriaCreate, CategoriaResponse

router = APIRouter()

@router.get("/", response_model=List[CategoriaResponse])
async def list_categorias(
    db: AsyncSession = Depends(get_db),
    current_user: Usuario = Depends(get_current_user)
):
    # Solo listar categorías del comercio del usuario actual
    query = select(Categoria).where(Categoria.comercio_id == current_user.comercio_id)
    result = await db.execute(query)
    return result.scalars().all()

@router.post("/", response_model=CategoriaResponse, status_code=status.HTTP_201_CREATED)
async def create_categoria(
    categoria_in: CategoriaBaseCreateSimple, # Let's accept a simple body with just 'nombre'
    db: AsyncSession = Depends(get_db),
    current_user: Usuario = Depends(CheckRole(["Admin", "Supervisor", "SuperAdmin"]))
):
    # Validar duplicados en el mismo comercio
    query = select(Categoria).where(
        Categoria.comercio_id == current_user.comercio_id,
        Categoria.nombre == categoria_in.nombre
    )
    result = await db.execute(query)
    if result.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Ya existe una categoría con este nombre."
        )

    nueva_categoria = Categoria(
        nombre=categoria_in.nombre,
        comercio_id=current_user.comercio_id
    )
    db.add(nueva_categoria)
    await db.commit()
    await db.refresh(nueva_categoria)
    return nueva_categoria

# Para soportar CategoriaBaseCreateSimple, lo definimos aquí o usamos Pydantic
from pydantic import BaseModel
class CategoriaBaseCreateSimple(BaseModel):
    nombre: str
