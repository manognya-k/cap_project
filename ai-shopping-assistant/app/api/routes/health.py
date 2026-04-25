from fastapi import APIRouter

from app.core.config import settings
from app.db.session import check_db_health
from app.schemas.health import HealthLiveResponse, HealthReadyResponse
from app.services.conversation_service import conversation_log_service
from app.services.ollama_service import ollama_service
from app.services.redis_service import redis_service

router = APIRouter(tags=["health"])


@router.get("/health/live", response_model=HealthLiveResponse)
async def live_check() -> HealthLiveResponse:
    return HealthLiveResponse(status="ok", service=settings.app_name)


@router.get("/health/ready", response_model=HealthReadyResponse)
async def readiness_check() -> HealthReadyResponse:
    database_ready = await check_db_health()
    redis_ready = await redis_service.ping()
    mongo_ready = await conversation_log_service.ping()
    ollama_ready = await ollama_service.is_ready()

    dependencies = {
        "postgres": "ok" if database_ready else "unavailable",
        "redis": "ok" if redis_ready else "unavailable",
        "mongo": "ok" if mongo_ready else "unavailable",
        "ollama": "ok" if ollama_ready else "unavailable",
    }
    return HealthReadyResponse(
        status="ok" if all(status == "ok" for status in dependencies.values()) else "degraded",
        service=settings.app_name,
        dependencies=dependencies,
    )
