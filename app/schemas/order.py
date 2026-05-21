from pydantic import BaseModel, field_validator
from typing import Optional, List
from datetime import datetime
from app.models.order import OrderType, OrderStatus


class OrderItemCreate(BaseModel):
    item_id: int
    quantity: int
    unit_price: float

    @field_validator("quantity")
    @classmethod
    def qty_positive(cls, v: int) -> int:
        if v <= 0:
            raise ValueError("Quantity must be positive")
        return v


class OrderCreate(BaseModel):
    order_type: OrderType
    supplier_or_customer: Optional[str] = None
    notes: Optional[str] = None
    items: List[OrderItemCreate]


class OrderStatusUpdate(BaseModel):
    status: OrderStatus


class OrderItemRead(BaseModel):
    id: int
    item_id: int
    quantity: int
    unit_price: float

    model_config = {"from_attributes": True}


class OrderRead(BaseModel):
    id: int
    reference_number: str
    order_type: OrderType
    status: OrderStatus
    supplier_or_customer: Optional[str]
    notes: Optional[str]
    total_value: float
    created_by: Optional[int]
    created_at: datetime
    updated_at: Optional[datetime]
    items: List[OrderItemRead] = []

    model_config = {"from_attributes": True}
