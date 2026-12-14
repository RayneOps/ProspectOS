from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.core.deps import AuthContext, require
from app.core.errors import NotFoundError
from app.core.permissions import MANAGE_MEMBERS
from app.db.session import get_db
from app.models.enums import RoleKey
from app.models.identity import Invitation
from app.schemas.auth import InviteCreate, InviteOut, MemberOut, RoleChange
from app.services import account_service
from app.services.mailer import mail_configured

router = APIRouter(prefix="/members", tags=["members"])


@router.get("", response_model=list[MemberOut])
def members(ctx: AuthContext = Depends(require(MANAGE_MEMBERS)), db: Session = Depends(get_db)):
    return account_service.list_members(db, ctx.account.id)


@router.patch("/{membership_id}", status_code=204)
def change_role(membership_id: uuid.UUID, body: RoleChange, ctx: AuthContext = Depends(require(MANAGE_MEMBERS)),
                db: Session = Depends(get_db)) -> Response:
    account_service.change_member_role(db, ctx.account, membership_id, RoleKey(body.role))
    return Response(status_code=204)


@router.delete("/{membership_id}", status_code=204)
def remove(membership_id: uuid.UUID, ctx: AuthContext = Depends(require(MANAGE_MEMBERS)), db: Session = Depends(get_db)) -> Response:
    account_service.remove_member(db, ctx.account, membership_id)
    return Response(status_code=204)


@router.get("/invites", response_model=list[InviteOut])
def list_invites(ctx: AuthContext = Depends(require(MANAGE_MEMBERS)), db: Session = Depends(get_db)) -> list[InviteOut]:
    rows = db.query(Invitation).filter(Invitation.account_id == ctx.account.id, Invitation.accepted_at.is_(None)).order_by(Invitation.created_at.desc()).all()
    return [InviteOut(id=r.id, email=r.email, role=r.role_key.value, expires_at=r.expires_at.isoformat()) for r in rows]


@router.post("/invites", status_code=201, response_model=InviteOut)
def invite(body: InviteCreate, ctx: AuthContext = Depends(require(MANAGE_MEMBERS)), db: Session = Depends(get_db)) -> InviteOut:
    row, link = account_service.create_invitation(db, ctx.account, ctx.user, body.email, RoleKey(body.role))
    # The inviter is a trusted admin: when email is not set up they need the link to pass on themselves.
    return InviteOut(id=row.id, email=row.email, role=row.role_key.value, expires_at=row.expires_at.isoformat(),
                     invite_url=link, email_sent=mail_configured())


@router.delete("/invites/{invite_id}", status_code=204)
def revoke_invite(invite_id: uuid.UUID, ctx: AuthContext = Depends(require(MANAGE_MEMBERS)), db: Session = Depends(get_db)) -> Response:
    row = db.query(Invitation).filter(Invitation.id == invite_id, Invitation.account_id == ctx.account.id).first()
    if row is None:
        raise NotFoundError("Invitation not found")
    db.delete(row)
    db.commit()
    return Response(status_code=204)
