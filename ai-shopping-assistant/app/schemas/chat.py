from typing import Any

from pydantic import BaseModel, Field

from app.schemas.cart import CartSummary
from app.schemas.product import ProductRecommendation


class ConversationContext(BaseModel):
    current_page: str = Field(default="home")
    previous_query: str | None = None
    cart_value: float = 0
    intent_history: list[str] = Field(default_factory=list)
    comparison_ids: list[str] = Field(default_factory=list)


class ConversationInput(BaseModel):
    session_id: str
    customer_id: str
    message: str
    language: str = Field(default="en")
    context: ConversationContext = Field(default_factory=ConversationContext)


class SuggestedAction(BaseModel):
    type: str
    label: str
    payload: dict[str, Any] = Field(default_factory=dict)


class AgentResponse(BaseModel):
    response_text: str
    intent: str
    products: list[ProductRecommendation] = Field(default_factory=list)
    suggested_actions: list[SuggestedAction] = Field(default_factory=list)
    follow_up_questions: list[str] = Field(default_factory=list)
    cart: CartSummary | None = None
    agent_confidence: float
    metadata: dict[str, Any] = Field(default_factory=dict)


class ChatHistoryItem(BaseModel):
    session_id: str
    customer_id: str
    user_message: str
    assistant_message: str
    intent: str
    product_ids: list[str] = Field(default_factory=list)
    created_at: str
