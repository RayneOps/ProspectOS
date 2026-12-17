"""Export, retention and deletion for the current account and workspace."""
from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.deps import AuthContext, require
from app.core.errors import NotFoundError, ValidationAppError
from app.core.permissions import MANAGE_SETTINGS
from app.db.session import get_db
from app.models.assistant import AssistantTask, OutreachDraft, PipelineEvent, PipelineItem
from app.models.identity import Workspace
from app.models.intelligence import BusinessProfile, IcpDefinition, IcpVersion, KnowledgeItem
from app.models.opportunity import OpportunityReport
from app.models.outreach import Suppression
from app.models.prospecting import Company, Contact

router = APIRouter(prefix="/data", tags=["data"])
log = logging.getLogger("prospectos.data")

RETENTION = [
    {"item": "Workspace content", "default": "Kept while the account is active, until you delete it or close the account.", "enforced": "By you: delete a person, or delete a whole client workspace below."},
    {"item": "Fetched web pages", "default": "Pages are read in memory. Only short quotes and source addresses are stored as evidence.", "enforced": "Nothing to purge: full page text is not stored."},
    {"item": "Evidence and sources", "default": "Kept while the related company or person exists and deleted with it.", "enforced": "Yes (deleted together)."},
    {"item": "Do-not-contact list", "default": "Kept so a removed person is not found and contacted again.", "enforced": "Yes."},
    {"item": "Security and audit events", "default": "Target: 12 months, then delete or anonymise.", "enforced": "Not automated yet: run `python -m app.cli retention purge-audit`."},
    {"item": "Inactive accounts", "default": "Target: notice after 12 months, then deletion after 30 more days.", "enforced": "Not built. Manual operator process."},
    {"item": "Backups", "default": "Target: expire within 90 days of deletion.", "enforced": "Not applicable yet: no production deployment or backup system exists."},
]


class DeleteWorkspace(BaseModel):
    confirm_name: str


def _row(obj, skip=("raw_data",)) -> dict[str, Any]:
    out = {}
    for c in obj.__table__.columns:
        if c.key in skip:
            continue
        v = getattr(obj, c.key)
        out[c.key] = v.isoformat() if isinstance(v, datetime) else (str(v) if isinstance(v, uuid.UUID) else getattr(v, "value", v))
    return out


@router.get("/retention")
def retention(ctx: AuthContext = Depends(require(MANAGE_SETTINGS))) -> dict:
    return {"policy": RETENTION, "note": "These are product defaults, not a legal conclusion. Review the law in each country you operate in before a public launch."}


@router.get("/export")
def export_workspace(ctx: AuthContext = Depends(require(MANAGE_SETTINGS)), db: Session = Depends(get_db)) -> Response:
    """Everything in this workspace as one JSON file. Owner and Admin only, because it includes contact details."""
    import json

    def rows(model):
        return [_row(r) for r in db.query(model).filter(model.account_id == ctx.account.id, model.workspace_id == ctx.workspace.id).all()]

    icps = db.query(IcpDefinition).filter(IcpDefinition.account_id == ctx.account.id, IcpDefinition.workspace_id == ctx.workspace.id).all()
    data = {
        "exported_at": datetime.now(timezone.utc).isoformat(), "workspace": {"id": str(ctx.workspace.id), "name": ctx.workspace.name},
        "business_profiles": rows(BusinessProfile), "knowledge": rows(KnowledgeItem), "icps": [_row(i) for i in icps],
        "icp_versions": [_row(v) for i in icps for v in db.query(IcpVersion).filter(IcpVersion.icp_id == i.id).all()],
        "companies": rows(Company), "people": rows(Contact), "opportunity_reports": rows(OpportunityReport), "drafts": rows(OutreachDraft),
        "pipeline_items": rows(PipelineItem), "pipeline_history": rows(PipelineEvent), "assistant_history": rows(AssistantTask),
        "do_not_contact": rows(Suppression),
        "note": "Provider response bodies and secrets are not included.",
    }
    from app.services.audit import audit
    audit(db, ctx, "workspace.export", "workspace", ctx.workspace.id)
    db.commit()
    log.info("workspace export", extra={"workspace_id": str(ctx.workspace.id), "user_id": str(ctx.user.id)})
    return Response(content=json.dumps(data, default=str, indent=1), media_type="application/json",
                    headers={"Content-Disposition": f'attachment; filename="prospectos-{ctx.workspace.slug}.json"'})


@router.delete("/workspace/{workspace_id}", status_code=204)
def delete_workspace(workspace_id: uuid.UUID, body: DeleteWorkspace, ctx: AuthContext = Depends(require(MANAGE_SETTINGS)), db: Session = Depends(get_db)) -> Response:
    """Permanently delete a client workspace and everything in it. The default workspace cannot be deleted. This cannot be undone."""
    ws = db.query(Workspace).filter(Workspace.id == workspace_id, Workspace.account_id == ctx.account.id).first()
    if ws is None:
        raise NotFoundError("Workspace not found")
    if ws.is_default:
        raise ValidationAppError("The default workspace cannot be deleted.", code="default_workspace")
    if ws.id == ctx.workspace.id:
        raise ValidationAppError("Switch to another workspace before deleting this one.", code="current_workspace")
    if body.confirm_name.strip() != ws.name:
        raise ValidationAppError("Type the workspace name exactly to confirm.", code="confirmation_mismatch")
    log.warning("workspace deleted", extra={"workspace_id": str(ws.id), "user_id": str(ctx.user.id)})
    db.delete(ws)
    db.commit()
    return Response(status_code=204)
