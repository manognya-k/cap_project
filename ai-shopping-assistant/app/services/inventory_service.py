"""Predictive inventory optimisation service.

Uses a simple exponential smoothing forecast (Holt-Winters style) on simulated
daily sales history.  Produces reorder recommendations and stockout risk scores.
"""
from __future__ import annotations

import math
import random
from datetime import datetime, timedelta, timezone
from typing import Any


class InventoryService:
    _REORDER_LEAD_DAYS = 7    # days to receive stock
    _SAFETY_STOCK_DAYS = 3    # buffer

    # ------------------------------------------------------------------ #
    # Public API
    # ------------------------------------------------------------------ #

    def forecast_demand(self, product: dict[str, Any], horizon_days: int = 30) -> dict[str, Any]:
        """
        Forecast daily demand for a product over the next `horizon_days`.

        Returns:
            {
              "product_id": str,
              "forecast": [{"date": str, "predicted_units": float}, ...],
              "avg_daily_demand": float,
              "reorder_point": int,
              "days_of_stock_remaining": float,
              "stockout_risk": str,   # low | medium | high | critical
            }
        """
        history = self._generate_sales_history(product)
        smoothed = self._exponential_smooth(history, alpha=0.3)
        avg_daily = sum(smoothed) / max(len(smoothed), 1)

        forecast = []
        today = datetime.now(timezone.utc).date()
        for i in range(1, horizon_days + 1):
            # add slight seasonality
            day_factor = 1.0 + 0.1 * math.sin(2 * math.pi * i / 7)
            forecast.append(
                {
                    "date": str(today + timedelta(days=i)),
                    "predicted_units": round(avg_daily * day_factor, 2),
                }
            )

        stock = product.get("stock_quantity", 0)
        days_remaining = stock / max(avg_daily, 0.01)
        reorder_point = math.ceil(avg_daily * (self._REORDER_LEAD_DAYS + self._SAFETY_STOCK_DAYS))

        if days_remaining <= 3:
            risk = "critical"
        elif days_remaining <= 7:
            risk = "high"
        elif days_remaining <= 14:
            risk = "medium"
        else:
            risk = "low"

        return {
            "product_id": product["product_id"],
            "product_name": product.get("name", ""),
            "current_stock": stock,
            "forecast": forecast,
            "avg_daily_demand": round(avg_daily, 2),
            "reorder_point": reorder_point,
            "days_of_stock_remaining": round(days_remaining, 1),
            "stockout_risk": risk,
            "reorder_recommended": stock <= reorder_point,
            "suggested_reorder_qty": max(reorder_point * 2 - stock, 0),
        }

    def get_low_stock_alerts(
        self, products: list[dict[str, Any]], threshold_days: int = 7
    ) -> list[dict[str, Any]]:
        """Return products at risk of stockout within `threshold_days`."""
        alerts = []
        for product in products:
            forecast = self.forecast_demand(product)
            if forecast["days_of_stock_remaining"] <= threshold_days:
                alerts.append(
                    {
                        "product_id": product["product_id"],
                        "name": product.get("name", ""),
                        "current_stock": product.get("stock_quantity", 0),
                        "days_remaining": forecast["days_of_stock_remaining"],
                        "risk": forecast["stockout_risk"],
                        "reorder_qty": forecast["suggested_reorder_qty"],
                    }
                )
        return sorted(alerts, key=lambda x: x["days_remaining"])

    def get_portfolio_summary(self, products: list[dict[str, Any]]) -> dict[str, Any]:
        forecasts = [self.forecast_demand(p) for p in products]
        risk_counts = {"low": 0, "medium": 0, "high": 0, "critical": 0}
        reorder_needed = 0
        for f in forecasts:
            risk_counts[f["stockout_risk"]] += 1
            if f["reorder_recommended"]:
                reorder_needed += 1
        return {
            "total_products": len(products),
            "risk_distribution": risk_counts,
            "reorder_needed": reorder_needed,
            "health_score": round(
                (risk_counts["low"] + risk_counts["medium"] * 0.5) / max(len(products), 1) * 100, 1
            ),
        }

    # ------------------------------------------------------------------ #
    # Internal helpers
    # ------------------------------------------------------------------ #

    @staticmethod
    def _generate_sales_history(product: dict[str, Any], days: int = 30) -> list[float]:
        """Simulate plausible daily sales based on rating and stock level."""
        base_demand = product.get("rating", 3.5) * 1.5
        rng = random.Random(hash(product.get("product_id", "x")))
        return [max(0.0, base_demand + rng.gauss(0, 0.8)) for _ in range(days)]

    @staticmethod
    def _exponential_smooth(data: list[float], alpha: float = 0.3) -> list[float]:
        if not data:
            return []
        smoothed = [data[0]]
        for value in data[1:]:
            smoothed.append(alpha * value + (1 - alpha) * smoothed[-1])
        return smoothed


inventory_service = InventoryService()
