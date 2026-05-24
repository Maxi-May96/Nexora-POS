from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, desc
from sqlalchemy.orm import selectinload
from datetime import datetime
from typing import List, Optional

from app.core.database import get_db
from app.api.deps import get_current_user
from app.models.models import Venta, VentaDetalle, Producto, Usuario, Caja, Cliente
from app.schemas.schemas import VentaCreate, VentaResponse
from app.services.websocket import socket_manager

router = APIRouter()

@router.post("/", response_model=VentaResponse, status_code=status.HTTP_201_CREATED)
async def create_venta(
    venta_in: VentaCreate,
    db: AsyncSession = Depends(get_db),
    current_user: Usuario = Depends(get_current_user)
):
    # 1. Verificar si el usuario tiene una caja abierta
    caja_query = select(Caja).where(
        and_(
            Caja.usuario_id == current_user.id,
            Caja.sucursal_id == current_user.sucursal_id,
            Caja.estado == "Abierta"
        )
    )
    caja_result = await db.execute(caja_query)
    caja = caja_result.scalar_one_or_none()
    
    if not caja:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Debes tener una caja abierta para poder registrar ventas."
        )

    # 2. Inicializar total
    total_venta = 0.0
    detalles_db = []
    alertas_stock = []

    # 3. Procesar detalles
    for det in venta_in.detalles:
        prod_query = select(Producto).where(
            and_(
                Producto.id == det.producto_id,
                Producto.sucursal_id == current_user.sucursal_id,
                Producto.estado == "Activo"
            )
        )
        prod_res = await db.execute(prod_query)
        producto = prod_res.scalar_one_or_none()
        
        if not producto:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"El producto con ID {det.producto_id} no existe o no pertenece a esta sucursal."
            )
            
        if producto.stock < det.cantidad:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Stock insuficiente para el producto '{producto.nombre}'. Stock disponible: {producto.stock}"
            )
            
        # Calcular subtotal
        subtotal = det.cantidad * producto.precio_venta
        total_venta += subtotal
        
        # Descontar stock
        producto.stock -= det.cantidad
        
        # Guardar en base de datos temporalmente
        detalle = VentaDetalle(
            producto_id=producto.id,
            cantidad=det.cantidad,
            precio_unitario=producto.precio_venta,
            subtotal=subtotal
        )
        detalles_db.append(detalle)
        
        # Verificar si se dispara alerta de stock
        if producto.stock <= producto.stock_minimo:
            alertas_stock.append({
                "producto_id": producto.id,
                "nombre": producto.nombre,
                "stock_actual": producto.stock,
                "stock_minimo": producto.stock_minimo
            })

    # 4. Validar cliente y crédito/fidelización si aplica
    cliente = None
    if venta_in.cliente_id:
        client_query = select(Cliente).where(
            and_(
                Cliente.id == venta_in.cliente_id,
                Cliente.comercio_id == current_user.comercio_id
            )
        )
        client_res = await db.execute(client_query)
        cliente = client_res.scalar_one_or_none()
        if not cliente:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="El cliente especificado no existe para este comercio."
            )
            
        # Fidelización: 1 punto por cada $100 gastados
        puntos_ganados = int(total_venta / 100)
        cliente.puntos += puntos_ganados

    # 5. Crear objeto Venta
    nueva_venta = Venta(
        usuario_id=current_user.id,
        cliente_id=cliente.id if cliente else None,
        sucursal_id=current_user.sucursal_id,
        caja_id=caja.id,
        total=total_venta,
        metodo_pago=venta_in.metodo_pago,
        pagado_con=venta_in.pagado_con,
        vuelto=venta_in.vuelto,
        fecha=datetime.utcnow()
    )
    
    # Asignar los detalles de venta
    for d in detalles_db:
        nueva_venta.detalles.append(d)
        
    db.add(nueva_venta)
    await db.commit()
    await db.refresh(nueva_venta)

    # 6. Notificaciones en tiempo real vía WebSockets
    # Notificar venta y posibles alertas de stock
    try:
        await socket_manager.broadcast({
            "type": "NEW_SALE",
            "venta_id": nueva_venta.id,
            "total": total_venta,
            "caja_id": caja.id,
            "vendedor": current_user.nombre,
            "fecha": nueva_venta.fecha.isoformat()
        })
        
        for alerta in alertas_stock:
            await socket_manager.broadcast({
                "type": "STOCK_ALERT",
                "producto_id": alerta["producto_id"],
                "nombre": alerta["nombre"],
                "stock_actual": alerta["stock_actual"],
                "stock_minimo": alerta["stock_minimo"]
            })
    except Exception:
        # No bloquear la transacción por fallos en los websockets
        pass

    # Recargar venta para la respuesta
    query = select(Venta).where(Venta.id == nueva_venta.id).options(
        selectinload(Venta.detalles).selectinload(VentaDetalle.producto)
    )
    res = await db.execute(query)
    venta_db = res.scalar_one()

    # Formatear la respuesta con los nombres de productos
    for det_res in venta_db.detalles:
        det_res.producto_nombre = det_res.producto.nombre

    return venta_db

@router.get("/", response_model=List[VentaResponse])
async def list_ventas(
    db: AsyncSession = Depends(get_db),
    current_user: Usuario = Depends(get_current_user)
):
    query = select(Venta).where(Venta.sucursal_id == current_user.sucursal_id).options(
        selectinload(Venta.detalles).selectinload(VentaDetalle.producto)
    ).order_by(desc(Venta.fecha))
    
    result = await db.execute(query)
    ventas = result.scalars().all()
    
    for v in ventas:
        for d in v.detalles:
            d.producto_nombre = d.producto.nombre
            
    return ventas

@router.get("/{venta_id}", response_model=VentaResponse)
async def get_venta(
    venta_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: Usuario = Depends(get_current_user)
):
    query = select(Venta).where(
        and_(
            Venta.id == venta_id,
            Venta.sucursal_id == current_user.sucursal_id
        )
    ).options(
        selectinload(Venta.detalles).selectinload(VentaDetalle.producto)
    )
    result = await db.execute(query)
    venta = result.scalar_one_or_none()
    
    if not venta:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Venta no encontrada."
        )
        
    for d in venta.detalles:
        d.producto_nombre = d.producto.nombre
        
    return venta
