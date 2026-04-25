"""Real-time competitor price monitoring service.

In production this would scrape or call partner APIs.  Here we simulate
competitor prices with deterministic noise so the system is fully functional
without external dependencies.  Results are cached in MongoDB with a TTL
and exposed via the analytics API.
"""
from __future__ import annotations

import asyncio
import hashlib
import random
from datetime import datetime, timezone
from typing import Any

import httpx
from motor.motor_asyncio import AsyncIOMotorClient  # type: ignore[import]
from pymongo.errors import PyMongoError, ServerSelectionTimeoutError

from app.core.config import settings

_COMPETITORS = ["CompetitorA", "CompetitorB", "CompetitorC"]
_CACHE_TTL_SECONDS = 3600  # re-fetch after 1 h


class CompetitorService:
    def __init__(self) -> None:
        self._client = AsyncIOMotorClient(settings.mongo_url, serverSelectionTimeoutMS=1000)
        self._db = self._client[settings.mongo_db]
        self._col = self._db["competitor_prices"]
        # ensure TTL index
        try:
            asyncio.create_task(self._ensure_index())
        except RuntimeError:
            pass

    async def _ensure_index(self) -> None:
        try:
            await self._col.create_index("fetched_at", expireAfterSeconds=_CACHE_TTL_SECONDS)
        except (PyMongoError, ServerSelectionTimeoutError):
            return

    # ------------------------------------------------------------------ #
    # Price fetch (simulated)
    # ------------------------------------------------------------------ #

    async def fetch_prices(self, product: dict[str, Any]) -> list[dict[str, Any]]:
        """Return simulated competitor prices for a product."""
        prices = []
        for competitor in _COMPETITORS:
            sim_price = self._simulate_price(product["product_id"], product["price"], competitor)
            prices.append(
                {
                    "product_id": product["product_id"],
                    "product_name": product.get("name", ""),
                    "competitor": competitor,
                    "price": sim_price,
                    "currency": "INR",
                    "url": f"https://{competitor.lower()}.example.com/product/{product['product_id']}",
                    "fetched_at": datetime.now(timezone.utc),
                }
            )
        # persist to MongoDB
        if prices:
            try:
                await self._col.insert_many(prices)
            except (PyMongoError, ServerSelectionTimeoutError):
                pass
        return prices

    @staticmethod
    def _simulate_price(product_id: str, our_price: float, competitor: str) -> float:
        """Deterministic price simulation using a hash of product + competitor."""
        seed = int(hashlib.md5(f"{product_id}{competitor}".encode()).hexdigest()[:8], 16)
        rng = random.Random(seed)
        factor = rng.uniform(0.90, 1.15)  # ±15% around our price
        return round(our_price * factor, 2)

    # ------------------------------------------------------------------ #
    # Price comparison
    # ------------------------------------------------------------------ #

    async def compare_prices(self, products: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """
        For each product, attach competitor prices and a best_deal flag.
        """
        result = []
        for product in products:
            comp_prices = await self.fetch_prices(product)
            all_prices = [p["price"] for p in comp_prices]
            our_discounted = product.get("discounted_price") or product["price"]
            best_competitor_price = min(all_prices) if all_prices else our_discounted

            enriched = dict(product)
            enriched["competitor_prices"] = comp_prices
            enriched["best_competitor_price"] = best_competitor_price
            enriched["we_are_cheapest"] = our_discounted <= best_competitor_price
            enriched["price_advantage_pct"] = round(
                (best_competitor_price - our_discounted) / max(best_competitor_price, 1) * 100, 1
            )
            result.append(enriched)
        return result

    # ------------------------------------------------------------------ #
    # History / analytics
    # ------------------------------------------------------------------ #

    async def get_price_history(self, product_id: str, limit: int = 30) -> list[dict[str, Any]]:
        try:
            cursor = (
                self._col.find({"product_id": product_id}, {"_id": 0})
                .sort("fetched_at", -1)
                .limit(limit)
            )
            return await cursor.to_list(length=limit)
        except (PyMongoError, ServerSelectionTimeoutError):
            return []

    async def get_cheapest_competitor(self, product_id: str) -> dict[str, Any] | None:
        try:
            doc = await self._col.find_one(
                {"product_id": product_id}, sort=[("price", 1)]
            )
        except (PyMongoError, ServerSelectionTimeoutError):
            return None
        if doc:
            doc.pop("_id", None)
        return doc


competitor_service = CompetitorService()
