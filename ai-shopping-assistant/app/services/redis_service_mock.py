"""Mock Redis service for development without Redis server."""
from __future__ import annotations

import json
from typing import Any
from datetime import datetime, timedelta


class MockRedisService:
    """In-memory mock of Redis service for development."""
    
    def __init__(self) -> None:
        self._data: dict[str, Any] = {}
        self._expiry: dict[str, datetime] = {}
        self._lists: dict[str, list[str]] = {}
        self._hashes: dict[str, dict[str, str]] = {}

    def _is_expired(self, key: str) -> bool:
        if key in self._expiry:
            return datetime.now() > self._expiry[key]
        return False

    def _clean_expired(self, key: str) -> None:
        if self._is_expired(key):
            self._data.pop(key, None)
            self._expiry.pop(key, None)
            self._lists.pop(key, None)
            self._hashes.pop(key, None)

    # --- health ---
    async def ping(self) -> bool:
        return True

    # --- session context ---
    async def setex(self, key: str, ttl: int, value: str) -> None:
        self._data[key] = value
        self._expiry[key] = datetime.now() + timedelta(seconds=ttl)

    async def set_session_context(self, session_id: str, payload: str) -> None:
        await self.setex(f"session:{session_id}", 3600, payload)

    async def get(self, key: str) -> str | None:
        self._clean_expired(key)
        return self._data.get(key)

    async def get_session_context(self, session_id: str) -> str | None:
        return await self.get(f"session:{session_id}")

    # --- conversation memory ---
    async def rpush(self, key: str, value: str) -> None:
        if key not in self._lists:
            self._lists[key] = []
        self._lists[key].append(value)

    async def expire(self, key: str, ttl: int) -> None:
        self._expiry[key] = datetime.now() + timedelta(seconds=ttl)

    async def ltrim(self, key: str, start: int, end: int) -> None:
        if key in self._lists:
            self._lists[key] = self._lists[key][start:end+1 if end != -1 else None]

    async def append_conversation_turn(
        self,
        customer_id: str,
        role: str,
        content: str,
        extra: dict[str, Any] | None = None,
    ) -> None:
        key = f"memory:{customer_id}"
        turn = json.dumps({"role": role, "content": content, **(extra or {})})
        await self.rpush(key, turn)
        await self.expire(key, 86400 * 7)
        await self.ltrim(key, -50, -1)

    async def lrange(self, key: str, start: int, end: int) -> list[str]:
        self._clean_expired(key)
        if key not in self._lists:
            return []
        return self._lists[key][start:end+1 if end != -1 else None]

    async def get_conversation_memory(self, customer_id: str, last_n: int = 10) -> list[dict[str, Any]]:
        key = f"memory:{customer_id}"
        raw = await self.lrange(key, -last_n, -1)
        turns: list[dict[str, Any]] = []
        for item in raw:
            try:
                turns.append(json.loads(item))
            except json.JSONDecodeError:
                pass
        return turns

    async def delete(self, key: str) -> None:
        self._data.pop(key, None)
        self._expiry.pop(key, None)
        self._lists.pop(key, None)
        self._hashes.pop(key, None)

    async def clear_conversation_memory(self, customer_id: str) -> None:
        await self.delete(f"memory:{customer_id}")

    # --- preferences ---
    async def hset(self, key: str, field: str, value: str) -> None:
        if key not in self._hashes:
            self._hashes[key] = {}
        self._hashes[key][field] = value

    async def hgetall(self, key: str) -> dict[str, str]:
        self._clean_expired(key)
        return self._hashes.get(key, {})

    async def update_preference(self, customer_id: str, key: str, value: str) -> None:
        pref_key = f"prefs:{customer_id}"
        await self.hset(pref_key, key, value)
        await self.expire(pref_key, 86400 * 30)

    async def get_preferences(self, customer_id: str) -> dict[str, str]:
        return await self.hgetall(f"prefs:{customer_id}")

    # --- demand counters ---
    async def incr(self, key: str) -> int:
        current = int(self._data.get(key, 0))
        current += 1
        self._data[key] = str(current)
        return current

    async def increment_product_view(self, product_id: str) -> int:
        key = f"demand:views:{product_id}"
        count = await self.incr(key)
        await self.expire(key, 86400)
        return count

    async def increment_product_purchase(self, product_id: str) -> int:
        key = f"demand:purchases:{product_id}"
        count = await self.incr(key)
        await self.expire(key, 86400)
        return count

    async def get_demand_data(self, product_ids: list[str]) -> dict[str, dict[str, int]]:
        result: dict[str, dict[str, int]] = {}
        for pid in product_ids:
            views = await self.get(f"demand:views:{pid}")
            purchases = await self.get(f"demand:purchases:{pid}")
            result[pid] = {
                "views": int(views or 0),
                "purchases": int(purchases or 0),
            }
        return result

    # --- A/B testing ---
    async def get_ab_variant(self, customer_id: str, experiment: str) -> str | None:
        return await self.get(f"ab:{experiment}:{customer_id}")

    async def set_ab_variant(self, customer_id: str, experiment: str, variant: str) -> None:
        await self.setex(f"ab:{experiment}:{customer_id}", 86400 * 14, variant)

    # --- cart tracking ---
    async def mark_cart_activity(self, customer_id: str) -> None:
        await self.setex(f"cart_active:{customer_id}", 1800, "1")

    async def exists(self, key: str) -> int:
        self._clean_expired(key)
        return 1 if key in self._data else 0

    async def is_cart_abandoned(self, customer_id: str) -> bool:
        exists = await self.exists(f"cart_active:{customer_id}")
        return exists == 0


# Create mock instance
redis_service = MockRedisService()
