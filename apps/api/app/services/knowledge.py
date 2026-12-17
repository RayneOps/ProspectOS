from __future__ import annotations

import hashlib
import re
import uuid
from datetime import datetime, timezone
from urllib.parse import urlsplit

from sqlalchemy.orm import Session

from app.ai.structured import untrusted
from app.core.config import settings
from app.core.deps import AuthContext
from app.core.errors import ConflictError, NotFoundError, ValidationAppError
from app.models.intelligence import KnowledgeItem
from app.schemas.knowledge import KnowledgeCreate, KnowledgeDetail, KnowledgeOut, KnowledgeUpdate
from app.services.quota import ensure_beta_approved
from app.services.web_fetch import fetch_page, normalise_url
from app.services.website_analysis import parse_page

_PROMPT_BUDGET = 8000


def _hash(text: str) -> str:
    return hashlib.sha256(re.sub(r"\s+", " ", text).strip().lower().encode("utf-8")).hexdigest()


def to_out(item: KnowledgeItem) -> KnowledgeOut:
    return KnowledgeOut(
        id=item.id, kind=item.kind, title=item.title, preview=item.content[:240], char_count=len(item.content),
        source_url=item.source_url, source_name=item.source_name, retrieved_at=item.retrieved_at,
        created_at=item.created_at,
    )


def to_detail(item: KnowledgeItem) -> KnowledgeDetail:
    return KnowledgeDetail(**to_out(item).model_dump(), content=item.content)


def _own(db: Session, ctx: AuthContext):
    return db.query(KnowledgeItem).filter(
        KnowledgeItem.account_id == ctx.account.id, KnowledgeItem.workspace_id == ctx.workspace.id)


def list_items(db: Session, ctx: AuthContext) -> list[KnowledgeItem]:
    return _own(db, ctx).order_by(KnowledgeItem.created_at.desc()).all()


def get_item(db: Session, ctx: AuthContext, item_id: uuid.UUID) -> KnowledgeItem:
    item = _own(db, ctx).filter(KnowledgeItem.id == item_id).first()
    if item is None:
        raise NotFoundError("Knowledge item not found")
    return item


def _clean_text(text: str) -> str:
    # Plain text only: drop NUL and other control characters that can break storage or display.
    return re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", text).strip()


def create_item(db: Session, ctx: AuthContext, body: KnowledgeCreate) -> KnowledgeItem:
    if _own(db, ctx).count() >= settings.knowledge_max_items:
        raise ConflictError(
            f"This workspace already holds {settings.knowledge_max_items} knowledge items. Remove one to add another.",
            code="knowledge_limit",
        )
    source_url = source_name = None
    retrieved_at = None
    if body.kind == "url":
        ensure_beta_approved(ctx)  # reading the web is a gated action
        url = normalise_url(body.url or "")
        page = fetch_page(url)  # SSRF-checked and robots.txt-aware
        parsed = parse_page(page.final_url, page.text, max_chars=settings.knowledge_max_chars)
        content = "\n".join(x for x in (parsed.description, " | ".join(parsed.headings[:20]), parsed.text) if x)
        title = (body.title or parsed.title or urlsplit(page.final_url).hostname or url).strip()
        source_url, retrieved_at = page.final_url, datetime.now(timezone.utc)
    else:
        content = body.content or ""
        title = (body.title or body.filename or "").strip()
        if body.kind == "file":
            source_name = (body.filename or "").strip()[:240] or None
    content = _clean_text(content)[: settings.knowledge_max_chars]
    if not content:
        raise ValidationAppError("There is no text to save", code="empty_content")
    if not title:
        title = content[:60]
    digest = _hash(content)
    if _own(db, ctx).filter(KnowledgeItem.content_hash == digest).first():
        raise ConflictError("This text is already in your knowledge directory", code="knowledge_exists")
    item = KnowledgeItem(
        account_id=ctx.account.id, workspace_id=ctx.workspace.id, kind=body.kind, title=title[:240],
        content=content, content_hash=digest, source_url=source_url, source_name=source_name,
        retrieved_at=retrieved_at, created_by_user_id=ctx.user.id,
    )
    db.add(item)
    db.commit()
    return item


def update_item(db: Session, ctx: AuthContext, item: KnowledgeItem, body: KnowledgeUpdate) -> KnowledgeItem:
    if body.content is not None:
        if item.kind == "url":
            raise ValidationAppError("Text read from a web page cannot be edited; add your own note instead",
                                     code="not_editable")
        content = _clean_text(body.content)[: settings.knowledge_max_chars]
        digest = _hash(content)
        clash = _own(db, ctx).filter(KnowledgeItem.content_hash == digest, KnowledgeItem.id != item.id).first()
        if clash:
            raise ConflictError("This text is already in your knowledge directory", code="knowledge_exists")
        item.content, item.content_hash = content, digest
    if body.title is not None:
        item.title = body.title.strip()
    db.commit()
    return item


def knowledge_block(db: Session, *, account_id: uuid.UUID, workspace_id: uuid.UUID) -> str:
    """The workspace's knowledge as one delimited block for a prompt, within a fixed size budget.

    The material came from the user or from web pages they pointed to, so it is marked as untrusted data.
    """
    items = (
        db.query(KnowledgeItem)
        .filter(KnowledgeItem.account_id == account_id, KnowledgeItem.workspace_id == workspace_id)
        .order_by(KnowledgeItem.created_at.desc())
        .limit(settings.knowledge_max_items)
        .all()
    )
    if not items:
        return ""
    share = max(500, _PROMPT_BUDGET // len(items))
    parts = [f"[{item.kind}] {item.title}: {item.content[:share]}" for item in items]
    return "\n\nMaterial the user supplied about their business:\n" + untrusted("\n\n".join(parts))
