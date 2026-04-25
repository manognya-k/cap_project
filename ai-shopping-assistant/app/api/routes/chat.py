import json

from fastapi import APIRouter, Depends, HTTPException, WebSocket, WebSocketDisconnect, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.workflow import shopping_workflow
from app.api.deps.auth import get_current_customer
from app.core.security import decode_access_token
from app.db.models.customer import Customer
from app.db.session import AsyncSessionLocal, get_db_session
from app.schemas.chat import AgentResponse, ConversationInput
from app.services.conversation_service import conversation_log_service

router = APIRouter(prefix="/chat", tags=["chat"])


@router.post("/query", response_model=AgentResponse)
async def query_chat(
    payload: ConversationInput,
    customer: Customer = Depends(get_current_customer),
    session: AsyncSession = Depends(get_db_session),
) -> AgentResponse:
    if customer.customer_id != payload.customer_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Customer mismatch")

    response_payload = await shopping_workflow.run(
        session=session,
        session_id=payload.session_id,
        customer_id=payload.customer_id,
        message=payload.message,
        language=payload.language,
        context=payload.context.model_dump(),
    )
    return AgentResponse.model_validate(response_payload)


@router.get("/history/{session_id}")
async def get_history(
    session_id: str,
    _: Customer = Depends(get_current_customer),
) -> list[dict]:
    history = await conversation_log_service.get_history(session_id)
    for item in history:
        item["_id"] = str(item["_id"])
    return history


@router.websocket("/ws/{session_id}")
async def chat_socket(websocket: WebSocket, session_id: str) -> None:
    await websocket.accept()
    token = websocket.query_params.get("token")
    customer_id = decode_access_token(token or "")
    if customer_id is None:
        await websocket.send_json({"error": "Unauthorized"})
        await websocket.close(code=4401)
        return

    async with AsyncSessionLocal() as session:
        try:
            while True:
                payload = await websocket.receive_json()
                response_payload = await shopping_workflow.run(
                    session=session,
                    session_id=session_id,
                    customer_id=customer_id,
                    message=payload["message"],
                    language=payload.get("language", "en"),
                    context=payload.get(
                        "context",
                        {"current_page": "chat", "previous_query": None, "cart_value": 0, "intent_history": []},
                    ),
                )
                await websocket.send_text(json.dumps(response_payload))
        except WebSocketDisconnect:
            return
        except Exception as exc:
            await websocket.send_text(
                json.dumps(
                    {
                        "response_text": f"Chat is temporarily unavailable: {exc}",
                        "intent": "error",
                        "products": [],
                        "suggested_actions": [],
                        "follow_up_questions": [],
                        "cart": None,
                        "agent_confidence": 0.0,
                        "metadata": {"error": True},
                    }
                )
            )
            await websocket.close(code=1011)
            return
