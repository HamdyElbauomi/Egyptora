"""App settings, read from environment variables or the .env file.

Owner: Person 1 (shared — ask before changing).
"""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "Egyptora API"
    environment: str = "dev"  # dev | test | prod

    database_url: str = "postgresql+psycopg://egyptora:egyptora@localhost:5433/egyptora"
    # Read-only user for running AI-generated SQL (Person 5). Falls back to the main URL in dev.
    readonly_database_url: str | None = None

    jwt_secret: str = "dev-only-secret-change-me-in-.env-0123456789"
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 30
    refresh_token_days: int = 14

    # When true, every AI function returns fixed sample data instead of calling a model.
    ai_mock: bool = True
    # Exposes /ai/* routes in Swagger so AI owners can test their piece directly.
    expose_ai_routes: bool = True
    # Language model for chat, hotel search and place Q&A, through any OpenAI-compatible API (OpenRouter by default).
    # Used when use_llm is true and a key is set; on any model error the rule-based version answers instead.
    use_llm: bool = False
    llm_api_key: str | None = None
    llm_base_url: str = "https://openrouter.ai/api/v1"
    llm_model: str = "nvidia/nemotron-3.5-super-vl:free"
    llm_timeout_seconds: float = 25.0
    # Reasoning models (like Nemotron) think before answering; for these short JSON tasks that only adds
    # latency and can use up the token budget, so it is off unless turned on.
    llm_reasoning: bool = False
    scan_confidence_threshold: float = 0.6
    # Monument recognition sends the photo to a vision model (empty = llm_model, which reads images).
    llm_vision_model: str | None = None
    # Embeddings for retrieval (RAG) over places' verified info. Without them, retrieval matches words.
    embedding_model: str = "nvidia/nemotron-3.5-embed-8b:free"
    use_embeddings: bool = True

    @property
    def llm_ready(self) -> bool:
        return self.use_llm and bool(self.llm_api_key)

    # Where travelers land after paying, and where the payment provider sends its callbacks.
    frontend_url: str = "http://localhost:5173"
    public_api_url: str = "http://localhost:8000"

    # Payments. "fake" walks through the whole flow without real money (a test card page in the app).
    # "paymob" is used only when its keys are set too; without them the fake provider answers.
    payment_provider: str = "fake"  # fake | paymob
    paymob_base_url: str = "https://accept.paymob.com"
    paymob_secret_key: str | None = None
    paymob_public_key: str | None = None
    paymob_integration_id: int | None = None  # the card integration id from the Paymob dashboard
    paymob_hmac_secret: str | None = None

    @property
    def paymob_ready(self) -> bool:
        return self.payment_provider == "paymob" and all(
            (self.paymob_secret_key, self.paymob_public_key, self.paymob_integration_id, self.paymob_hmac_secret)
        )

    # Email. Without smtp_host, emails are written to the log instead of being sent.
    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_user: str | None = None
    smtp_password: str | None = None
    mail_from: str = "Egyptora <no-reply@egyptora.dev>"

    upload_dir: str = "uploads"
    cors_origins: list[str] = ["http://localhost:3000", "http://localhost:5173"]


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
