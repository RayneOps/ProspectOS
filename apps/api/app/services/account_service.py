from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.errors import ConflictError, ForbiddenError, NotFoundError, UnauthorizedError, ValidationAppError
from app.core.security import generate_url_safe_token, hash_password, hash_token, verify_password
from app.models.enums import MembershipStatus, RoleKey
from app.models.identity import (
    Workspace,
    Account, EmailVerificationToken, Invitation, Membership, PasswordResetToken, Role, User, UserSession,
)
from app.services.access import assign
from app.services.auth_service import _issue_session
from app.services.mailer import send_mail

RESET_MINUTES = 30
VERIFY_HOURS = 24
INVITE_DAYS = 7


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _link(path: str, token: str) -> str:
    return f"{settings.web_origin.rstrip('/')}{path}?token={token}"


# ---- password reset ------------------------------------------------------------------------------------------

def request_password_reset(db: Session, email: str) -> None:
    """Always returns normally so the response never reveals whether the email has an account."""
    user = db.query(User).filter(User.email == email.lower().strip()).first()
    if user is None or not user.is_active or user.deleted_at is not None:
        return
    token = generate_url_safe_token()
    db.add(PasswordResetToken(user_id=user.id, token_hash=hash_token(token), expires_at=_now() + timedelta(minutes=RESET_MINUTES)))
    db.commit()
    link = _link("/reset-password", token)
    send_mail(user.email, "Reset your ProspectOS password",
              f"Use this link within {RESET_MINUTES} minutes to choose a new password:\n\n{link}\n\n"
              "If you did not ask for this, you can ignore this email.", debug_link=link)


def reset_password(db: Session, token: str, new_password: str) -> None:
    row = db.query(PasswordResetToken).filter(PasswordResetToken.token_hash == hash_token(token)).first()
    if row is None or row.used_at is not None or row.expires_at <= _now():
        raise ValidationAppError("This reset link is invalid or has expired", code="invalid_token")
    user = db.get(User, row.user_id)
    if user is None or not user.is_active:
        raise ValidationAppError("This reset link is invalid or has expired", code="invalid_token")
    user.password_hash = hash_password(new_password)
    row.used_at = _now()
    # Sign every device out: whoever had the old password must not keep a session.
    db.query(UserSession).filter(UserSession.user_id == user.id, UserSession.revoked_at.is_(None)).update(
        {UserSession.revoked_at: _now()}, synchronize_session=False)
    db.commit()


# ---- email verification --------------------------------------------------------------------------------------

def send_verification(db: Session, user: User) -> bool:
    if user.email_verified_at is not None:
        return False
    token = generate_url_safe_token()
    db.add(EmailVerificationToken(user_id=user.id, token_hash=hash_token(token), expires_at=_now() + timedelta(hours=VERIFY_HOURS)))
    db.commit()
    link = _link("/verify-email", token)
    return send_mail(user.email, "Confirm your ProspectOS email", f"Confirm your email address:\n\n{link}", debug_link=link)


def verify_email(db: Session, token: str) -> None:
    row = db.query(EmailVerificationToken).filter(EmailVerificationToken.token_hash == hash_token(token)).first()
    if row is None or row.used_at is not None or row.expires_at <= _now():
        raise ValidationAppError("This confirmation link is invalid or has expired", code="invalid_token")
    user = db.get(User, row.user_id)
    if user is None:
        raise ValidationAppError("This confirmation link is invalid or has expired", code="invalid_token")
    user.email_verified_at = user.email_verified_at or _now()
    row.used_at = _now()
    db.commit()


# ---- members and invitations ---------------------------------------------------------------------------------

ASSIGNABLE = {RoleKey.ADMIN, RoleKey.MEMBER, RoleKey.VIEWER}


def list_members(db: Session, account_id: uuid.UUID) -> list[dict]:
    rows = (db.query(Membership, User, Role).join(User, Membership.user_id == User.id).join(Role, Membership.role_id == Role.id)
            .filter(Membership.account_id == account_id).order_by(Membership.created_at.asc()).all())
    return [{"membership_id": m.id, "user_id": u.id, "email": u.email, "full_name": u.full_name,
             "role": r.key.value, "status": m.status.value} for m, u, r in rows]


def _role(db: Session, account_id: uuid.UUID, key: RoleKey) -> Role:
    role = db.query(Role).filter(Role.account_id == account_id, Role.key == key).first()
    if role is None:
        raise NotFoundError("Role not found")
    return role


