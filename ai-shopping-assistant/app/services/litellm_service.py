from typing import Any

from litellm import acompletion

from app.core.config import settings
from app.core.logging_config import get_logger

logger = get_logger(__name__)


class LiteLLMService:
    async def quick_complete(self, system_prompt: str, user_prompt: str) -> str | None:
        try:
            response: Any = await acompletion(
                model=settings.litellm_model,
                api_base=settings.ollama_base_url,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=0.1,
                timeout=settings.ollama_request_timeout,
            )
            return response.choices[0].message.content
        except Exception as exc:
            logger.warning("LiteLLM completion failed", extra={"error": str(exc)})
            return None


litellm_service = LiteLLMService()
