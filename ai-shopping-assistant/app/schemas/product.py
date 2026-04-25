from pydantic import BaseModel


class ProductOut(BaseModel):
    product_id: str
    name: str
    category: str
    brand: str
    price: float
    mrp: float
    discount_percent: int
    rating: float
    review_count: int
    stock_quantity: int
    attributes: dict
    description: str
    keywords: list[str]
    delivery_time_days: int
    emi_available: bool
    return_policy_days: int

    model_config = {"from_attributes": True}


class ProductRecommendation(BaseModel):
    product_id: str
    name: str
    brand: str
    category: str
    price: float
    discounted_price: float
    match_score: float
    reasoning: str
    attributes: dict
    emi_available: bool
    stock_quantity: int
    dynamic_discount_percent: float = 0.0
    price_tag: str = ""
    ab_variant: str = "control"
    rating: float = 0.0
    delivery_time_days: int = 0
    return_policy_days: int = 0
    image_match_score: float | None = None


class ProductCompareRequest(BaseModel):
    product_ids: list[str]


class ProductCompareResponse(BaseModel):
    summary: str
    compared_products: list[ProductOut]