def create_invitation(db: Session, account: Account, invited_by: User, email: str, role_key: RoleKey) -> tuple[Invitation, str]:
    if role_key not in ASSIGNABLE:
        raise ValidationAppError("That role cannot be assigned by invitation", code="invalid_role")
    email = email.lower().strip()
    existing_user = db.query(User).filter(User.email == email).first()
    if existing_user and db.query(Membership).filter(Membership.account_id == account.id, Membership.user_id == existing_user.id,
                                                      Membership.status == MembershipStatus.ACTIVE).first():
        raise ConflictError("This person is already a member", code="already_member")
    token = generate_url_safe_token()
    invite = db.query(Invitation).filter(Invitation.account_id == account.id, Invitation.email == email).first()
    if invite is None:
        invite = Invitation(account_id=account.id, email=email, role_key=role_key, token_hash="", expires_at=_now(),
                            invited_by_user_id=invited_by.id)
        db.add(invite)
    invite.role_key, invite.token_hash = role_key, hash_token(token)
    invite.expires_at, invite.accepted_at, invite.invited_by_user_id = _now() + timedelta(days=INVITE_DAYS), None, invited_by.id
    db.commit()
    link = _link("/accept-invite", token)
    send_mail(email, f"You are invited to {account.name} on ProspectOS",
              f"{invited_by.full_name} invited you to join {account.name}.\n\nAccept: {link}\n\nThis link works for {INVITE_DAYS} days.",
              debug_link=link)
    return invite, link


def accept_invitation(db: Session, *, token: str, password: str, full_name: str | None, ip: str | None, ua: str | None):
    invite = db.query(Invitation).filter(Invitation.token_hash == hash_token(token)).first()
    if invite is None or invite.accepted_at is not None or invite.expires_at <= _now():
        raise ValidationAppError("This invitation is invalid or has expired", code="invalid_token")
    user = db.query(User).filter(User.email == invite.email).first()
    if user is None:
        if not full_name or not full_name.strip():
            raise ValidationAppError("Enter your name to create your account", code="name_required")
        user = User(email=invite.email, password_hash=hash_password(password), full_name=full_name.strip(),
                    is_active=True, email_verified_at=_now())  # the invite proves control of this address
        db.add(user)
        db.flush()
    else:
        if not verify_password(password, user.password_hash):
            raise UnauthorizedError("Incorrect password for this account", code="invalid_credentials")
        if not user.is_active:
            raise UnauthorizedError("User account is inactive", code="account_inactive")
    role = _role(db, invite.account_id, invite.role_key)
    membership = db.query(Membership).filter(Membership.account_id == invite.account_id, Membership.user_id == user.id).first()
    if membership is None:
        db.add(Membership(account_id=invite.account_id, user_id=user.id, role_id=role.id, status=MembershipStatus.ACTIVE))
    else:
        membership.role_id, membership.status = role.id, MembershipStatus.ACTIVE
    if invite.role_key in (RoleKey.MEMBER, RoleKey.VIEWER):
        # Invitations carry no workspace, so a new Member or Viewer starts in the default workspace only.
        default = db.query(Workspace).filter(Workspace.account_id == invite.account_id, Workspace.is_default.is_(True)).first()
        if default is not None:
            assign(db, account_id=invite.account_id, workspace_id=default.id, user_id=user.id)
    invite.accepted_at = _now()
    _session, access, refresh = _issue_session(db, user, ip_address=ip, user_agent=ua)
    db.commit()
    return user, access, refresh


def change_member_role(db: Session, account: Account, membership_id: uuid.UUID, role_key: RoleKey) -> None:
    if role_key not in ASSIGNABLE:
        raise ValidationAppError("That role cannot be assigned", code="invalid_role")
    m = db.query(Membership).filter(Membership.id == membership_id, Membership.account_id == account.id).first()
    if m is None:
        raise NotFoundError("Member not found")
    if m.user_id == account.owner_user_id:
        raise ForbiddenError("The account owner's role cannot be changed", code="owner_protected")
    m.role_id = _role(db, account.id, role_key).id
    db.commit()


def remove_member(db: Session, account: Account, membership_id: uuid.UUID) -> None:
    m = db.query(Membership).filter(Membership.id == membership_id, Membership.account_id == account.id).first()
    if m is None:
        raise NotFoundError("Member not found")
    if m.user_id == account.owner_user_id:
        raise ForbiddenError("The account owner cannot be removed", code="owner_protected")
    # Access ends at once: every request re-checks that the membership is active.
    m.status = MembershipStatus.SUSPENDED
    db.commit()
