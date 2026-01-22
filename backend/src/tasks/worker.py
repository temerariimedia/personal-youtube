"""Celery worker configuration."""

from celery import Celery

from src.core.config import settings

celery_app = Celery(
    "pvsp",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend,
    include=["src.tasks.transcode"],
)

# Celery configuration
celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_time_limit=3600,  # 1 hour hard limit
    task_soft_time_limit=3000,  # 50 minutes soft limit
    worker_prefetch_multiplier=1,  # Process one task at a time
    task_acks_late=True,  # Acknowledge after task completion
    task_reject_on_worker_lost=True,
)

# Task routing
celery_app.conf.task_routes = {
    "src.tasks.transcode.*": {"queue": "transcode"},
}
