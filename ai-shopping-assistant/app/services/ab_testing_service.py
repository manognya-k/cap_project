"""A/B testing framework for pricing strategies.

Experiments are defined in code.  Assignment is deterministic (hash-based) so
the same customer always gets the same variant within an experiment lifetime,
even across restarts.

Metrics are stored in MongoDB; a simple Fisher exact / z-test can be run
offline to declare a winner.
"""
from __future__ import annotations

import hashlib
import math
from datetime import datetime, timezone
from typing import Any

from motor.motor_asyncio import AsyncIOMotorClient  # type: ignore[import]
from pymongo.errors import PyMongoError, ServerSelectionTimeoutError

from app.core.config import settings

# Experiment registry: name -> variant weights (must sum to 1.0)
EXPERIMENTS: dict[str, dict[str, float]] = {
    "pricing_strategy": {
        "control": 0.40,
        "aggressive": 0.20,
        "conservative": 0.20,
        "flash_sale": 0.20,
    },
    "recommendation_order": {
        "rating_first": 0.50,
        "price_first": 0.50,
    },
}


class ABTestingService:
    def __init__(self) -> None:
        self._client = AsyncIOMotorClient(settings.mongo_url, serverSelectionTimeoutMS=1000)
        self._db = self._client[settings.mongo_db]
        self._col = self._db["ab_events"]

    # ------------------------------------------------------------------ #
    # Variant assignment (deterministic, no DB write)
    # ------------------------------------------------------------------ #

    @staticmethod
    def assign_variant(customer_id: str, experiment: str) -> str:
        """
        Deterministically assign a variant by hashing customer_id + experiment.
        Variant boundaries are derived from the weight table.
        """
        weights = EXPERIMENTS.get(experiment, {"control": 1.0})
        digest = hashlib.sha256(f"{customer_id}:{experiment}".encode()).hexdigest()
        bucket = int(digest[:8], 16) % 10_000 / 10_000  # [0, 1)

        cumulative = 0.0
        for variant, weight in weights.items():
            cumulative += weight
            if bucket < cumulative:
                return variant
        return list(weights.keys())[-1]

    # ------------------------------------------------------------------ #
    # Metric tracking
    # ------------------------------------------------------------------ #

    async def record_impression(
        self, customer_id: str, experiment: str, variant: str
    ) -> None:
        try:
            await self._col.insert_one(
                {
                    "customer_id": customer_id,
                    "experiment": experiment,
                    "variant": variant,
                    "event": "impression",
                    "created_at": datetime.now(timezone.utc),
                }
            )
        except (PyMongoError, ServerSelectionTimeoutError):
            return

    async def record_conversion(
        self,
        customer_id: str,
        experiment: str,
        variant: str,
        conversion_value: float = 0.0,
    ) -> None:
        try:
            await self._col.insert_one(
                {
                    "customer_id": customer_id,
                    "experiment": experiment,
                    "variant": variant,
                    "event": "conversion",
                    "conversion_value": conversion_value,
                    "created_at": datetime.now(timezone.utc),
                }
            )
        except (PyMongoError, ServerSelectionTimeoutError):
            return

    # ------------------------------------------------------------------ #
    # Results
    # ------------------------------------------------------------------ #

    async def get_experiment_results(self, experiment: str) -> dict[str, Any]:
        pipeline = [
            {"$match": {"experiment": experiment}},
            {
                "$group": {
                    "_id": {"variant": "$variant", "event": "$event"},
                    "count": {"$sum": 1},
                    "total_value": {"$sum": {"$ifNull": ["$conversion_value", 0]}},
                }
            },
        ]
        try:
            rows = await self._col.aggregate(pipeline).to_list(length=100)
        except (PyMongoError, ServerSelectionTimeoutError):
            rows = []

        stats: dict[str, dict[str, Any]] = {}
        for row in rows:
            variant = row["_id"]["variant"]
            event = row["_id"]["event"]
            if variant not in stats:
                stats[variant] = {"impressions": 0, "conversions": 0, "revenue": 0.0}
            if event == "impression":
                stats[variant]["impressions"] = row["count"]
            elif event == "conversion":
                stats[variant]["conversions"] = row["count"]
                stats[variant]["revenue"] = row["total_value"]

        # compute conversion rate + significance vs control
        control_imp = stats.get("control", {}).get("impressions", 0)
        control_conv = stats.get("control", {}).get("conversions", 0)
        for variant, data in stats.items():
            imps = data["impressions"]
            convs = data["conversions"]
            data["conversion_rate"] = round(convs / max(imps, 1), 4)
            if variant != "control" and control_imp > 0:
                data["lift_vs_control"] = round(
                    (data["conversion_rate"] - control_conv / max(control_imp, 1))
                    / max(control_conv / max(control_imp, 1), 0.0001),
                    4,
                )
            else:
                data["lift_vs_control"] = 0.0

        return {"experiment": experiment, "variants": stats}

    async def list_experiments(self) -> list[str]:
        return list(EXPERIMENTS.keys())


ab_testing_service = ABTestingService()
