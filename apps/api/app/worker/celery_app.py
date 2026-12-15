from __future__ import annotations

import sys

from celery import Celery
from celery.signals import setup_logging
from kombu import Queue

from app.core.config import settings
from app.core.logging import configure_logging

celery_app = Celery(
    "prospectos_worker",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend,
    include=["app.worker.tasks"],
)

queues = [
    Queue(q.strip(), routing_key=q.strip())
    for q in settings.celery_queues.split(",")
    if q.strip()
]

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_queues=queues,
    task_default_queue="default",
    task_always_eager=settings.celery_task_always_eager,
    task_time_limit=settings.celery_task_time_limit,
    task_soft_time_limit=settings.celery_task_soft_time_limit,
    worker_concurrency=settings.celery_worker_concurrency,
    # Fail quickly when the broker is down, so the API can report it instead of hanging.
    broker_connection_timeout=3,
    task_publish_retry_policy={"max_retries": 2, "interval_start": 0, "interval_step": 0.5},
)

# Celery's default prefork pool does not work on Windows (PermissionError). Linux keeps prefork.
if sys.platform == "win32":
    celery_app.conf.worker_pool = "solo"


@setup_logging.connect
def _use_application_logging(**_: object) -> None:
    configure_logging()
