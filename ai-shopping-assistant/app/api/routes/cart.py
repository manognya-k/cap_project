from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps.auth import get_current_customer
from app.db.models.customer import Customer
from app.db.session import get_db_session
from app.schemas.cart import CartItemRequest, CartSummary
from app.services.bundle_service import bundle_service
from app.services.cart_service import cart_service
from app.services.catalog_service import catalog_service
from app.services.pricing_service import pricing_service
from app.services.redis_service import redis_service

router = APIRouter(prefix="/cart", tags=["cart"])


@router.get("", response_model=CartSummary)
async def get_cart(
    customer: Customer = Depends(get_current_customer),
    session: AsyncSession = Depends(get_db_session),
) -> CartSummary:
    return await cart_service.get_cart_summary(session, customer.customer_id)


@router.post("/items", response_model=CartSummary)
async def add_cart_item(
    payload: CartItemRequest,
    customer: Customer = Depends(get_current_customer),
    session: AsyncSession = Depends(get_db_session),
) -> CartSummary:
    return await cart_service.add_to_cart(session, customer.customer_id, payload.product_id, payload.quantity)


@router.delete("/items/{cart_item_id}", response_model=CartSummary)
async def remove_cart_item(
    cart_item_id: int,
    customer: Customer = Depends(get_current_customer),
    session: AsyncSession = Depends(get_db_session),
) -> CartSummary:
    return await cart_service.remove_from_cart(session, customer.customer_id, cart_item_id)


@router.get("/optimize")
async def optimize_cart(
    budget: float | None = None,
    customer: Customer = Depends(get_current_customer),
    session: AsyncSession = Depends(get_db_session),
) -> dict:
    cart = await cart_service.get_cart_summary(session, customer.customer_id)
    products = await catalog_service.list_products(session=session, limit=100)
    catalog = [
        {
            **catalog_service.serialize_product(product),
            "match_score": 0.7,
            "reasoning": "Bundle candidate based on cart affinity.",
        }
        for product in products
    ]
    priced_catalog = pricing_service.apply_dynamic_pricing(catalog, intent={})
    cart_items = [item.model_dump() for item in cart.items]
    bundles = bundle_service.get_bundle_suggestions(cart_items, priced_catalog)
    optimization = bundle_service.optimize_cart(cart_items, budget=budget)
    return {
        "cart": cart.model_dump(),
        "bundles": bundles,
        "optimization": optimization,
    }


@router.get("/recovery")
async def abandoned_cart_recovery(
    customer: Customer = Depends(get_current_customer),
    session: AsyncSession = Depends(get_db_session),
) -> dict:
    cart = await cart_service.get_cart_summary(session, customer.customer_id)
    try:
        abandoned = await redis_service.is_cart_abandoned(customer.customer_id)
    except Exception:
        abandoned = False
    discount = 10 if cart.total_amount > 5000 else 5
    return {
        "customer_id": customer.customer_id,
        "abandoned": abandoned and cart.total_items > 0,
        "recovery_discount_pct": discount if cart.total_items > 0 else 0,
        "message": (
            f"Recovery offer ready: {discount}% off this cart."
            if abandoned and cart.total_items > 0
            else "Cart is active or empty; no recovery offer needed."
        ),
    }
