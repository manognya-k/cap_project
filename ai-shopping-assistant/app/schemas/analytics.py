from typing import Any
from pydantic import BaseModel, Field


class IntentCount(BaseModel):
    intent: str
    count: int


class DailyVolume(BaseModel):
    date: str
    queries: int


class TopProduct(BaseModel):
    product_id: str
    appearances: int


class ConversionFunnel(BaseModel):
    view: int = 0
    add_to_cart: int = 0
    purchase: int = 0
    conversion_rate_pct: float = 0.0


class InventorySummary(BaseModel):
    total_products: int
    low_stock_products: int
    out_of_stock_products: int
    healthy_stock_products: int


class CartStats(BaseModel):
    total_cart_items: int
    active_carts: int
    avg_items_per_cart: float


class DashboardSnapshot(BaseModel):
    intent_distribution: list[IntentCount] = Field(default_factory=list)
    daily_query_volume: list[DailyVolume] = Field(default_factory=list)
    top_searched_products: list[TopProduct] = Field(default_factory=list)
    conversion_funnel: ConversionFunnel = Field(default_factory=ConversionFunnel)
    inventory: InventorySummary
    cart: CartStats


class ABVariantResult(BaseModel):
    impressions: int = 0
    conversions: int = 0
    revenue: float = 0.0
    conversion_rate: float = 0.0
    lift_vs_control: float = 0.0


class ABExperimentResult(BaseModel):
    experiment: str
    variants: dict[str, ABVariantResult]


class CompetitorPrice(BaseModel):
    product_id: str
    product_name: str
    competitor: str
    price: float
    currency: str = "INR"
    url: str


class InventoryForecast(BaseModel):
    product_id: str
    product_name: str
    current_stock: int
    avg_daily_demand: float
    reorder_point: int
    days_of_stock_remaining: float
    stockout_risk: str
    reorder_recommended: bool
    suggested_reorder_qty: int
