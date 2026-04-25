from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps.auth import get_current_customer
from app.db.models.customer import Customer
from app.db.session import get_db_session
from app.schemas.product import ProductCompareRequest, ProductCompareResponse, ProductOut
from app.schemas.product import ProductRecommendation
from app.services.catalog_service import catalog_service
from app.services.competitor_service import competitor_service
from app.services.pricing_service import pricing_service
from app.services.redis_service import redis_service

router = APIRouter(prefix="/products", tags=["products"])


def _diversify_catalog(products: list[dict], limit: int) -> list[dict]:
    if not products:
        return []

    grouped: dict[str, list[dict]] = {}
    for product in products:
        top_level = product.get("category", "").split(" > ")[0]
        grouped.setdefault(top_level, []).append(product)

    ordered_categories = sorted(grouped.keys(), key=lambda key: (-len(grouped[key]), key))
    diversified: list[dict] = []
    index = 0
    while len(diversified) < limit:
        added_in_round = False
        for category in ordered_categories:
            bucket = grouped[category]
            if index < len(bucket):
                diversified.append(bucket[index])
                added_in_round = True
                if len(diversified) == limit:
                    break
        if not added_in_round:
            break
        index += 1

    return diversified[:limit]


@router.get("", response_model=list[ProductOut])
async def list_products(
    q: str | None = Query(default=None),
    category: str | None = Query(default=None),
    brand: str | None = Query(default=None),
    budget: float | None = Query(default=None),
    limit: int = Query(default=12, ge=1, le=50),
    session: AsyncSession = Depends(get_db_session),
    _: Customer = Depends(get_current_customer),
) -> list[ProductOut]:
    products = await catalog_service.list_products(
        session=session,
        query=q,
        category=category,
        brand=brand,
        budget=budget,
        limit=limit,
    )
    return [ProductOut.model_validate(product) for product in products]


@router.get("/priced", response_model=list[ProductRecommendation])
async def list_priced_products(
    q: str | None = Query(default=None),
    category: str | None = Query(default=None),
    brand: str | None = Query(default=None),
    budget: float | None = Query(default=None),
    limit: int = Query(default=12, ge=1, le=50),
    customer: Customer = Depends(get_current_customer),
    session: AsyncSession = Depends(get_db_session),
) -> list[ProductRecommendation]:
    fetch_limit = max(limit * 3, 24) if not any([q, category, brand, budget]) else limit
    products = await catalog_service.list_products(
        session=session,
        query=q,
        category=category,
        brand=brand,
        budget=budget,
        limit=fetch_limit,
    )
    catalog = [catalog_service.serialize_product(product) for product in products]
    if not any([q, category, brand, budget]):
        catalog = _diversify_catalog(catalog, limit)
    else:
        catalog = catalog[:limit]
    try:
        demand_data = await redis_service.get_demand_data([product["product_id"] for product in catalog])
    except Exception:
        demand_data = pricing_service.get_demand_snapshot()
    priced = pricing_service.apply_dynamic_pricing(
        products=[
            {
                **product,
                "match_score": 0.72,
                "reasoning": "Dynamic price reflects inventory, demand, and current promotion rules.",
            }
            for product in catalog
        ],
        intent={"category": category, "urgency": "normal"},
        demand_data=demand_data,
    )
    for product in priced:
        pricing_service.record_view(product["product_id"])
    return [ProductRecommendation(**product) for product in priced]


@router.get("/{product_id}", response_model=ProductOut)
async def get_product(
    product_id: str,
    session: AsyncSession = Depends(get_db_session),
    _: Customer = Depends(get_current_customer),
) -> ProductOut:
    product = await catalog_service.get_product(session, product_id)
    if product is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")
    return ProductOut.model_validate(product)


@router.post("/compare", response_model=ProductCompareResponse)
async def compare_products(
    payload: ProductCompareRequest,
    session: AsyncSession = Depends(get_db_session),
    _: Customer = Depends(get_current_customer),
) -> ProductCompareResponse:
    products = await catalog_service.get_products_by_ids(session, payload.product_ids)
    if len(products) < 2:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Select at least two products to compare")

    serialized = [catalog_service.serialize_product(product) for product in products]
    priced = pricing_service.apply_dynamic_pricing(
        products=[{**product, "match_score": 0.75, "reasoning": "Compared on value, stock, delivery, and policies."} for product in serialized],
        intent={},
    )
    enriched = await competitor_service.compare_prices(priced)
    best_value = min(enriched, key=lambda product: product["discounted_price"])
    best_rating = max(enriched, key=lambda product: product.get("rating", 0))
    fastest = min(enriched, key=lambda product: product.get("delivery_time_days", 99))
    cheapest_market = next((product for product in enriched if product.get("we_are_cheapest")), None)
    summary = (
        f"Best value: {best_value['name']} at Rs. {best_value['discounted_price']}. "
        f"Highest rated: {best_rating['name']} ({best_rating.get('rating', 0)} stars). "
        f"Fastest delivery: {fastest['name']} in {fastest.get('delivery_time_days', 0)} days. "
        f"{'We are cheapest for ' + cheapest_market['name'] + '.' if cheapest_market else 'A competitor currently has the lowest simulated market price on at least one item.'}"
    )
    return ProductCompareResponse(summary=summary, compared_products=[ProductOut.model_validate(product) for product in products])
