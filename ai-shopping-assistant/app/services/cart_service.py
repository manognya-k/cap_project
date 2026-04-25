from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.cart import CartItem
from app.db.models.product import Product
from app.schemas.cart import CartLine, CartSummary


class CartService:
    async def get_cart_summary(self, session: AsyncSession, customer_id: str) -> CartSummary:
        result = await session.execute(
            select(CartItem, Product)
            .join(Product, Product.product_id == CartItem.product_id)
            .where(CartItem.customer_id == customer_id)
        )
        rows = result.all()

        items: list[CartLine] = []
        total_amount = 0.0
        total_items = 0

        for cart_item, product in rows:
            subtotal = round(product.price * cart_item.quantity, 2)
            total_amount += subtotal
            total_items += cart_item.quantity
            items.append(
                CartLine(
                    cart_item_id=cart_item.id,
                    product_id=product.product_id,
                    name=product.name,
                    category=product.category,
                    brand=product.brand,
                    quantity=cart_item.quantity,
                    unit_price=product.price,
                    subtotal=subtotal,
                    stock_quantity=product.stock_quantity,
                    rating=product.rating,
                )
            )

        return CartSummary(
            customer_id=customer_id,
            items=items,
            total_items=total_items,
            total_amount=round(total_amount, 2),
        )

    async def add_to_cart(self, session: AsyncSession, customer_id: str, product_id: str, quantity: int) -> CartSummary:
        result = await session.execute(
            select(CartItem).where(CartItem.customer_id == customer_id, CartItem.product_id == product_id)
        )
        cart_item = result.scalar_one_or_none()
        if cart_item:
            cart_item.quantity += quantity
        else:
            session.add(CartItem(customer_id=customer_id, product_id=product_id, quantity=quantity))
        await session.commit()
        return await self.get_cart_summary(session, customer_id)

    async def remove_from_cart(self, session: AsyncSession, customer_id: str, cart_item_id: int) -> CartSummary:
        await session.execute(
            delete(CartItem).where(CartItem.id == cart_item_id, CartItem.customer_id == customer_id)
        )
        await session.commit()
        return await self.get_cart_summary(session, customer_id)


cart_service = CartService()
