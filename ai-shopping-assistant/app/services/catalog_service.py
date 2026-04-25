from typing import Any

from sqlalchemy import Select, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.product import Product


class CatalogService:
    @staticmethod
    def _base_query() -> Select[tuple[Product]]:
        return select(Product)

    async def list_products(
        self,
        session: AsyncSession,
        query: str | None = None,
        category: str | None = None,
        brand: str | None = None,
        budget: float | None = None,
        limit: int = 12,
    ) -> list[Product]:
        stmt = self._base_query()

        if category:
            stmt = stmt.where(Product.category.ilike(f"%{category}%"))
        if brand:
            stmt = stmt.where(Product.brand.ilike(f"%{brand}%"))
        if budget is not None:
            stmt = stmt.where(Product.price <= budget)
        if query:
            lowered = query.lower()
            stmt = stmt.where(
                Product.name.ilike(f"%{lowered}%")
                | Product.description.ilike(f"%{lowered}%")
                | Product.category.ilike(f"%{lowered}%")
                | Product.brand.ilike(f"%{lowered}%")
            )

        result = await session.execute(stmt.limit(limit))
        return list(result.scalars().all())

    async def get_product(self, session: AsyncSession, product_id: str) -> Product | None:
        return await session.get(Product, product_id)

    async def get_products_by_ids(self, session: AsyncSession, product_ids: list[str]) -> list[Product]:
        if not product_ids:
            return []
        result = await session.execute(select(Product).where(Product.product_id.in_(product_ids)))
        products = list(result.scalars().all())
        order = {product_id: index for index, product_id in enumerate(product_ids)}
        return sorted(products, key=lambda product: order.get(product.product_id, 999))

    @staticmethod
    def serialize_product(product: Product) -> dict[str, Any]:
        return {
            "product_id": product.product_id,
            "name": product.name,
            "category": product.category,
            "brand": product.brand,
            "price": product.price,
            "mrp": product.mrp,
            "discount_percent": product.discount_percent,
            "rating": product.rating,
            "review_count": product.review_count,
            "stock_quantity": product.stock_quantity,
            "attributes": product.attributes,
            "description": product.description,
            "keywords": product.keywords,
            "delivery_time_days": product.delivery_time_days,
            "emi_available": product.emi_available,
            "return_policy_days": product.return_policy_days,
        }


catalog_service = CatalogService()
