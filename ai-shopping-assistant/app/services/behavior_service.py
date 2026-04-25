"""Behavior learning service – tracks user interactions and infers preferences.

Events are written to MongoDB (async) and summarised into Redis for fast
lookup.  The recommendation engine consults this service to personalise results
beyond the static purchase/browse history stored in the Customer row.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from motor.motor_asyncio import AsyncIOMotorClient  # type: ignore[import]
from pymongo.errors import PyMongoError, ServerSelectionTimeoutError

from app.core.config import settings
from app.services.redis_service import redis_service


class BehaviorService:
    _EVENT_WEIGHTS = {
        "view": 1,
        "search": 2,
        "add_to_cart": 5,
        "remove_from_cart": -2,
        "purchase": 10,
        "wishlist": 4,
        "compare": 3,
    }

    def __init__(self) -> None:
        self._client = AsyncIOMotorClient(settings.mongo_url, serverSelectionTimeoutMS=1000)
        self._db = self._client[settings.mongo_db]
        self._col = self._db["behavior_events"]
        self._local_events: list[dict[str, Any]] = []

    # ------------------------------------------------------------------ #
    # Event recording
    # ------------------------------------------------------------------ #

    async def record_event(
        self,
        customer_id: str,
        event_type: str,
        product_id: str | None = None,
        category: str | None = None,
        query: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        doc = {
            "customer_id": customer_id,
            "event_type": event_type,
            "product_id": product_id,
            "category": category,
            "query": query,
            "metadata": metadata or {},
            "created_at": datetime.now(timezone.utc),
        }
        self._local_events.append(doc)
        try:
            await self._col.insert_one(doc)
        except (PyMongoError, ServerSelectionTimeoutError):
            pass

        # update Redis preference signals
        if category:
            try:
                await self._update_category_score(customer_id, category, event_type)
            except Exception:
                pass
        if product_id:
            try:
                await redis_service.increment_product_view(product_id)
            except Exception:
                pass

    # ------------------------------------------------------------------ #
    # Preference inference
    # ------------------------------------------------------------------ #

    async def get_preferred_categories(self, customer_id: str, top_n: int = 3) -> list[str]:
        """Return top-N categories by weighted interaction score."""
        pipeline = [
            {"$match": {"customer_id": customer_id, "category": {"$ne": None}}},
            {"$group": {"_id": "$category", "events": {"$push": "$event_type"}}},
        ]
        try:
            raw = await self._col.aggregate(pipeline).to_list(length=50)
        except (PyMongoError, ServerSelectionTimeoutError):
            by_category: dict[str, list[str]] = {}
            for event in self._local_events:
                if event.get("customer_id") == customer_id and event.get("category"):
                    by_category.setdefault(event["category"], []).append(event["event_type"])
            raw = [{"_id": category, "events": events} for category, events in by_category.items()]
        scores: dict[str, float] = {}
        for row in raw:
            cat = row["_id"]
            score = sum(self._EVENT_WEIGHTS.get(e, 0) for e in row["events"])
            scores[cat] = score
        return sorted(scores, key=scores.get, reverse=True)[:top_n]  # type: ignore[arg-type]

    async def get_recent_queries(self, customer_id: str, limit: int = 5) -> list[str]:
        try:
            cursor = (
                self._col.find({"customer_id": customer_id, "query": {"$ne": None}})
                .sort("created_at", -1)
                .limit(limit)
            )
            docs = await cursor.to_list(length=limit)
        except (PyMongoError, ServerSelectionTimeoutError):
            docs = [
                event for event in reversed(self._local_events)
                if event.get("customer_id") == customer_id and event.get("query")
            ][:limit]
        seen: set[str] = set()
        queries: list[str] = []
        for d in docs:
            q = d.get("query", "")
            if q and q not in seen:
                queries.append(q)
                seen.add(q)
        return queries

    async def get_interaction_summary(self, customer_id: str) -> dict[str, Any]:
        try:
            total = await self._col.count_documents({"customer_id": customer_id})
        except (PyMongoError, ServerSelectionTimeoutError):
            total = sum(1 for event in self._local_events if event.get("customer_id") == customer_id)
        preferred = await self.get_preferred_categories(customer_id)
        recent_queries = await self.get_recent_queries(customer_id)
        try:
            prefs = await redis_service.get_preferences(customer_id)
        except Exception:
            prefs = {}
        return {
            "total_events": total,
            "preferred_categories": preferred,
            "recent_queries": recent_queries,
            "inferred_preferences": prefs,
        }

    # ------------------------------------------------------------------ #
    # Internal helpers
    # ------------------------------------------------------------------ #

    async def _update_category_score(
        self, customer_id: str, category: str, event_type: str
    ) -> None:
        weight = self._EVENT_WEIGHTS.get(event_type, 0)
        if weight == 0:
            return
        key = f"cat_score:{category}"
        prefs = await redis_service.get_preferences(customer_id)
        current = int(prefs.get(key, "0"))
        await redis_service.update_preference(customer_id, key, str(current + weight))


behavior_service = BehaviorService()
