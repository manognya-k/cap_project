from __future__ import annotations

from collections import defaultdict
import re
from typing import Any

import numpy as np
import pandas as pd
from sklearn.neighbors import NearestNeighbors
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.customer import Customer


class RecommendationService:
    @staticmethod
    def _extract_query_terms(intent: dict[str, Any]) -> set[str]:
        message = str(intent.get("message", "")).lower()
        cleaned = re.sub(r"[^a-z0-9\s]", " ", message)
        terms = {token for token in cleaned.split() if len(token) > 2}
        stop_terms = {
            "under",
            "below",
            "with",
            "without",
            "show",
            "best",
            "good",
            "need",
            "want",
            "please",
            "suggest",
            "price",
            "budget",
            "option",
            "options",
        }
        return {term for term in terms if term not in stop_terms}

    def _build_customer_similarity(self, customers: list[Customer]) -> tuple[pd.DataFrame, NearestNeighbors] | None:
        interaction_rows: list[dict[str, int | str]] = []
        for customer in customers:
            seen_ids = set(customer.purchase_history + customer.browsing_history + customer.wishlist_items)
            for product_id in seen_ids:
                interaction_rows.append({"customer_id": customer.customer_id, "product_id": product_id, "value": 1})

        if not interaction_rows:
            return None

        frame = pd.DataFrame(interaction_rows)
        matrix = frame.pivot_table(index="customer_id", columns="product_id", values="value", fill_value=0)
        if matrix.shape[0] < 2:
            return None

        model = NearestNeighbors(metric="cosine", algorithm="brute")
        model.fit(matrix)
        return matrix, model

    async def rank_products(
        self,
        session: AsyncSession,
        customer: Customer,
        candidates: list[dict[str, Any]],
        intent: dict[str, Any],
    ) -> list[dict[str, Any]]:
        if not candidates:
            return []

        result = await session.execute(select(Customer))
        customers = list(result.scalars().all())
        similarity_bundle = self._build_customer_similarity(customers)

        collaborative_scores: dict[str, float] = defaultdict(float)
        if similarity_bundle is not None:
            matrix, model = similarity_bundle
            if customer.customer_id in matrix.index:
                distances, indices = model.kneighbors([matrix.loc[customer.customer_id].values], n_neighbors=min(3, len(matrix)))
                neighbor_ids = [matrix.index[index] for index in indices[0][1:]]
                for neighbor in customers:
                    if neighbor.customer_id in neighbor_ids:
                        for product_id in neighbor.purchase_history + neighbor.wishlist_items:
                            collaborative_scores[product_id] += 1.0

        favorite_brands = set(customer.preferences.get("favorite_brands", []))
        categories = set(customer.preferences.get("categories_of_interest", []))
        price_sensitivity = str(customer.preferences.get("price_sensitivity", "medium")).lower()
        budget = intent.get("budget")
        query_terms = self._extract_query_terms(intent)
        requested_category = str(intent.get("category") or "").lower()

        ranked: list[dict[str, Any]] = []
        for index, candidate in enumerate(candidates):
            score = float(candidate.get("vector_score", 0.12))

            rating_score = min(candidate["rating"] / 5.0, 1.0) * 0.18
            popularity_score = min(np.log1p(candidate.get("review_count", 0)) / 10.0, 0.12)
            collaborative_score = min(collaborative_scores.get(candidate["product_id"], 0.0) * 0.08, 0.24)
            stock_score = min(candidate.get("stock_quantity", 0) / 1000.0, 0.05)
            score += rating_score + popularity_score + collaborative_score + stock_score

            if candidate["brand"] in favorite_brands:
                score += 0.1
            if any(category.lower() in candidate["category"].lower() for category in categories):
                score += 0.08
            if requested_category and requested_category.rstrip("s") in candidate["category"].lower():
                score += 0.1

            if budget and candidate["price"] <= budget:
                budget_gap = max((budget - candidate["price"]) / max(budget, 1), 0)
                budget_bonus = 0.1 + min(budget_gap * 0.12, 0.12)
                score += budget_bonus
                if price_sensitivity == "high":
                    score += min(budget_gap * 0.1, 0.08)
            elif budget and candidate["price"] > budget:
                overshoot = (candidate["price"] - budget) / max(budget, 1)
                score -= min(overshoot * 0.35, 0.4)

            if candidate.get("emi_available") and intent.get("emi_required"):
                score += 0.05

            text_blob = " ".join(
                [
                    candidate.get("name", "").lower(),
                    candidate.get("description", "").lower(),
                    " ".join(keyword.lower() for keyword in candidate.get("keywords", [])),
                    candidate.get("category", "").lower(),
                    candidate.get("brand", "").lower(),
                ]
            )
            term_matches = sum(1 for term in query_terms if term in text_blob)
            if query_terms:
                score += min((term_matches / len(query_terms)) * 0.18, 0.18)

            if index == 0:
                score += 0.03

            rationale = []
            if candidate["brand"] in favorite_brands:
                rationale.append("matches preferred brand")
            if requested_category and requested_category.rstrip("s") in candidate["category"].lower():
                rationale.append("matches requested category")
            if budget and candidate["price"] <= budget:
                rationale.append("within budget")
            if candidate.get("emi_available") and intent.get("emi_required"):
                rationale.append("supports EMI")
            if candidate["rating"] >= 4.4:
                rationale.append("highly rated")
            if candidate.get("review_count", 0) >= 2000:
                rationale.append("popular choice")
            if query_terms and term_matches > 0:
                rationale.append("matches your key requirements")
            if not rationale:
                rationale.append("strong semantic match")

            payload = dict(candidate)
            payload["match_score"] = round(min(score, 0.99), 3)
            payload["reasoning"] = ", ".join(rationale)
            ranked.append(payload)

        ranked.sort(key=lambda item: item["match_score"], reverse=True)
        # Keep results relevant but avoid single-brand dominance in top slots.
        diversified: list[dict[str, Any]] = []
        brand_counts: dict[str, int] = defaultdict(int)
        for item in ranked:
            brand = item.get("brand", "unknown")
            if brand_counts[brand] >= 2 and len(diversified) < 4:
                continue
            diversified.append(item)
            brand_counts[brand] += 1
            if len(diversified) == 6:
                break

        return diversified if diversified else ranked[:6]


recommendation_service = RecommendationService()
