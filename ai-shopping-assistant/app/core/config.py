from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = Field(default="AI Shopping Assistant API", alias="APP_NAME")
    app_env: str = Field(default="development", alias="APP_ENV")
    app_version: str = Field(default="1.0.0", alias="APP_VERSION")
    app_host: str = Field(default="0.0.0.0", alias="APP_HOST")
    app_port: int = Field(default=8000, alias="APP_PORT")
    log_level: str = Field(default="INFO", alias="LOG_LEVEL")
    enable_docs: bool = Field(default=True, alias="ENABLE_DOCS")
    allowed_origins_raw: str = Field(default="http://localhost:3000", alias="ALLOWED_ORIGINS")
    frontend_url: str = Field(default="http://localhost:3000", alias="FRONTEND_URL")

    jwt_secret_key: str = Field(default="change-this-secret-key", alias="JWT_SECRET_KEY")
    jwt_algorithm: str = Field(default="HS256", alias="JWT_ALGORITHM")
    access_token_expire_minutes: int = Field(default=720, alias="ACCESS_TOKEN_EXPIRE_MINUTES")

    database_url: str = Field(
        default="postgresql+asyncpg://postgres:postgres@localhost:5432/shopping_assistant",
        alias="DATABASE_URL",
    )
    redis_url: str = Field(default="redis://localhost:6379/0", alias="REDIS_URL")
    mongo_url: str = Field(default="mongodb://localhost:27017", alias="MONGO_URL")
    mongo_db: str = Field(default="shopping_assistant", alias="MONGO_DB")

    ollama_base_url: str = Field(default="http://localhost:11434", alias="OLLAMA_BASE_URL")
    ollama_model: str = Field(default="llama3.1:8b", alias="OLLAMA_MODEL")
    ollama_temperature: float = Field(default=0.2, alias="OLLAMA_TEMPERATURE")
    ollama_num_ctx: int = Field(default=4096, alias="OLLAMA_NUM_CTX")
    ollama_request_timeout: int = Field(default=60, alias="OLLAMA_REQUEST_TIMEOUT")
    litellm_model: str = Field(default="ollama/llama3.1:8b", alias="LITELLM_MODEL")
    vector_top_k: int = Field(default=6, alias="VECTOR_TOP_K")
    max_dynamic_discount_percent: int = Field(default=18, alias="MAX_DYNAMIC_DISCOUNT_PERCENT")
    bootstrap_sample_data: bool = Field(default=True, alias="BOOTSTRAP_SAMPLE_DATA")

    # Phase 3 – Voice I/O
    whisper_model_size: str = Field(default="base", alias="WHISPER_MODEL_SIZE")
    voice_enabled: bool = Field(default=True, alias="VOICE_ENABLED")

    # Phase 4 – Personalisation & A/B
    behavior_tracking_enabled: bool = Field(default=True, alias="BEHAVIOR_TRACKING_ENABLED")
    ab_testing_enabled: bool = Field(default=True, alias="AB_TESTING_ENABLED")
    bundle_max_suggestions: int = Field(default=3, alias="BUNDLE_MAX_SUGGESTIONS")
    abandoned_cart_timeout_minutes: int = Field(default=30, alias="ABANDONED_CART_TIMEOUT_MINUTES")

    # Phase 5 – Advanced features
    competitor_monitoring_enabled: bool = Field(default=True, alias="COMPETITOR_MONITORING_ENABLED")
    inventory_low_stock_threshold_days: int = Field(default=7, alias="INVENTORY_LOW_STOCK_THRESHOLD_DAYS")
    image_search_enabled: bool = Field(default=True, alias="IMAGE_SEARCH_ENABLED")
    clip_model: str = Field(default="openai/clip-vit-base-patch32", alias="CLIP_MODEL")

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    @property
    def allowed_origins(self) -> list[str]:
        return [item.strip() for item in self.allowed_origins_raw.split(",") if item.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
