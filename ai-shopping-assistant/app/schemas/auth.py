from pydantic import BaseModel, EmailStr, Field


class RegisterRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=255)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    location: str = Field(default="Bangalore")
    preferred_language: str = Field(default="en")


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class AuthToken(BaseModel):
    access_token: str
    token_type: str = "bearer"


class AuthUser(BaseModel):
    customer_id: str
    email: EmailStr
    full_name: str
    demographics: dict
    preferences: dict
    wishlist_items: list[str]

    model_config = {"from_attributes": True}


class AuthResponse(BaseModel):
    token: AuthToken
    user: AuthUser
