from datetime import datetime, timezone

from motor.motor_asyncio import AsyncIOMotorClient

from app.core.config import settings


class MockConversationLogService:
    """In-memory mock for MongoDB conversation logs."""
    
    def __init__(self) -> None:
        self._logs: list[dict] = []

    async def ping(self) -> bool:
        return True

    async def write_log(
        self,
        session_id: str,
        customer_id: str,
        user_message: str,
        assistant_message: str,
        intent: str,
        product_ids: list[str],
    ) -> None:
        self._logs.append({
            "session_id": session_id,
            "customer_id": customer_id,
            "user_message": user_message,
            "assistant_message": assistant_message,
            "intent": intent,
            "product_ids": product_ids,
            "created_at": datetime.now(timezone.utc).isoformat(),
        })

    async def get_history(self, session_id: str) -> list[dict]:
        return [log for log in self._logs if log["session_id"] == session_id]


class ConversationLogService:
    def __init__(self) -> None:
        try:
            self.client = AsyncIOMotorClient(settings.mongo_url, serverSelectionTimeoutMS=2000)
            self.database = self.client[settings.mongo_db]
            self.collection = self.database["conversation_logs"]
            self._use_mock = False
        except Exception:
            # Fallback to mock if MongoDB is not available
            self._mock = MockConversationLogService()
            self._use_mock = True

    async def ping(self) -> bool:
        if self._use_mock:
            return await self._mock.ping()
        try:
            await self.client.admin.command("ping")
            return True
        except Exception:
            return False

    async def write_log(
        self,
        session_id: str,
        customer_id: str,
        user_message: str,
        assistant_message: str,
        intent: str,
        product_ids: list[str],
    ) -> None:
        if self._use_mock:
            return await self._mock.write_log(
                session_id, customer_id, user_message, assistant_message, intent, product_ids
            )
        try:
            await self.collection.insert_one(
                {
                    "session_id": session_id,
                    "customer_id": customer_id,
                    "user_message": user_message,
                    "assistant_message": assistant_message,
                    "intent": intent,
                    "product_ids": product_ids,
                    "created_at": datetime.now(timezone.utc).isoformat(),
                }
            )
        except Exception:
            return

    async def get_history(self, session_id: str) -> list[dict]:
        if self._use_mock:
            return await self._mock.get_history(session_id)
        try:
            cursor = self.collection.find({"session_id": session_id}).sort("created_at", 1)
            return [document async for document in cursor]
        except Exception:
            return []


conversation_log_service = ConversationLogService()
