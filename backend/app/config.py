from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    # Database
    database_url: str = "postgresql+asyncpg://receiptsai:receiptsai@localhost:5432/receiptsai"

    # Redis
    redis_url: str = "redis://localhost:6379/0"

    # JWT
    jwt_secret_key: str = "change-me"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 30

    # Square
    square_application_id: str = ""
    square_application_secret: str = ""
    square_environment: str = "sandbox"
    square_webhook_signature_key: str = ""

    # AWS S3
    aws_region: str = "us-east-1"
    aws_access_key_id: str | None = None
    aws_secret_access_key: str | None = None
    s3_bucket_name: str = "nfcreceiptsai"

    # App
    app_base_url: str = "https://receiptsai.app"
    encryption_key: str = "change-me-32-byte-base64-key"

    model_config = {"env_file": ".env", "extra": "ignore"}

    @property
    def square_base_url(self) -> str:
        if self.square_environment == "production":
            return "https://connect.squareup.com"
        return "https://connect.squareupsandbox.com"


@lru_cache
def get_settings() -> Settings:
    return Settings()
