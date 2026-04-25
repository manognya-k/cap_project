from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import ORJSONResponse
from fastapi.middleware.cors import CORSMiddleware
from prometheus_fastapi_instrumentator import Instrumentator
from slowapi import Limiter
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from slowapi.util import get_remote_address

from app.api.routes.analytics import router as analytics_router
from app.api.routes.auth import router as auth_router
from app.api.routes.cart import router as cart_router
from app.api.routes.chat import router as chat_router
from app.api.routes.health import router as health_router
from app.api.routes.products import router as products_router
from app.api.routes.voice import router as voice_router
from app.core.config import settings
from app.core.logging_config import configure_logging, get_logger
from app.db.seed import seed_database
from app.db.session import AsyncSessionLocal, init_db
from app.services.vector_service import vector_service

configure_logging()
logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(application: FastAPI):
    logger.info("Starting application", extra={"app_name": settings.app_name, "env": settings.app_env})
    await init_db()
    async with AsyncSessionLocal() as session:
        if settings.bootstrap_sample_data:
            await seed_database(session)
        await vector_service.refresh_index(session)
    yield
    logger.info("Shutting down application", extra={"app_name": settings.app_name})


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    docs_url="/docs" if settings.enable_docs else None,
    redoc_url="/redoc" if settings.enable_docs else None,
    lifespan=lifespan,
    default_response_class=ORJSONResponse,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)
app.state.limiter = Limiter(key_func=get_remote_address)
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
app.add_middleware(SlowAPIMiddleware)

app.include_router(auth_router, prefix="/api/v1")
app.include_router(products_router, prefix="/api/v1")
app.include_router(cart_router, prefix="/api/v1")
app.include_router(health_router, prefix="/api/v1")
app.include_router(chat_router, prefix="/api/v1")
app.include_router(voice_router, prefix="/api/v1")        # Phase 3
app.include_router(analytics_router, prefix="/api/v1")    # Phase 5
Instrumentator().instrument(app).expose(app, endpoint="/metrics")


@app.get("/", tags=["root"])
async def root() -> dict:
    return {
        "message": "AI Shopping Assistant API is running",
        "version": settings.app_version,
        "environment": settings.app_env,
        "features": [
            "multi-agent-workflow",
            "dynamic-pricing",
            "voice-io",
            "session-memory",
            "behavior-learning",
            "bundle-recommendations",
            "ab-testing",
            "competitor-monitoring",
            "inventory-forecasting",
            "image-search",
            "analytics-dashboard",
        ],
    }
