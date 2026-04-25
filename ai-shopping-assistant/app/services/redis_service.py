from __future__ import annotations

import json
from typing import Any

from redis.asyncio import Redis

from app.core.config import settings

_SESSION_TTL = 3600        # 1 h per session
_HISTORY_TTL = 86400 * 7   # 7 days conversation memory
_BEHAVIOR_TTL = 86400 * 30  # 30 days behavior window


class RedisService:
    def __init__(self) -> None:
        try:
            self.client = Redis.from_url(settings.redis_url, decode_responses=True)
            self._use_mock = False
        except Exception:
            # Fallback to mock if Redis is not available
            from app.services.redis_service_mock import MockRedisService
            self.client = MockRedisService()  # type: ignore
            self._use_mock = True

    # --- health ---
    async def ping(self) -> bool:
        try:
            return bool(await self.client.ping())
        except Exception:
            return False

    # --- session context (latest response snapshot) ---
    async def set_session_context(self, session_id: str, payload: str) -> None:
        await self.client.setex(f"session:{session_id}", _SESSION_TTL, payload)

    async def get_session_context(self, session_id: str) -> str | None:
        return await self.client.get(f"session:{session_id}")

    # --- cross-session conversation memory ---
    async def append_conversation_turn(
        self,
        customer_id: str,
        role: str,
        content: str,
        extra: dict[str, Any] | None = None,
    ) -> None:
        """Append a single turn to the customer's long-term memory list."""
        key = f"memory:{customer_id}"
        turn = json.dumps({"role": role, "content": content, **(extra or {})})
        await self.client.rpush(key, turn)
        await self.client.expire(key, _HISTORY_TTL)
        # keep only last 50 turns to avoid unbounded growth
        await self.client.ltrim(key, -50, -1)

    async def get_conversation_memory(self, customer_id: str, last_n: int = 10) -> list[dict[str, Any]]:
        key = f"memory:{customer_id}"
        raw = await self.client.lrange(key, -last_n, -1)
        turns: list[dict[str, Any]] = []
        for item in raw:
            try:
                turns.append(json.loads(item))
            except json.JSONDecodeError:
                pass
        return turns

    async def clear_conversation_memory(self, customer_id: str) -> None:
        await self.client.delete(f"memory:{customer_id}")

    # --- inferred preferences (cross-session personalisation) ---
    async def update_preference(self, customer_id: str, key: str, value: str) -> None:
        pref_key = f"prefs:{customer_id}"
        await self.client.hset(pref_key, key, value)
        await self.client.expire(pref_key, _BEHAVIOR_TTL)

    async def get_preferences(self, customer_id: str) -> dict[str, str]:
        return await self.client.hgetall(f"prefs:{customer_id}") or {}

    # --- demand counters ---
    async def increment_product_view(self, product_id: str) -> int:
        key = f"demand:views:{product_id}"
        count = await self.client.incr(key)
        await self.client.expire(key, 86400)  # reset daily
        return count

    async def increment_product_purchase(self, product_id: str) -> int:
        key = f"demand:purchases:{product_id}"
        count = await self.client.incr(key)
        await self.client.expire(key, 86400)
        return count

    async def get_demand_data(self, product_ids: list[str]) -> dict[str, dict[str, int]]:
        result: dict[str, dict[str, int]] = {}
        for pid in product_ids:
            views = await self.client.get(f"demand:views:{pid}")
            purchases = await self.client.get(f"demand:purchases:{pid}")
            result[pid] = {
                "views": int(views or 0),
                "purchases": int(purchases or 0),
            }
        return result

    # --- A/B variant assignment ---
    async def get_ab_variant(self, customer_id: str, experiment: str) -> str | None:
        return await self.client.get(f"ab:{experiment}:{customer_id}")

    async def set_ab_variant(self, customer_id: str, experiment: str, variant: str) -> None:
        await self.client.setex(f"ab:{experiment}:{customer_id}", 86400 * 14, variant)

    # --- abandoned cart tracking ---
    async def mark_cart_activity(self, customer_id: str) -> None:
        await self.client.setex(f"cart_active:{customer_id}", 1800, "1")  # 30-min window

    async def is_cart_abandoned(self, customer_id: str) -> bool:
        exists = await self.client.exists(f"cart_active:{customer_id}")
        return exists == 0


redis_service = RedisService()
