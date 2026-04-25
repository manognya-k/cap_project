from typing import Any

from typing_extensions import TypedDict


class AgentState(TypedDict, total=False):
    session_id: str
    customer_id: str
    message: str
    language: str
    context: dict[str, Any]
    # safety
    safe: bool
    safety_reason: str
    # intent
    intent: dict[str, Any]
    # product pipeline
    candidates: list[dict[str, Any]]
    recommendations: list[dict[str, Any]]
    comparison: dict[str, Any]
    pricing: list[dict[str, Any]]
    # cart + bundles (Phase 4)
    cart: dict[str, Any]
    bundles: list[dict[str, Any]]
    # support
    support_response: str
    # final output
    response_payload: dict[str, Any]
