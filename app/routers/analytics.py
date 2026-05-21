from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import func, desc, case
from app.core.database import get_db
from app.core.security import get_current_user
from app.models.inventory import InventoryItem
from app.models.order import Order, OrderItem, OrderStatus, OrderType
from app.models.stock_log import StockLog
from app.models.user import User

router = APIRouter(prefix="/api/analytics", tags=["Analytics & Dashboard"])


@router.get("/summary")
def dashboard_summary(
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    """High-level KPIs for the main dashboard."""
    total_items = db.query(func.count(InventoryItem.id)).scalar()
    total_stock_value = db.query(
        func.sum(InventoryItem.quantity * InventoryItem.unit_price)
    ).scalar() or 0.0

    low_stock_items = db.query(InventoryItem).filter(
        InventoryItem.quantity <= InventoryItem.low_stock_threshold
    ).count()

    pending_orders = db.query(Order).filter(Order.status == OrderStatus.pending).count()
    completed_orders = db.query(Order).filter(Order.status == OrderStatus.completed).count()

    inbound_today = db.query(Order).filter(
        Order.order_type == OrderType.inbound,
        Order.status == OrderStatus.completed,
        func.date(Order.updated_at) == func.current_date(),
    ).count()

    outbound_today = db.query(Order).filter(
        Order.order_type == OrderType.outbound,
        Order.status == OrderStatus.completed,
        func.date(Order.updated_at) == func.current_date(),
    ).count()

    return {
        "total_items": total_items,
        "total_stock_value": round(total_stock_value, 2),
        "low_stock_alerts": low_stock_items,
        "pending_orders": pending_orders,
        "completed_orders": completed_orders,
        "inbound_shipments_today": inbound_today,
        "outbound_shipments_today": outbound_today,
    }


@router.get("/low-stock")
def low_stock_alerts(
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    """Return all items at or below their low-stock threshold."""
    items = db.query(InventoryItem).filter(
        InventoryItem.quantity <= InventoryItem.low_stock_threshold
    ).order_by(InventoryItem.quantity.asc()).all()
    return [
        {
            "id": i.id,
            "sku": i.sku,
            "name": i.name,
            "quantity": i.quantity,
            "low_stock_threshold": i.low_stock_threshold,
            "warehouse_location": i.warehouse_location,
        }
        for i in items
    ]


@router.get("/stock-movement")
def stock_movement(
    days: int = 7,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    """Aggregated daily stock-in / stock-out for the last N days."""
    rows = (
        db.query(
            func.date(StockLog.created_at).label("date"),
            func.sum(
                case((StockLog.change_amount > 0, StockLog.change_amount), else_=0)
            ).label("stock_in"),
            func.sum(
                case((StockLog.change_amount < 0, -StockLog.change_amount), else_=0)
            ).label("stock_out"),
        )
        .group_by(func.date(StockLog.created_at))
        .order_by(func.date(StockLog.created_at).desc())
        .limit(days)
        .all()
    )
    return [{"date": str(r.date), "stock_in": r.stock_in, "stock_out": r.stock_out} for r in rows]


@router.get("/top-items")
def top_items_by_movement(
    limit: int = 10,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    """Top N items by total units moved (completed orders)."""
    rows = (
        db.query(
            OrderItem.item_id,
            InventoryItem.name,
            InventoryItem.sku,
            func.sum(OrderItem.quantity).label("total_units"),
        )
        .join(InventoryItem, InventoryItem.id == OrderItem.item_id)
        .join(Order, Order.id == OrderItem.order_id)
        .filter(Order.status == OrderStatus.completed)
        .group_by(OrderItem.item_id, InventoryItem.name, InventoryItem.sku)
        .order_by(desc("total_units"))
        .limit(limit)
        .all()
    )
    return [
        {"item_id": r.item_id, "name": r.name, "sku": r.sku, "total_units_moved": r.total_units}
        for r in rows
    ]


@router.get("/category-distribution")
def category_distribution(
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    """Stock quantity grouped by category for chart visualisation."""
    rows = (
        db.query(
            InventoryItem.category,
            func.count(InventoryItem.id).label("item_count"),
            func.sum(InventoryItem.quantity).label("total_quantity"),
        )
        .group_by(InventoryItem.category)
        .all()
    )
    return [
        {"category": r.category or "Uncategorized", "item_count": r.item_count, "total_quantity": r.total_quantity}
        for r in rows
    ]
