from pydantic import BaseModel, Field


class CartItemRequest(BaseModel):
    product_id: str
    quantity: int = Field(default=1, ge=1, le=10)


class CartLine(BaseModel):
    cart_item_id: int
    product_id: str
    name: str
    category: str
    brand: str
    quantity: int
    unit_price: float
    subtotal: float
    stock_quantity: int
    rating: float


class CartSummary(BaseModel):
    customer_id: str
    items: list[CartLine]
    total_items: int
    total_amount: float
