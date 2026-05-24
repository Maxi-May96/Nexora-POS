from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, or_, and_
from sqlalchemy.orm import selectinload
from typing import List, Optional
import os
import shutil
import uuid

from app.core.database import get_db
from app.api.deps import get_current_user, CheckRole
from app.models.models import Producto, Usuario, Categoria
from app.schemas.schemas import ProductoCreate, ProductoResponse, ProductoUpdate

router = APIRouter()

# Directorio de subida de imágenes
UPLOAD_DIR = "./static/uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)

@router.get("/", response_model=List[ProductoResponse])
async def list_productos(
    q: Optional[str] = None,
    categoria_id: Optional[int] = None,
    alerta_stock: Optional[bool] = False,
    db: AsyncSession = Depends(get_db),
    current_user: Usuario = Depends(get_current_user)
):
    # Por seguridad, solo listamos productos que pertenecen a la sucursal del usuario
    conditions = [
        Producto.sucursal_id == current_user.sucursal_id,
        Producto.estado == "Activo"
    ]
    
    if q:
        conditions.append(or_(
            Producto.nombre.ilike(f"%{q}%"),
            Producto.sku.ilike(f"%{q}%"),
            Producto.codigo_barras.ilike(f"%{q}%")
        ))
        
    if categoria_id:
        conditions.append(Producto.categoria_id == categoria_id)
        
    if alerta_stock:
        conditions.append(Producto.stock <= Producto.stock_minimo)
        
    query = select(Producto).where(and_(*conditions)).options(selectinload(Producto.categoria))
    result = await db.execute(query)
    return result.scalars().all()

@router.get("/{producto_id}", response_model=ProductoResponse)
async def get_producto(
    producto_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: Usuario = Depends(get_current_user)
):
    query = select(Producto).where(
        Producto.id == producto_id,
        Producto.sucursal_id == current_user.sucursal_id
    ).options(selectinload(Producto.categoria))
    
    result = await db.execute(query)
    producto = result.scalar_one_or_none()
    if not producto:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Producto no encontrado en esta sucursal."
        )
    return producto

@router.post("/", response_model=ProductoResponse, status_code=status.HTTP_201_CREATED)
async def create_producto(
    producto_in: ProductoCreate,
    db: AsyncSession = Depends(get_db),
    current_user: Usuario = Depends(CheckRole(["Admin", "Supervisor", "SuperAdmin"]))
):
    # Validar que la categoría exista y pertenezca al comercio
    cat_query = select(Categoria).where(
        Categoria.id == producto_in.categoria_id,
        Categoria.comercio_id == current_user.comercio_id
    )
    cat_result = await db.execute(cat_query)
    if not cat_result.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="La categoría especificada no existe."
        )
        
    # Calcular margen
    compra = producto_in.precio_compra
    venta = producto_in.precio_venta
    margen = ((venta - compra) / venta) if venta > 0 else 0.0

    nuevo_producto = Producto(
        sucursal_id=current_user.sucursal_id,  # Forzar a la sucursal del usuario creador
        categoria_id=producto_in.categoria_id,
        nombre=producto_in.nombre,
        sku=producto_in.sku,
        codigo_barras=producto_in.codigo_barras,
        descripcion=producto_in.descripcion,
        precio_compra=compra,
        precio_venta=venta,
        margen=margen,
        stock=producto_in.stock,
        stock_minimo=producto_in.stock_minimo,
        stock_maximo=producto_in.stock_maximo,
        imagen_url=producto_in.imagen_url,
        estado="Activo"
    )
    db.add(nuevo_producto)
    await db.commit()
    await db.refresh(nuevo_producto)
    
    # Recargar relaciones
    query = select(Producto).where(Producto.id == nuevo_producto.id).options(selectinload(Producto.categoria))
    res = await db.execute(query)
    return res.scalar_one()

@router.put("/{producto_id}", response_model=ProductoResponse)
async def update_producto(
    producto_id: int,
    producto_update: ProductoUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: Usuario = Depends(CheckRole(["Admin", "Supervisor", "SuperAdmin"]))
):
    query = select(Producto).where(
        Producto.id == producto_id,
        Producto.sucursal_id == current_user.sucursal_id
    )
    result = await db.execute(query)
    producto = result.scalar_one_or_none()
    
    if not producto:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Producto no encontrado."
        )
        
    update_data = producto_update.model_dump(exclude_unset=True)
    
    # Calcular margen si cambian precios
    compra = update_data.get("precio_compra", producto.precio_compra)
    venta = update_data.get("precio_venta", producto.precio_venta)
    if "precio_compra" in update_data or "precio_venta" in update_data:
        update_data["margen"] = ((venta - compra) / venta) if venta > 0 else 0.0
        
    for key, value in update_data.items():
        setattr(producto, key, value)
        
    await db.commit()
    await db.refresh(producto)
    
    # Recargar con categoría
    query = select(Producto).where(Producto.id == producto.id).options(selectinload(Producto.categoria))
    res = await db.execute(query)
    return res.scalar_one()

@router.delete("/{producto_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_producto(
    producto_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: Usuario = Depends(CheckRole(["Admin", "SuperAdmin"]))
):
    query = select(Producto).where(
        Producto.id == producto_id,
        Producto.sucursal_id == current_user.sucursal_id
    )
    result = await db.execute(query)
    producto = result.scalar_one_or_none()
    
    if not producto:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Producto no encontrado."
        )
        
    producto.estado = "Inactivo"
    await db.commit()
    return None

@router.post("/upload-image")
async def upload_image(
    file: UploadFile = File(...),
    current_user: Usuario = Depends(CheckRole(["Admin", "Supervisor", "SuperAdmin"]))
):
    extension = file.filename.split(".")[-1]
    filename = f"{uuid.uuid4()}.{extension}"
    filepath = os.path.join(UPLOAD_DIR, filename)
    
    with open(filepath, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
        
    return {"url": f"/static/uploads/{filename}"}
