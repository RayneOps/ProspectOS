from __future__ import annotations

import uuid

from app.db.session import session_scope
from app.worker.celery_app import celery_app


@celery_app.task(name="research.website", queue="research")
def research_website(run_id: str) -> None:
    from app.services.website_analysis import run_website_research

    with session_scope() as db:
        run_website_research(db, uuid.UUID(run_id))


@celery_app.task(name="research.execute", queue="research")
def research_execute(run_id: str) -> None:
    from app.services.market import execute_research

    with session_scope() as db:
        execute_research(db, uuid.UUID(run_id))
