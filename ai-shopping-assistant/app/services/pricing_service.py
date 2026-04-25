from __future__ import annotations

import asyncio
import hashlib
import math
import time
from datetime import datetime
from typing import Any

from app.core.config import settings


class PricingService:
    """Dynamic pricing engine with demand, inventory, time, and A/B variant awareness."""

    # --- public API ---

    def apply_dynamic_pricing(
        self,
        products: list[dict[str, Any]],
        intent: dict[str, Any],
        demand_data: dict[str, dict[str, int]] | None = None,
        ab_variant: str = "control",
    ) -> list[dict[str, Any]]:
        """Apply dynamic pricing to a list of products."""
        adjusted: list[dict[str, Any]] = []
        urgency = intent.get("urgency", "normal")
        hour = datetime.now().hour

        for product in products:
            extra = 0.0

            # inventory pressure
            extra += self._inventory_bonus(product["stock_quantity"])

            # demand-based adjustment
            if demand_data:
                product_demand = demand_data.get(product["product_id"], {})
                extra += self._demand_adjustment(product_demand)

            # urgency signal
            if urgency == "high":
                extra += 1.0

            # EMI + category combo
            if intent.get("category") and "laptop" in intent["category"].lower() and product.get("emi_available"):
                extra += 1.0

            # time-of-day surge (peak hours reduce discount)
            extra += self._time_of_day_factor(hour)

            # A/B variant multiplier
            extra *= self._ab_variant_multiplier(ab_variant)

            total_discount = min(
                product.get("discount_percent", 0) + extra,
                settings.max_dynamic_discount_percent,
            )
            floor_price = round(product["price"] * 0.82, 2)
            discounted_price = round(
                max(product["price"] * (1 - total_discount / 100), floor_price), 2
            )

            # surge label for UI
            price_tag = self._price_tag(
                stock=product["stock_quantity"],
                demand=demand_data.get(product["product_id"], {}) if demand_data else {},
                hour=hour,
            )

            payload = dict(product)
            payload["discounted_price"] = discounted_price
            payload["dynamic_discount_percent"] = round(total_discount, 1)
            payload["price_tag"] = price_tag
            payload["ab_variant"] = ab_variant
            adjusted.append(payload)

        return adjusted

    # --- demand helpers ---

    @staticmethod
    def _inventory_bonus(stock: int) -> float:
        if stock > 150:
            return 3.0
        if stock > 90:
            return 2.0
        if stock < 10:
            return -2.0  # low stock = less incentive to discount
        return 0.0

    @staticmethod
    def _demand_adjustment(demand: dict[str, int]) -> float:
        """Positive demand reduces discount (surge); zero demand increases it."""
        views = demand.get("views", 0)
        purchases = demand.get("purchases", 0)
        score = views * 0.05 + purchases * 0.5
        # high demand: reduce extra by up to 2%; low demand: add up to 1%
        if score > 20:
            return -2.0
        if score > 10:
            return -1.0
        if score == 0:
            return 1.0
        return 0.0

    @staticmethod
    def _time_of_day_factor(hour: int) -> float:
        """Peak shopping hours (18-22 IST) reduce extra discount."""
        if 18 <= hour < 22:
            return -1.0
        if 0 <= hour < 6:
            return 1.0  # off-peak bump
        return 0.0

    @staticmethod
    def _ab_variant_multiplier(variant: str) -> float:
        multipliers = {
            "control": 1.0,
            "aggressive": 1.25,
            "conservative": 0.75,
            "flash_sale": 1.5,
        }
        return multipliers.get(variant, 1.0)

    @staticmethod
    def _price_tag(stock: int, demand: dict[str, int], hour: int) -> str:
        views = demand.get("views", 0)
        if stock < 10:
            return "🔥 Almost Gone"
        if views > 20 and 18 <= hour < 22:
            return "⚡ High Demand"
        if stock > 150:
            return "💰 Great Deal"
        return "✅ Available"

    # --- demand tracking (in-process cache; swap for Redis in prod) ---

    _demand_cache: dict[str, dict[str, int]] = {}

    def record_view(self, product_id: str) -> None:
        entry = self._demand_cache.setdefault(product_id, {"views": 0, "purchases": 0})
        entry["views"] += 1

    def record_purchase(self, product_id: str) -> None:
        entry = self._demand_cache.setdefault(product_id, {"views": 0, "purchases": 0})
        entry["purchases"] += 1

    def get_demand_snapshot(self) -> dict[str, dict[str, int]]:
        return dict(self._demand_cache)

    # --- flash sale helpers ---

    def is_flash_sale_active(self, product_id: str, window_minutes: int = 60) -> bool:
        """Deterministic pseudo-flash-sale: product is on sale if hash % window == 0."""
        bucket = int(time.time() // (window_minutes * 60))
        key = f"{product_id}:{bucket}"
        return int(hashlib.md5(key.encode()).hexdigest(), 16) % 10 == 0

    def compute_flash_price(self, product: dict[str, Any], extra_off_pct: float = 5.0) -> dict[str, Any]:
        flash_discount = min(
            product.get("discount_percent", 0) + extra_off_pct,
            settings.max_dynamic_discount_percent,
        )
        flash_price = round(max(product["price"] * (1 - flash_discount / 100), product["price"] * 0.82), 2)
        p = dict(product)
        p["discounted_price"] = flash_price
        p["dynamic_discount_percent"] = flash_discount
        p["price_tag"] = "⏳ Flash Sale"
        return p


pricing_service = PricingService()
