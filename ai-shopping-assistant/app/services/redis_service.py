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
        from app.services.redis_service_mock import MockRedisService

        self._mock = MockRedisService()
        try:
            self.client = Redis.from_url(settings.redis_url, decode_responses=True)
            self._use_mock = False
        except Exception:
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
        try:
            await self.client.setex(f"session:{session_id}", _SESSION_TTL, payload)
        except Exception:
            await self._mock.set_session_context(session_id, payload)

    async def get_session_context(self, session_id: str) -> str | None:
        try:
            return await self.client.get(f"session:{session_id}")
        except Exception:
            return await self._mock.get_session_context(session_id)

    # --- cross-session conversation memory ---
    async def append_conversation_turn(
        self,
        customer_id: str,
        role: str,
        content: str,
        extra: dict[str, Any] | None = None,
    ) -> None:
        """Append a single turn to the customer's long-term memory list."""
        try:
            key = f"memory:{customer_id}"
            turn = json.dumps({"role": role, "content": content, **(extra or {})})
            await self.client.rpush(key, turn)
            await self.client.expire(key, _HISTORY_TTL)
            await self.client.ltrim(key, -50, -1)
        except Exception:
            await self._mock.append_conversation_turn(customer_id, role, content, extra)

    async def get_conversation_memory(self, customer_id: str, last_n: int = 10) -> list[dict[str, Any]]:
        try:
            key = f"memory:{customer_id}"
            raw = await self.client.lrange(key, -last_n, -1)
            turns: list[dict[str, Any]] = []
            for item in raw:
                try:
                    turns.append(json.loads(item))
                except json.JSONDecodeError:
                    pass
            return turns
        except Exception:
            return await self._mock.get_conversation_memory(customer_id, last_n)

    async def clear_conversation_memory(self, customer_id: str) -> None:
        try:
            await self.client.delete(f"memory:{customer_id}")
        except Exception:
            await self._mock.clear_conversation_memory(customer_id)

    # --- inferred preferences (cross-session personalisation) ---
    async def update_preference(self, customer_id: str, key: str, value: str) -> None:
        try:
            pref_key = f"prefs:{customer_id}"
            await self.client.hset(pref_key, key, value)
            await self.client.expire(pref_key, _BEHAVIOR_TTL)
        except Exception:
            await self._mock.update_preference(customer_id, key, value)

    async def get_preferences(self, customer_id: str) -> dict[str, str]:
        try:
            return await self.client.hgetall(f"prefs:{customer_id}") or {}
        except Exception:
            return await self._mock.get_preferences(customer_id)

    # --- demand counters ---
    async def increment_product_view(self, product_id: str) -> int:
        try:
            key = f"demand:views:{product_id}"
            count = await self.client.incr(key)
            await self.client.expire(key, 86400)
            return count
        except Exception:
            return await self._mock.increment_product_view(product_id)

    async def increment_product_purchase(self, product_id: str) -> int:
        try:
            key = f"demand:purchases:{product_id}"
            count = await self.client.incr(key)
            await self.client.expire(key, 86400)
            return count
        except Exception:
            return await self._mock.increment_product_purchase(product_id)

    async def get_demand_data(self, product_ids: list[str]) -> dict[str, dict[str, int]]:
        try:
            result: dict[str, dict[str, int]] = {}
            for pid in product_ids:
                views = await self.client.get(f"demand:views:{pid}")
                purchases = await self.client.get(f"demand:purchases:{pid}")
                result[pid] = {
                    "views": int(views or 0),
                    "purchases": int(purchases or 0),
                }
            return result
        except Exception:
            return await self._mock.get_demand_data(product_ids)

    # --- A/B variant assignment ---
    async def get_ab_variant(self, customer_id: str, experiment: str) -> str | None:
        try:
            return await self.client.get(f"ab:{experiment}:{customer_id}")
        except Exception:
            return await self._mock.get_ab_variant(customer_id, experiment)

    async def set_ab_variant(self, customer_id: str, experiment: str, variant: str) -> None:
        try:
            await self.client.setex(f"ab:{experiment}:{customer_id}", 86400 * 14, variant)
        except Exception:
            await self._mock.set_ab_variant(customer_id, experiment, variant)

    # --- abandoned cart tracking ---
    async def mark_cart_activity(self, customer_id: str) -> None:
        try:
            await self.client.setex(f"cart_active:{customer_id}", 1800, "1")
        except Exception:
            await self._mock.mark_cart_activity(customer_id)

    async def is_cart_abandoned(self, customer_id: str) -> bool:
        try:
            exists = await self.client.exists(f"cart_active:{customer_id}")
            return exists == 0
        except Exception:
            return await self._mock.is_cart_abandoned(customer_id)


redis_service = RedisService()
