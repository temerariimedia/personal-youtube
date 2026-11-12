from functools import lru_cache
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    # Environment
    environment: str = "development"
    debug: bool = True

    # Database
    database_url: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/pvsp"

    # Redis
    redis_url: str = "redis://localhost:6379/0"

    # AWS
    aws_access_key_id: str = ""
    aws_secret_access_key: str = ""
    aws_region: str = "us-east-1"
    s3_bucket_landing: str = "pvsp-landing"
    s3_bucket_output: str = "pvsp-output"

    # CloudFront
    cloudfront_domain: str = ""
    cloudfront_key_pair_id: str = ""
    cloudfront_private_key_path: str = ""

    # JWT
    jwt_secret_key: str = "your-super-secret-key-change-in-production"
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 30
    jwt_refresh_token_expire_days: int = 7

    # Admin
    admin_username: str = "admin"
    admin_password_hash: str = ""
    admin_totp_secret: str = ""

    # CORS
    cors_origins: List[str] = ["http://localhost:3000"]

    # Video processing
    ffmpeg_path: str = "ffmpeg"
    ffprobe_path: str = "ffprobe"
    video_qualities: List[str] = ["360p", "720p", "1080p"]

    # Observability
    log_level: str = "INFO"
    log_format: str = "json"  # json or console
    service_name: str = "pvsp-api"
    jaeger_endpoint: str | None = None
    prometheus_port: int = 9090

    @property
    def celery_broker_url(self) -> str:
        return self.redis_url

    @property
    def celery_result_backend(self) -> str:
        return self.redis_url


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
