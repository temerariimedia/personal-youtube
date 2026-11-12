"""Shared configuration loading for microservices."""

import os
from functools import lru_cache
from typing import Optional

from pydantic_settings import BaseSettings, SettingsConfigDict


class ServiceSettings(BaseSettings):
    """Base settings for microservices."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    # Service configuration
    service_name: str = "pvsp-service"
    service_port: int = 50050
    environment: str = "development"
    debug: bool = False

    # Database
    database_url: Optional[str] = None

    # Redis
    redis_url: Optional[str] = None

    # AWS
    aws_region: str = "us-east-1"
    aws_access_key_id: Optional[str] = None
    aws_secret_access_key: Optional[str] = None
    s3_bucket_landing: Optional[str] = None
    s3_bucket_output: Optional[str] = None

    # Elasticsearch
    elasticsearch_url: Optional[str] = None

    # gRPC service endpoints
    search_service_host: str = "localhost"
    search_service_port: int = 50054
    metadata_service_host: str = "localhost"
    metadata_service_port: int = 50053
    transcode_service_host: str = "localhost"
    transcode_service_port: int = 50052
    upload_service_host: str = "localhost"
    upload_service_port: int = 50051

    # Observability
    log_level: str = "INFO"
    log_format: str = "json"  # json or console
    jaeger_endpoint: Optional[str] = None
    prometheus_port: int = 9090


@lru_cache
def get_settings() -> ServiceSettings:
    """Get cached settings instance."""
    return ServiceSettings()


settings = get_settings()
