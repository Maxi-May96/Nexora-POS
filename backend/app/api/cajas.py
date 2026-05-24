from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, desc
from sqlalchemy.orm import selectinload
from datetime import datetime
from typing import List, Optional

from app.core.database import get_db
from app.api.deps import get_current_user, CheckRole
from app.models.models import Caja, MovimientoCaja, Usuario
from app.schemas.schemas import CajaBase, CajaResponse, CajaClose, MovimientoCajaCreate, MovimientoCajaResponse, CajaDetalleResponse

router = APIRouter()

@router.get("/estado", response_model=Optional[CajaResponse])
async def get_estado_caja(
    db: AsyncSession = Depends(get_db),
    current_user: Usuario = Depends(get_current_user)
):
    # Buscar caja abierta para el usuario en su sucursal
    query = select(Caja).where(
        and_(
            Caja.usuario_id == current_user.id,
            Caja.sucursal_id == current_user.sucursal_id,
            Caja.estado == "Abierta"
        )
    )
    result = await db.execute(query)
    return result.scalar_one_or_none()

@router.post("/abrir", response_model=CajaResponse, status_code=status.HTTP_201_CREATED)
async def abrir_caja(
    caja_in: CajaBase,
    db: AsyncSession = Depends(get_db),
    current_user: Usuario = Depends(get_current_user)
):
    # Verificar si ya tiene una caja abierta
    estado_query = select(Caja).where(
        and_(
            Caja.usuario_id == current_user.id,
            Caja.sucursal_id == current_user.sucursal_id,
            Caja.estado == "Abierta"
        )
    )
    result = await db.execute(estado_query)
    if result.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Ya tienes una caja abierta en esta sucursal."
        )

    nueva_caja = Caja(
        sucursal_id=current_user.sucursal_id,
        usuario_id=current_user.id,
        monto_apertura=caja_in.monto_apertura,
        estado="Abierta",
        apertura=datetime.utcnow()
    )
    db.add(nueva_caja)
    await db.commit()
    await db.refresh(nueva_caja)
    return nueva_caja

@router.post("/cerrar", response_model=CajaResponse)
async def cerrar_caja(
    caja_close: CajaClose,
    db: AsyncSession = Depends(get_db),
    current_user: Usuario = Depends(get_current_user)
):
    # Buscar caja abierta
    query = select(Caja).where(
        and_(
            Caja.usuario_id == current_user.id,
            Caja.sucursal_id == current_user.sucursal_id,
            Caja.estado == "Abierta"
        )
    )
    result = await db.execute(query)
    caja = result.scalar_one_or_none()
    
    if not caja:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No se encontró una caja abierta para cerrar."
        )

    caja.monto_cierre = caja_close.monto_cierre
    caja.estado = "Cerrada"
    caja.cierre = datetime.utcnow()
    
    await db.commit()
    await db.refresh(caja)
    return caja

@router.post("/movimiento", response_model=MovimientoCajaResponse, status_code=status.HTTP_201_CREATED)
async def registrar_movimiento(
    movimiento_in: MovimientoCajaCreate,
    db: AsyncSession = Depends(get_db),
    current_user: Usuario = Depends(get_current_user)
):
    # Validar que la caja pertenezca al usuario y esté abierta
    query = select(Caja).where(Caja.id == movimiento_in.caja_id)
    result = await db.execute(query)
    caja = result.scalar_one_or_none()
    
    if not caja:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="La caja especificada no existe."
        )
    if caja.estado != "Abierta":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="La caja está cerrada. Abra la caja para registrar movimientos."
        )
    if caja.usuario_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No tienes permiso para registrar movimientos en la caja de otro usuario."
        )

    nuevo_movimiento = MovimientoCaja(
        caja_id=movimiento_in.caja_id,
        tipo=movimiento_in.tipo,
        monto=movimiento_in.monto,
        descripcion=movimiento_in.descripcion,
        fecha=datetime.utcnow()
    )
    db.add(nuevo_movimiento)
    await db.commit()
    await db.refresh(nuevo_movimiento)
    return nuevo_movimiento

@router.get("/historial", response_model=List[CajaResponse])
async def historial_cajas(
    db: AsyncSession = Depends(get_db),
    current_user: Usuario = Depends(get_current_user)
):
    # Mostrar historial de cajas de la sucursal del usuario
    query = select(Caja).where(Caja.sucursal_id == current_user.sucursal_id).order_by(desc(Caja.apertura))
    result = await db.execute(query)
    return result.scalars().all()

@router.get("/{caja_id}", response_model=CajaDetalleResponse)
async def get_detalle_caja(
    caja_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: Usuario = Depends(get_current_user)
):
    query = select(Caja).where(
        and_(
            Caja.id == caja_id,
            Caja.sucursal_id == current_user.sucursal_id
        )
    ).options(selectinload(Caja.movimientos))
    
    result = await db.execute(query)
    caja = result.scalar_one_or_none()
    if not caja:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Caja no encontrada."
        )
    return caja
