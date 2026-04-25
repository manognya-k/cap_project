"""Analytics & advanced feature endpoints (Phase 5)."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps.auth import get_current_customer
from app.db.models.customer import Customer
from app.db.session import get_db_session
from app.schemas.analytics import (
    ABExperimentResult,
    CompetitorPrice,
    DashboardSnapshot,
    InventoryForecast,
)
from app.services.ab_testing_service import ab_testing_service
from app.services.analytics_service import analytics_service
from app.services.behavior_service import behavior_service
from app.services.catalog_service import catalog_service
from app.services.competitor_service import competitor_service
from app.services.image_search_service import image_search_service
from app.services.inventory_service import inventory_service
from app.services.pricing_service import pricing_service

router = APIRouter(prefix="/analytics", tags=["analytics"])

_MAX_IMAGE_BYTES = 10 * 1024 * 1024  # 10 MB


# ------------------------------------------------------------------ #
# Dashboard
# ------------------------------------------------------------------ #

@router.get("/dashboard", response_model=DashboardSnapshot)
async def get_dashboard(
    session: AsyncSession = Depends(get_db_session),
    _: Customer = Depends(get_current_customer),
) -> DashboardSnapshot:
    snapshot = await analytics_service.get_dashboard_snapshot(session)
    return DashboardSnapshot(
        intent_distribution=snapshot["intent_distribution"],
        daily_query_volume=snapshot["daily_query_volume"],
        top_searched_products=snapshot["top_searched_products"],
        conversion_funnel=snapshot["conversion_funnel"],
        inventory=snapshot["inventory"],
        cart=snapshot["cart"],
    )


# ------------------------------------------------------------------ #
# A/B testing
# ------------------------------------------------------------------ #

@router.get("/ab/{experiment}", response_model=ABExperimentResult)
async def get_ab_results(
    experiment: str,
    _: Customer = Depends(get_current_customer),
) -> ABExperimentResult:
    result = await ab_testing_service.get_experiment_results(experiment)
    return ABExperimentResult(**result)


@router.get("/ab")
async def list_experiments(_: Customer = Depends(get_current_customer)) -> list[str]:
    return await ab_testing_service.list_experiments()


@router.get("/personalization")
async def get_personalization_summary(
    customer: Customer = Depends(get_current_customer),
) -> dict[str, Any]:
    return await behavior_service.get_interaction_summary(customer.customer_id)


# ------------------------------------------------------------------ #
# Competitor prices
# ------------------------------------------------------------------ #

@router.get("/competitor/{product_id}", response_model=list[CompetitorPrice])
async def get_competitor_prices(
    product_id: str,
    session: AsyncSession = Depends(get_db_session),
    _: Customer = Depends(get_current_customer),
) -> list[CompetitorPrice]:
    product = await catalog_service.get_product(session, product_id)
    if product is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found")
    prices = await competitor_service.fetch_prices(catalog_service.serialize_product(product))
    return [CompetitorPrice(**p) for p in prices]


# ------------------------------------------------------------------ #
# Inventory forecasting
# ------------------------------------------------------------------ #

@router.get("/inventory/forecast", response_model=list[InventoryForecast])
async def get_inventory_forecast(
    limit: int = Query(default=10, ge=1, le=50),
    session: AsyncSession = Depends(get_db_session),
    _: Customer = Depends(get_current_customer),
) -> list[InventoryForecast]:
    products = await catalog_service.list_products(session, limit=limit)
    forecasts = [
        inventory_service.forecast_demand(catalog_service.serialize_product(p))
        for p in products
    ]
    return [InventoryForecast(**f) for f in forecasts]


@router.get("/inventory/alerts")
async def get_inventory_alerts(
    threshold_days: int = Query(default=7, ge=1, le=30),
    session: AsyncSession = Depends(get_db_session),
    _: Customer = Depends(get_current_customer),
) -> list[dict]:
    products = await catalog_service.list_products(session, limit=100)
    serialized = [catalog_service.serialize_product(p) for p in products]
    return inventory_service.get_low_stock_alerts(serialized, threshold_days=threshold_days)


# ------------------------------------------------------------------ #
# Image search
# ------------------------------------------------------------------ #

@router.post("/image-search")
async def image_search(
    file: UploadFile = File(..., description="Product image to find similar items"),
    top_k: int = Query(default=6, ge=1, le=20),
    session: AsyncSession = Depends(get_db_session),
    _: Customer = Depends(get_current_customer),
) -> dict[str, Any]:
    image_bytes = await file.read()
    if len(image_bytes) > _MAX_IMAGE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="Image exceeds 10 MB limit.",
        )

    products = await catalog_service.list_products(session, limit=100)
    catalog = [catalog_service.serialize_product(p) for p in products]

    features = image_search_service.extract_image_features(image_bytes)
    matches = image_search_service.search_by_image(image_bytes, catalog, top_k=top_k)
    matches = pricing_service.apply_dynamic_pricing(
        products=[
            {
                **match,
                "match_score": min(float(match.get("image_match_score", 0)) / 5, 0.98),
                "reasoning": "Visual similarity based on image colour, category, and catalog metadata.",
            }
            for match in matches
        ],
        intent={},
    )

    return {
        "image_features": features,
        "matches": matches,
        "total_results": len(matches),
    }
