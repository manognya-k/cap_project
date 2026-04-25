"""Advanced analytics service – aggregates data from MongoDB for the dashboard."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from motor.motor_asyncio import AsyncIOMotorClient  # type: ignore[import]
from pymongo.errors import PyMongoError, ServerSelectionTimeoutError
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.db.models.cart import CartItem
from app.db.models.product import Product


class AnalyticsService:
    def __init__(self) -> None:
        self._client = AsyncIOMotorClient(settings.mongo_url, serverSelectionTimeoutMS=1000)
        self._db = self._client[settings.mongo_db]

    # ------------------------------------------------------------------ #
    # Conversation / intent analytics
    # ------------------------------------------------------------------ #

    async def get_intent_distribution(self, days: int = 7) -> list[dict[str, Any]]:
        since = datetime.now(timezone.utc) - timedelta(days=days)
        pipeline = [
            {"$match": {"created_at": {"$gte": since}}},
            {"$group": {"_id": "$intent", "count": {"$sum": 1}}},
            {"$sort": {"count": -1}},
        ]
        try:
            rows = await self._db["conversation_logs"].aggregate(pipeline).to_list(length=20)
        except (PyMongoError, ServerSelectionTimeoutError):
            return []
        return [{"intent": r["_id"] or "unknown", "count": r["count"]} for r in rows]

    async def get_daily_query_volume(self, days: int = 14) -> list[dict[str, Any]]:
        since = datetime.now(timezone.utc) - timedelta(days=days)
        pipeline = [
            {"$match": {"created_at": {"$gte": since}}},
            {
                "$group": {
                    "_id": {
                        "$dateToString": {"format": "%Y-%m-%d", "date": "$created_at"}
                    },
                    "queries": {"$sum": 1},
                }
            },
            {"$sort": {"_id": 1}},
        ]
        try:
            rows = await self._db["conversation_logs"].aggregate(pipeline).to_list(length=days + 2)
        except (PyMongoError, ServerSelectionTimeoutError):
            return []
        return [{"date": r["_id"], "queries": r["queries"]} for r in rows]

    async def get_top_searched_products(self, days: int = 7, limit: int = 10) -> list[dict[str, Any]]:
        since = datetime.now(timezone.utc) - timedelta(days=days)
        pipeline = [
            {"$match": {"created_at": {"$gte": since}, "product_ids": {"$exists": True, "$ne": []}}},
            {"$unwind": "$product_ids"},
            {"$group": {"_id": "$product_ids", "appearances": {"$sum": 1}}},
            {"$sort": {"appearances": -1}},
            {"$limit": limit},
        ]
        try:
            rows = await self._db["conversation_logs"].aggregate(pipeline).to_list(length=limit)
        except (PyMongoError, ServerSelectionTimeoutError):
            return []
        return [{"product_id": r["_id"], "appearances": r["appearances"]} for r in rows]

    # ------------------------------------------------------------------ #
    # Behavior analytics
    # ------------------------------------------------------------------ #

    async def get_top_categories_by_events(
        self, days: int = 7, limit: int = 8
    ) -> list[dict[str, Any]]:
        since = datetime.now(timezone.utc) - timedelta(days=days)
        pipeline = [
            {"$match": {"created_at": {"$gte": since}, "category": {"$ne": None}}},
            {"$group": {"_id": "$category", "events": {"$sum": 1}}},
            {"$sort": {"events": -1}},
            {"$limit": limit},
        ]
        try:
            rows = await self._db["behavior_events"].aggregate(pipeline).to_list(length=limit)
        except (PyMongoError, ServerSelectionTimeoutError):
            return []
        return [{"category": r["_id"], "events": r["events"]} for r in rows]

    async def get_funnel(self, days: int = 7) -> dict[str, int]:
        since = datetime.now(timezone.utc) - timedelta(days=days)
        counts: dict[str, int] = {}
        try:
            for event in ("view", "add_to_cart", "purchase"):
                counts[event] = await self._db["behavior_events"].count_documents(
                    {"created_at": {"$gte": since}, "event_type": event}
                )
        except (PyMongoError, ServerSelectionTimeoutError):
            counts = {"view": 0, "add_to_cart": 0, "purchase": 0}
        counts["conversion_rate_pct"] = round(
            counts["purchase"] / max(counts["view"], 1) * 100, 2
        )
        return counts

    # ------------------------------------------------------------------ #
    # A/B analytics
    # ------------------------------------------------------------------ #

    async def get_ab_summary(self, experiment: str = "pricing_strategy") -> dict[str, Any]:
        pipeline = [
            {"$match": {"experiment": experiment}},
            {
                "$group": {
                    "_id": {"variant": "$variant", "event": "$event"},
                    "count": {"$sum": 1},
                    "revenue": {"$sum": {"$ifNull": ["$conversion_value", 0]}},
                }
            },
        ]
        try:
            rows = await self._db["ab_events"].aggregate(pipeline).to_list(length=50)
        except (PyMongoError, ServerSelectionTimeoutError):
            rows = []
        stats: dict[str, dict[str, Any]] = {}
        for row in rows:
            v = row["_id"]["variant"]
            e = row["_id"]["event"]
            stats.setdefault(v, {"impressions": 0, "conversions": 0, "revenue": 0.0})
            if e == "impression":
                stats[v]["impressions"] = row["count"]
            elif e == "conversion":
                stats[v]["conversions"] = row["count"]
                stats[v]["revenue"] += row["revenue"]
        return {"experiment": experiment, "variants": stats}

    # ------------------------------------------------------------------ #
    # Inventory summary (from PostgreSQL)
    # ------------------------------------------------------------------ #

    async def get_inventory_summary(self, session: AsyncSession) -> dict[str, Any]:
        result = await session.execute(select(func.count(Product.product_id)))
        total = result.scalar() or 0

        result_low = await session.execute(
            select(func.count(Product.product_id)).where(Product.stock_quantity < 20)
        )
        low_stock = result_low.scalar() or 0

        result_out = await session.execute(
            select(func.count(Product.product_id)).where(Product.stock_quantity == 0)
        )
        out_of_stock = result_out.scalar() or 0

        return {
            "total_products": total,
            "low_stock_products": low_stock,
            "out_of_stock_products": out_of_stock,
            "healthy_stock_products": total - low_stock,
        }

    # ------------------------------------------------------------------ #
    # Cart analytics (from PostgreSQL)
    # ------------------------------------------------------------------ #

    async def get_cart_stats(self, session: AsyncSession) -> dict[str, Any]:
        result = await session.execute(select(func.count(CartItem.id)))
        total_items = result.scalar() or 0

        result_cust = await session.execute(
            select(func.count(func.distinct(CartItem.customer_id)))
        )
        active_carts = result_cust.scalar() or 0

        return {
            "total_cart_items": total_items,
            "active_carts": active_carts,
            "avg_items_per_cart": round(total_items / max(active_carts, 1), 2),
        }

    # ------------------------------------------------------------------ #
    # Full dashboard snapshot
    # ------------------------------------------------------------------ #

    async def get_dashboard_snapshot(self, session: AsyncSession) -> dict[str, Any]:
        intent_dist, daily_vol, top_products, funnel, inventory, cart_stats = (
            await self.get_intent_distribution(),
            await self.get_daily_query_volume(),
            await self.get_top_searched_products(),
            await self.get_funnel(),
            await self.get_inventory_summary(session),
            await self.get_cart_stats(session),
        )
        return {
            "intent_distribution": intent_dist,
            "daily_query_volume": daily_vol,
            "top_searched_products": top_products,
            "conversion_funnel": funnel,
            "inventory": inventory,
            "cart": cart_stats,
        }


analytics_service = AnalyticsService()
