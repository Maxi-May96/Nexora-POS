from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, func
from sqlalchemy.orm import selectinload
from datetime import datetime, time
from typing import List

from app.core.database import get_db
from app.api.deps import get_current_user
from app.models.models import Venta, VentaDetalle, Producto, Usuario
from app.schemas.schemas import DashboardMetrics

router = APIRouter()

@router.get("/metrics", response_model=DashboardMetrics)
async def get_dashboard_metrics(
    db: AsyncSession = Depends(get_db),
    current_user: Usuario = Depends(get_current_user)
):
    # Rango de fecha para el día de hoy
    hoy_inicio = datetime.combine(datetime.utcnow().date(), time.min)
    hoy_fin = datetime.combine(datetime.utcnow().date(), time.max)
    
    # Rango de fecha para el mes
    mes_inicio = datetime.utcnow().replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    
    # 1. Ventas del día (total)
    query_hoy = select(func.sum(Venta.total)).where(
        and_(
            Venta.sucursal_id == current_user.sucursal_id,
            Venta.fecha >= hoy_inicio,
            Venta.fecha <= hoy_fin
        )
    )
    res_hoy = await db.execute(query_hoy)
    ventas_hoy = res_hoy.scalar() or 0.0
    
    # 2. Ventas del mes (total)
    query_mes = select(func.sum(Venta.total)).where(
        and_(
            Venta.sucursal_id == current_user.sucursal_id,
            Venta.fecha >= mes_inicio
        )
    )
    res_mes = await db.execute(query_mes)
    ventas_mes = res_mes.scalar() or 0.0

    # 3. Ganancia neta (total_venta - total_costo) para las ventas del mes
    # Obtenemos todos los detalles de venta del mes
    query_detalles = select(VentaDetalle, Producto.precio_compra).join(Producto).join(Venta).where(
        and_(
            Venta.sucursal_id == current_user.sucursal_id,
            Venta.fecha >= mes_inicio
        )
    )
    res_detalles = await db.execute(query_detalles)
    detalles = res_detalles.all()
    
    costo_total = 0.0
    for det, precio_compra in detalles:
        costo_total += det.cantidad * precio_compra
    
    ganancia_neta = ventas_mes - costo_total

    # 4. Ticket promedio del mes
    query_ticket = select(func.count(Venta.id)).where(
        and_(
            Venta.sucursal_id == current_user.sucursal_id,
            Venta.fecha >= mes_inicio
        )
    )
    res_ticket = await db.execute(query_ticket)
    cantidad_ventas = res_ticket.scalar() or 0
    ticket_promedio = (ventas_mes / cantidad_ventas) if cantidad_ventas > 0 else 0.0

    # 5. Productos bajos en stock (stock <= stock_minimo)
    query_stock = select(Producto).where(
        and_(
            Producto.sucursal_id == current_user.sucursal_id,
            Producto.stock <= Producto.stock_minimo,
            Producto.estado == "Activo"
        )
    ).limit(5)
    res_stock = await db.execute(query_stock)
    bajo_stock = res_stock.scalars().all()
    bajo_stock_list = [
        {"id": p.id, "nombre": p.nombre, "stock": p.stock, "stock_minimo": p.stock_minimo}
        for p in bajo_stock
    ]

    # 6. Métodos de pago más populares del mes
    query_pagos = select(Venta.metodo_pago, func.count(Venta.id).label("count")).where(
        and_(
            Venta.sucursal_id == current_user.sucursal_id,
            Venta.fecha >= mes_inicio
        )
    ).group_by(Venta.metodo_pago)
    res_pagos = await db.execute(query_pagos)
    pagos_populares = [{"metodo": row[0], "cantidad": row[1]} for row in res_pagos.all()]

    # 7. Últimas ventas
    query_ultimas = select(Venta).where(
        Venta.sucursal_id == current_user.sucursal_id
    ).order_by(Venta.fecha.desc()).limit(5)
    res_ultimas = await db.execute(query_ultimas)
    ultimas = res_ultimas.scalars().all()
    ultimas_list = [
        {
            "id": v.id,
            "total": v.total,
            "metodo_pago": v.metodo_pago,
            "fecha": v.fecha.isoformat()
        } for v in ultimas
    ]

    return {
        "ventas_hoy": ventas_hoy,
        "ventas_mes": ventas_mes,
        "ganancia_neta": ganancia_neta,
        "ticket_promedio": ticket_promedio,
        "total_ventas_cantidad": cantidad_ventas,
        "productos_bajo_stock": bajo_stock_list,
        "metodos_pago_populares": pagos_populares,
        "ultimas_ventas": ultimas_list
    }
