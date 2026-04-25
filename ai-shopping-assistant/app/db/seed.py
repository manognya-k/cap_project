from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password
from app.db.models.cart import CartItem
from app.db.models.customer import Customer
from app.db.models.product import Product
from app.services.data.seed_data import CUSTOMER_FIXTURES, PRODUCT_FIXTURES


async def seed_database(session: AsyncSession) -> None:
    for product_payload in PRODUCT_FIXTURES:
        existing_product = await session.get(Product, product_payload["product_id"])
        if existing_product is None:
            session.add(Product(**product_payload))

    for customer_payload in CUSTOMER_FIXTURES:
        existing_customer = await session.get(Customer, customer_payload["customer_id"])
        if existing_customer is None:
            session.add(
                Customer(
                    customer_id=customer_payload["customer_id"],
                    email=customer_payload["email"],
                    full_name=customer_payload["full_name"],
                    hashed_password=hash_password(customer_payload["password"]),
                    demographics=customer_payload["demographics"],
                    preferences=customer_payload["preferences"],
                    purchase_history=customer_payload["purchase_history"],
                    browsing_history=customer_payload["browsing_history"],
                    wishlist_items=customer_payload["wishlist_items"],
                )
            )

    await session.commit()

    result = await session.execute(select(CartItem).where(CartItem.customer_id == "C10001"))
    if not result.scalars().first():
        session.add(CartItem(customer_id="C10001", product_id="P10006", quantity=1))
        await session.commit()
