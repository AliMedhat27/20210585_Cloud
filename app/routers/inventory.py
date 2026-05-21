from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Query
from sqlalchemy.orm import Session
from sqlalchemy import or_
from typing import Optional
from app.core.database import get_db
from app.core.security import get_current_user, require_role
from app.models.inventory import InventoryItem
from app.models.stock_log import StockLog
from app.models.user import User
from app.schemas.inventory import (
    InventoryItemCreate, InventoryItemUpdate, InventoryItemRead, StockAdjustment
)
from app.services.s3_service import upload_file_to_s3

router = APIRouter(prefix="/api/inventory", tags=["Inventory"])


@router.get("", response_model=list[InventoryItemRead])
def list_items(
    search: Optional[str] = Query(None, description="Search by name, SKU, or category"),
    category: Optional[str] = Query(None),
    low_stock_only: bool = Query(False),
    skip: int = 0,
    limit: int = Query(50, le=200),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    """List all inventory items with optional filters."""
    q = db.query(InventoryItem)
    if search:
        q = q.filter(
            or_(
                InventoryItem.name.ilike(f"%{search}%"),
                InventoryItem.sku.ilike(f"%{search}%"),
                InventoryItem.category.ilike(f"%{search}%"),
            )
        )
    if category:
        q = q.filter(InventoryItem.category == category)
    if low_stock_only:
        q = q.filter(InventoryItem.quantity <= InventoryItem.low_stock_threshold)

    items = q.offset(skip).limit(limit).all()
    return [InventoryItemRead.from_orm_with_flag(i) for i in items]


@router.post("", response_model=InventoryItemRead, status_code=201)
def create_item(
    payload: InventoryItemCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_role("admin", "manager")),
):
    """Create a new inventory item. Requires manager or admin role."""
    if db.query(InventoryItem).filter(InventoryItem.sku == payload.sku).first():
        raise HTTPException(status_code=400, detail="SKU already exists")
    item = InventoryItem(**payload.model_dump())
    db.add(item)
    db.commit()
    db.refresh(item)
    return InventoryItemRead.from_orm_with_flag(item)


@router.get("/{item_id}", response_model=InventoryItemRead)
def get_item(item_id: int, db: Session = Depends(get_db), _: User = Depends(get_current_user)):
    item = db.query(InventoryItem).filter(InventoryItem.id == item_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Item not found")
    return InventoryItemRead.from_orm_with_flag(item)


@router.put("/{item_id}", response_model=InventoryItemRead)
def update_item(
    item_id: int,
    payload: InventoryItemUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(require_role("admin", "manager")),
):
    item = db.query(InventoryItem).filter(InventoryItem.id == item_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Item not found")
    for field, value in payload.model_dump(exclude_none=True).items():
        setattr(item, field, value)
    db.commit()
    db.refresh(item)
    return InventoryItemRead.from_orm_with_flag(item)


@router.delete("/{item_id}", status_code=204)
def delete_item(
    item_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_role("admin")),
):
    item = db.query(InventoryItem).filter(InventoryItem.id == item_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Item not found")
    db.delete(item)
    db.commit()


@router.post("/{item_id}/adjust-stock", response_model=InventoryItemRead)
def adjust_stock(
    item_id: int,
    payload: StockAdjustment,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("admin", "manager")),
):
    """Manually adjust stock quantity and log the change."""
    item = db.query(InventoryItem).filter(InventoryItem.id == item_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Item not found")

    new_qty = item.quantity + payload.change_amount
    if new_qty < 0:
        raise HTTPException(status_code=400, detail="Insufficient stock for this adjustment")

    log = StockLog(
        item_id=item_id,
        change_amount=payload.change_amount,
        quantity_before=item.quantity,
        quantity_after=new_qty,
        reason=payload.reason,
        changed_by=current_user.id,
    )
    item.quantity = new_qty
    db.add(log)
    db.commit()
    db.refresh(item)
    return InventoryItemRead.from_orm_with_flag(item)


@router.post("/{item_id}/upload-image", response_model=InventoryItemRead)
async def upload_image(
    item_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    _: User = Depends(require_role("admin", "manager")),
):
    """Upload an item image to S3 and save the URL."""
    item = db.query(InventoryItem).filter(InventoryItem.id == item_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Item not found")

    if file.content_type not in ("image/jpeg", "image/png", "image/webp"):
        raise HTTPException(status_code=400, detail="Only JPEG/PNG/WEBP images allowed")

    contents = await file.read()
    s3_url = upload_file_to_s3(contents, file.filename, file.content_type, f"items/{item_id}")
    item.image_url = s3_url
    db.commit()
    db.refresh(item)
    return InventoryItemRead.from_orm_with_flag(item)


@router.get("/{item_id}/stock-log")
def get_stock_log(
    item_id: int,
    limit: int = Query(50, le=200),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    """Return the audit log for a specific item's stock changes."""
    item = db.query(InventoryItem).filter(InventoryItem.id == item_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Item not found")
    logs = (
        db.query(StockLog)
        .filter(StockLog.item_id == item_id)
        .order_by(StockLog.created_at.desc())
        .limit(limit)
        .all()
    )
    return logs
