import uuid
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import Optional
from app.core.database import get_db
from app.core.security import get_current_user, require_role
from app.models.order import Order, OrderItem, OrderStatus, OrderType
from app.models.inventory import InventoryItem
from app.models.stock_log import StockLog
from app.models.user import User
from app.schemas.order import OrderCreate, OrderRead, OrderStatusUpdate

router = APIRouter(prefix="/api/orders", tags=["Orders"])


def _generate_ref() -> str:
    return f"ORD-{uuid.uuid4().hex[:8].upper()}"


@router.get("", response_model=list[OrderRead])
def list_orders(
    order_type: Optional[OrderType] = None,
    status: Optional[OrderStatus] = None,
    skip: int = 0,
    limit: int = Query(50, le=200),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    q = db.query(Order)
    if order_type:
        q = q.filter(Order.order_type == order_type)
    if status:
        q = q.filter(Order.status == status)
    return q.order_by(Order.created_at.desc()).offset(skip).limit(limit).all()


@router.post("", response_model=OrderRead, status_code=201)
def create_order(
    payload: OrderCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Create a new inbound or outbound order.
    
    For outbound orders, stock is reserved immediately (status=pending).
    Stock is deducted only when the order is marked 'completed'.
    """
    # Validate all items exist
    total = 0.0
    for oi in payload.items:
        item = db.query(InventoryItem).filter(InventoryItem.id == oi.item_id).first()
        if not item:
            raise HTTPException(status_code=404, detail=f"Item {oi.item_id} not found")
        if payload.order_type == OrderType.outbound and item.quantity < oi.quantity:
            raise HTTPException(
                status_code=400,
                detail=f"Insufficient stock for item '{item.name}' (available: {item.quantity})"
            )
        total += oi.quantity * oi.unit_price

    order = Order(
        reference_number=_generate_ref(),
        order_type=payload.order_type,
        supplier_or_customer=payload.supplier_or_customer,
        notes=payload.notes,
        total_value=total,
        created_by=current_user.id,
    )
    db.add(order)
    db.flush()  # get order.id without committing

    for oi in payload.items:
        db.add(OrderItem(
            order_id=order.id,
            item_id=oi.item_id,
            quantity=oi.quantity,
            unit_price=oi.unit_price,
        ))

    db.commit()
    db.refresh(order)
    return order


@router.get("/{order_id}", response_model=OrderRead)
def get_order(order_id: int, db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    order = db.query(Order).filter(Order.id == order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    return order


@router.patch("/{order_id}/status", response_model=OrderRead)
def update_order_status(
    order_id: int,
    payload: OrderStatusUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("admin", "manager")),
):
    """Update order status. Completing an order triggers stock movement."""
    order = db.query(Order).filter(Order.id == order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    if order.status == OrderStatus.completed:
        raise HTTPException(status_code=400, detail="Completed orders cannot be changed")

    # Apply stock changes when order is completed
    if payload.status == OrderStatus.completed and order.status != OrderStatus.completed:
        for oi in order.items:
            item = db.query(InventoryItem).filter(InventoryItem.id == oi.item_id).first()
            qty_before = item.quantity

            if order.order_type == OrderType.inbound:
                item.quantity += oi.quantity
            else:  # outbound
                if item.quantity < oi.quantity:
                    raise HTTPException(
                        status_code=400,
                        detail=f"Insufficient stock for '{item.name}' during completion"
                    )
                item.quantity -= oi.quantity

            db.add(StockLog(
                item_id=item.id,
                change_amount=oi.quantity if order.order_type == OrderType.inbound else -oi.quantity,
                quantity_before=qty_before,
                quantity_after=item.quantity,
                reason=f"Order {order.reference_number} completed",
                changed_by=current_user.id,
            ))

    order.status = payload.status
    db.commit()
    db.refresh(order)
    return order


@router.delete("/{order_id}", status_code=204)
def cancel_order(
    order_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_role("admin")),
):
    order = db.query(Order).filter(Order.id == order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    if order.status == OrderStatus.completed:
        raise HTTPException(status_code=400, detail="Cannot delete a completed order")
    db.delete(order)
    db.commit()
