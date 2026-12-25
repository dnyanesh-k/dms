"""Celery application configuration."""

import os

from celery import Celery

celery_app = Celery(
    "dms",
    broker=os.getenv("REDIS_URL", "redis://localhost:6379/0"),
    include=["dms.tasks.ingestion"],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1,
    broker_connection_retry_on_startup=True,
    task_track_started=True,
)