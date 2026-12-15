from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.ai.structured import UNTRUSTED_RULE, ai_configured, record_ai_usage, structured_completion, untrusted
from app.core.deps import AuthContext
from app.core.errors import AppError, NotFoundError, ProviderNotConfiguredError
from app.models.enums import IcpStatus, ResearchType, RunStatus
from app.models.intelligence import (
    BusinessProfile, Competitor, IcpDefinition, IcpVersion, MarketSegment, ResearchFinding, ResearchRun,
)
from app.schemas.market import IcpContent
from app.services.market import business_context

_SYSTEM = (
    "You draft an Ideal Customer Profile (ICP) for a business from the information provided only. It is a "
    "hypothesis for a human to review. Do not state statistics or market sizes. Reply with one JSON object: "
    '{"name": str, "summary": str, "industries": [str], "company_sizes": [str], "regions": [str], '
    '"buyer_roles": [str], "pain_points": [str], "buying_triggers": [str], "exclusions": [str], "rationale": str, '
    '"evidence_used": [str]}. '
    "The rationale must say which provided facts the choices rest on. evidence_used lists the labels (for example F2) "
    "of only those website findings you actually relied on; use an empty list if none."
) + UNTRUSTED_RULE


def get_icp(db: Session, ctx: AuthContext, icp_id: uuid.UUID) -> IcpDefinition:
    icp = (
        db.query(IcpDefinition)
        .filter(IcpDefinition.id == icp_id, IcpDefinition.account_id == ctx.account.id,
                IcpDefinition.workspace_id == ctx.workspace.id)
        .first()
    )
    if icp is None:
        raise NotFoundError("ICP not found")
    return icp


def current_version(db: Session, icp: IcpDefinition) -> IcpVersion | None:
    return (
        db.query(IcpVersion)
        .filter(IcpVersion.icp_id == icp.id, IcpVersion.version_number == icp.current_version_number)
        .first()
    )


def create_icp(db: Session, ctx: AuthContext, *, name: str, description: str | None, content: IcpContent,
               rationale: str | None = None, evidence: list[str] | None = None) -> IcpDefinition:
    icp = IcpDefinition(
        account_id=ctx.account.id, workspace_id=ctx.workspace.id, name=name.strip(), description=description,
        status=IcpStatus.DRAFT, current_version_number=1, created_by_user_id=ctx.user.id,
    )
    db.add(icp)
    db.flush()
    db.add(IcpVersion(
        account_id=ctx.account.id, workspace_id=ctx.workspace.id, icp_id=icp.id, version_number=1,
        content=content.model_dump(), rationale=rationale, evidence_finding_ids=evidence or [],
        created_by_user_id=ctx.user.id,
    ))
    db.commit()
    return icp


def add_version(db: Session, ctx: AuthContext, icp: IcpDefinition, content: IcpContent, rationale: str | None) -> IcpVersion:
    """Versions are immutable: an edit always creates the next version."""
    number = icp.current_version_number + 1
    version = IcpVersion(
        account_id=ctx.account.id, workspace_id=ctx.workspace.id, icp_id=icp.id, version_number=number,
        content=content.model_dump(), rationale=rationale, evidence_finding_ids=[], created_by_user_id=ctx.user.id,
    )
    db.add(version)
    icp.current_version_number = number
    db.commit()
    return version


def _clean(value: object, limit: int = 12) -> list[str]:
    if not isinstance(value, list):
        return []
    return [str(v).strip()[:300] for v in value if isinstance(v, (str, int, float)) and str(v).strip()][:limit]


def _website_findings(db: Session, ctx: AuthContext) -> list[ResearchFinding]:
    """Quote-backed findings from the latest successful website analysis of this workspace."""
    run = (
        db.query(ResearchRun)
        .filter(ResearchRun.account_id == ctx.account.id, ResearchRun.workspace_id == ctx.workspace.id,
                ResearchRun.research_type == ResearchType.WEBSITE, ResearchRun.status == RunStatus.SUCCEEDED)
        .order_by(ResearchRun.created_at.desc())
        .first()
    )
    if run is None:
        return []
    return (
        db.query(ResearchFinding)
        .filter(ResearchFinding.research_run_id == run.id, ResearchFinding.is_inference.is_(False))
        .order_by(ResearchFinding.created_at)
        .limit(12)
        .all()
    )


def generate_icp(db: Session, ctx: AuthContext, name: str | None) -> IcpDefinition:
    if not ai_configured():
        raise ProviderNotConfiguredError("AI is not configured, so an ICP cannot be generated. You can write one by hand.",
                                         code="provider_not_configured")
    profile = (
        db.query(BusinessProfile)
        .filter(BusinessProfile.account_id == ctx.account.id, BusinessProfile.workspace_id == ctx.workspace.id,
                BusinessProfile.is_primary.is_(True)).first()
    )
    if profile is None:
        raise AppError("Build your business profile first", code="profile_required", status_code=409)

    competitors = db.query(Competitor).filter(Competitor.workspace_id == ctx.workspace.id).limit(8).all()
    segments = db.query(MarketSegment).filter(MarketSegment.workspace_id == ctx.workspace.id,
                                              MarketSegment.status != "rejected").limit(8).all()
    context = business_context(profile)
    if competitors:
        context += "\n\nCompetitors:\n" + untrusted(
            "\n".join(f"- {c.name}: {c.positioning or c.description or ''}" for c in competitors))
    findings = _website_findings(db, ctx)
    labelled = {f"F{number}": finding for number, finding in enumerate(findings, start=1)}
    if labelled:
        context += "\n\nSourced findings from the business's website:\n" + untrusted(
            "\n".join(f'[{label}] {f.statement} (quote: "{f.evidence}")' for label, f in labelled.items()))
    if segments:
        context += "\n\nSegment hypotheses:\n" + "\n".join(f"- {s.name}: {s.description or ''}" for s in segments)

    result = structured_completion(_SYSTEM, context, profile="reasoning", max_tokens=1800)
    record_ai_usage(db, account_id=ctx.account.id, workspace_id=ctx.workspace.id, result=result, purpose="icp_generation")
    d = result.data
    content = IcpContent(
        summary=str(d.get("summary") or "").strip()[:2000], industries=_clean(d.get("industries")),
        company_sizes=_clean(d.get("company_sizes")), regions=_clean(d.get("regions")),
        buyer_roles=_clean(d.get("buyer_roles")), pain_points=_clean(d.get("pain_points")),
        buying_triggers=_clean(d.get("buying_triggers")), exclusions=_clean(d.get("exclusions")),
    )
    # Only findings the model was given and says it used are attached to the ICP.
    cited = d.get("evidence_used") if isinstance(d.get("evidence_used"), list) else []
    evidence = [str(labelled[label].id) for label in dict.fromkeys(str(c).strip("[] ") for c in cited)
                if label in labelled]
    title = (name or str(d.get("name") or "").strip() or "Generated ICP")[:200]
    return create_icp(db, ctx, name=title, description="Generated draft. Review before relying on it.",
                      content=content, rationale=str(d.get("rationale") or "").strip()[:2000] or None, evidence=evidence)
