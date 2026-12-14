from __future__ import annotations

import uuid

from fastapi import BackgroundTasks

from app.core.config import settings
from app.core.errors import DependencyUnavailableError
from app.core.logging import get_logger

logger = get_logger(__name__)


def _run_inline(task_name: str, run_id: uuid.UUID) -> None:
    from app.db.session import session_scope

    if task_name == "research.website":
        from app.services.website_analysis import run_website_research

        with session_scope() as db:
            run_website_research(db, run_id)
    elif task_name == "research.execute":
        from app.services.market import execute_research

        with session_scope() as db:
            execute_research(db, run_id)


def dispatch(task_name: str, run_id: uuid.UUID, queue: str, background: BackgroundTasks) -> None:
    """Hand a run to Celery, or run it after the response when AI_EXECUTION_MODE=inline (local development)."""
    if settings.ai_execution_mode == "inline":
        background.add_task(_run_inline, task_name, run_id)
        return
    try:
        from app.worker.celery_app import celery_app

        celery_app.send_task(task_name, args=[str(run_id)], queue=queue)
    except Exception as exc:
        logger.warning("Could not queue %s: %s", task_name, exc)
        raise DependencyUnavailableError("Background processing is unavailable. Please try again shortly.") from exc
