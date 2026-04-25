from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import create_access_token, hash_password, verify_password
from app.db.models.customer import Customer
from app.db.session import get_db_session
from app.schemas.auth import AuthResponse, AuthToken, AuthUser, LoginRequest, RegisterRequest

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
async def register(payload: RegisterRequest, session: AsyncSession = Depends(get_db_session)) -> AuthResponse:
    result = await session.execute(select(Customer).where(Customer.email == payload.email))
    if result.scalar_one_or_none():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")

    customer = Customer(
        customer_id=f"C{abs(hash(payload.email)) % 1000000}",
        email=payload.email,
        full_name=payload.full_name,
        hashed_password=hash_password(payload.password),
        demographics={"age_group": "25-35", "location": payload.location, "preferred_language": payload.preferred_language},
        preferences={
            "favorite_brands": [],
            "price_sensitivity": "medium",
            "categories_of_interest": ["Electronics"],
            "preferred_delivery": "fast",
        },
        purchase_history=[],
        browsing_history=[],
        wishlist_items=[],
    )
    session.add(customer)
    await session.commit()
    await session.refresh(customer)
    return AuthResponse(token=AuthToken(access_token=create_access_token(customer.customer_id)), user=AuthUser.model_validate(customer))


@router.post("/login", response_model=AuthResponse)
async def login(payload: LoginRequest, session: AsyncSession = Depends(get_db_session)) -> AuthResponse:
    result = await session.execute(select(Customer).where(Customer.email == payload.email))
    customer = result.scalar_one_or_none()
    if customer is None or not verify_password(payload.password, customer.hashed_password):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")
    return AuthResponse(token=AuthToken(access_token=create_access_token(customer.customer_id)), user=AuthUser.model_validate(customer))
