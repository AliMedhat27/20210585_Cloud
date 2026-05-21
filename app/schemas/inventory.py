from pydantic import BaseModel, field_validator
from typing import Optional
from datetime import datetime


class InventoryItemCreate(BaseModel):
    sku: str
    name: str
    description: Optional[str] = None
    category: Optional[str] = None
    quantity: int = 0
    unit_price: float
    warehouse_location: Optional[str] = None
    low_stock_threshold: int = 10

    @field_validator("unit_price")
    @classmethod
    def price_positive(cls, v: float) -> float:
        if v < 0:
            raise ValueError("Unit price must be non-negative")
        return v

    @field_validator("quantity")
    @classmethod
    def quantity_non_negative(cls, v: int) -> int:
        if v < 0:
            raise ValueError("Quantity must be non-negative")
        return v


class InventoryItemUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    category: Optional[str] = None
    unit_price: Optional[float] = None
    warehouse_location: Optional[str] = None
    low_stock_threshold: Optional[int] = None


class StockAdjustment(BaseModel):
    change_amount: int   # positive to add, negative to subtract
    reason: Optional[str] = None


class InventoryItemRead(BaseModel):
    id: int
    sku: str
    name: str
    description: Optional[str]
    category: Optional[str]
    quantity: int
    unit_price: float
    warehouse_location: Optional[str]
    image_url: Optional[str]
    low_stock_threshold: int
    is_low_stock: bool = False
    created_at: datetime
    updated_at: Optional[datetime]

    model_config = {"from_attributes": True}

    @classmethod
    def from_orm_with_flag(cls, item):
        obj = cls.model_validate(item)
        obj.is_low_stock = item.quantity <= item.low_stock_threshold
        return obj
