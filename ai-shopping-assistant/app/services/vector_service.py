from __future__ import annotations

from typing import Any

import faiss
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.product import Product


class VectorService:
    def __init__(self) -> None:
        self.index: faiss.IndexFlatIP | None = None
        self.vectorizer = TfidfVectorizer(max_features=512, ngram_range=(1, 2), stop_words="english")
        self.product_ids: list[str] = []
        self.product_payloads: dict[str, dict[str, Any]] = {}
        self.fitted = False

    @staticmethod
    def _product_text(product: Product) -> str:
        attribute_values = " ".join(str(value) for value in product.attributes.values())
        return " ".join(
            [
                product.name,
                product.category,
                product.brand,
                product.description,
                " ".join(product.keywords),
                attribute_values,
            ]
        )

    async def refresh_index(self, session: AsyncSession) -> None:
        result = await session.execute(select(Product))
        products = list(result.scalars().all())
        if not products:
            self.index = None
            self.fitted = False
            self.product_ids = []
            self.product_payloads = {}
            return

        texts = [self._product_text(product) for product in products]
        matrix = self.vectorizer.fit_transform(texts).toarray().astype("float32")
        faiss.normalize_L2(matrix)
        self.index = faiss.IndexFlatIP(matrix.shape[1])
        self.index.add(matrix)
        self.product_ids = [product.product_id for product in products]
        self.product_payloads = {
            product.product_id: {
                "product_id": product.product_id,
                "name": product.name,
                "category": product.category,
                "brand": product.brand,
                "price": product.price,
                "rating": product.rating,
                "stock_quantity": product.stock_quantity,
                "attributes": product.attributes,
                "description": product.description,
                "keywords": product.keywords,
                "emi_available": product.emi_available,
                "discount_percent": product.discount_percent,
            }
            for product in products
        }
        self.fitted = True

    def search(self, query: str, top_k: int = 6) -> list[dict[str, Any]]:
        if not self.index or not self.fitted:
            return []

        query_vector = self.vectorizer.transform([query]).toarray().astype("float32")
        faiss.normalize_L2(query_vector)
        scores, indices = self.index.search(query_vector, top_k)

        results: list[dict[str, Any]] = []
        for score, index in zip(scores[0], indices[0], strict=False):
            if index == -1:
                continue
            product_id = self.product_ids[index]
            payload = dict(self.product_payloads[product_id])
            payload["vector_score"] = float(score)
            results.append(payload)
        return results


vector_service = VectorService()
