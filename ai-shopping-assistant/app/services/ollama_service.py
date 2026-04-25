import json
import re
import time
from typing import Any

import httpx
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_ollama import ChatOllama

from app.core.config import settings
from app.core.logging_config import get_logger
from app.services.litellm_service import litellm_service

logger = get_logger(__name__)


class OllamaServiceError(Exception):
    pass


class OllamaService:
    def __init__(self) -> None:
        self._llm = ChatOllama(
            model=settings.ollama_model,
            base_url=settings.ollama_base_url,
            temperature=settings.ollama_temperature,
            num_ctx=settings.ollama_num_ctx,
        )

    async def is_ready(self) -> bool:
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.get(f"{settings.ollama_base_url}/api/tags")
                response.raise_for_status()
                payload = response.json()
                models = payload.get("models", [])
                return any(model.get("name") == settings.ollama_model for model in models)
        except Exception as exc:
            logger.warning("Ollama readiness check failed", extra={"error": str(exc)})
            return False

    async def build_assistant_response(self, prompt: str, context: dict[str, Any]) -> str:
        system_prompt = (
            "You are an AI shopping assistant for a retail platform. "
            "Answer in English, be concise, and explain recommendations clearly. "
            "Use only the provided shopping context. Do not invent unavailable products or prices."
        )
        user_prompt = f"Shopping context:\n{json.dumps(context, default=str)}\n\nUser request:\n{prompt}"

        lite_response = await litellm_service.quick_complete(system_prompt, user_prompt)
        if lite_response:
            return lite_response

        started_at = time.perf_counter()
        try:
            response = await self._llm.ainvoke(
                [SystemMessage(content=system_prompt), HumanMessage(content=user_prompt)]
            )
            logger.info("Ollama response generated", extra={"latency_ms": round((time.perf_counter() - started_at) * 1000, 2)})
            return response.content if isinstance(response.content, str) else str(response.content)
        except Exception as exc:
            raise OllamaServiceError(f"Unable to generate model response: {exc}") from exc

    @staticmethod
    def extract_budget(message: str) -> int | None:
        patterns = [
            (r"(?:under|below|within|less than)\s+(?:rs\.?\s*)?(\d[\d,]*)\s*k", 1000),
            (r"budget\s+(?:of\s+)?(?:rs\.?\s*)?(\d[\d,]*)\s*k", 1000),
            (r"(?:rs\.?\s*)?(\d[\d,]*)\s*k", 1000),
            (r"(?:under|below|within|less than)\s+(?:rs\.?\s*)?(\d[\d,]*)", 1),
            (r"budget\s+(?:of\s+)?(?:rs\.?\s*)?(\d[\d,]*)", 1),
        ]
        lowered = message.lower()
        for pattern, multiplier in patterns:
            match = re.search(pattern, lowered)
            if match:
                value = int(match.group(1).replace(",", ""))
                return value * multiplier
        return None


ollama_service = OllamaService()
