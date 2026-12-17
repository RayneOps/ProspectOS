from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.errors import ConflictError, UnauthorizedError
from app.core.permissions import ROLE_DEFINITIONS
from app.core.security import (
    create_access_token,
    generate_refresh_token,
    hash_password,
    hash_token,
    needs_rehash,
    verify_password,
)
from app.models.enums import AccountStatus, MembershipStatus, RoleKey
from app.models.identity import Account, Membership, Role, User, UserSession, Workspace

# Verified against when the email is unknown, so a wrong email and a wrong password take similar time.
_DUMMY_HASH = hash_password("not-a-real-password-for-timing-only")

# Two tabs can present the same refresh token within moments of each other. Inside this window the
# second one is refused without treating it as theft.
_ROTATION_GRACE = timedelta(seconds=10)


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _slugify(value: str) -> str:
    slug = "".join(c if c.isalnum() else "-" for c in value.lower().strip()).strip("-")
    while "--" in slug:
        slug = slug.replace("--", "-")
    return slug[:100] or f"org-{uuid.uuid4().hex[:6]}"


def _issue_session(
    db: Session,
    user: User,
    *,
    ip_address: str | None,
    user_agent: str | None,
) -> tuple[UserSession, str, str]:
    """Create a session and return (session, access_token, refresh_token). Only the refresh token's hash is stored."""
    refresh_token = generate_refresh_token()
    session = UserSession(
        id=uuid.uuid4(),
        user_id=user.id,
        token_hash=hash_token(refresh_token),
        expires_at=_now() + timedelta(days=settings.refresh_token_expire_days),
        last_used_at=_now(),
        ip_address=ip_address,
        user_agent=(user_agent or "")[:500] or None,
    )
    db.add(session)
    db.flush()
    access_token, _ = create_access_token(user_id=user.id, session_id=session.id)
    return session, access_token, refresh_token


def register_user(
    db: Session,
    *,
    email: str,
    password: str,
    full_name: str,
    company_name: str,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> tuple[User, Account, Workspace, str, str]:
    email = email.lower().strip()
    if db.query(User).filter(User.email == email).first():
        raise ConflictError("A user with this email already exists", code="email_exists")

    user = User(email=email, password_hash=hash_password(password), full_name=full_name.strip(), is_active=True)
    db.add(user)
    try:
        db.flush()
    except IntegrityError as exc:  # two simultaneous sign-ups with the same email
        db.rollback()
        raise ConflictError("A user with this email already exists", code="email_exists") from exc

    slug = _slugify(company_name)
    if db.query(Account).filter(Account.slug == slug).first():
        slug = f"{slug[:90]}-{uuid.uuid4().hex[:4]}"

    account = Account(name=company_name.strip(), slug=slug, owner_user_id=user.id, status=AccountStatus.ACTIVE, plan="team",
                      beta_status="pending" if settings.beta_require_approval else "approved")
    db.add(account)
    db.flush()

    workspace = Workspace(account_id=account.id, name="Default", slug="default", is_default=True)
    db.add(workspace)

    roles: dict[RoleKey, Role] = {}
    for key_value, definition in ROLE_DEFINITIONS.items():
        role = Role(
            account_id=account.id,
            key=RoleKey(key_value),
            name=definition["name"],
            description=definition["description"],
            permissions=list(definition["permissions"]),
            is_system=True,
        )
        db.add(role)
        roles[role.key] = role
    db.flush()

    db.add(Membership(account_id=account.id, user_id=user.id, role_id=roles[RoleKey.OWNER].id, status=MembershipStatus.ACTIVE))

    _session, access_token, refresh_token = _issue_session(db, user, ip_address=ip_address, user_agent=user_agent)
    db.commit()
    return user, account, workspace, access_token, refresh_token


def authenticate_user(
    db: Session,
    *,
    email: str,
    password: str,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> tuple[User, str, str]:
    user = db.query(User).filter(User.email == email.lower().strip()).first()
    if user is None:
        verify_password(password, _DUMMY_HASH)
        raise UnauthorizedError("Invalid email or password", code="invalid_credentials")
    if not verify_password(password, user.password_hash):
        raise UnauthorizedError("Invalid email or password", code="invalid_credentials")
    if not user.is_active or user.deleted_at is not None:
        raise UnauthorizedError("User account is inactive", code="account_inactive")

    if needs_rehash(user.password_hash):
        user.password_hash = hash_password(password)
    user.last_login_at = _now()

    _session, access_token, refresh_token = _issue_session(db, user, ip_address=ip_address, user_agent=user_agent)
    db.commit()
    return user, access_token, refresh_token


def refresh_session(
    db: Session,
    *,
    refresh_token: str,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> tuple[User, str, str]:
    """Rotate a refresh token. Presenting one that was already rotated is treated as theft: every session is revoked."""
    # Row lock: concurrent refreshes of one token are handled one at a time.
    session = (
        db.query(UserSession)
        .filter(UserSession.token_hash == hash_token(refresh_token))
        .with_for_update()
        .first()
    )
    if session is None:
        raise UnauthorizedError("Session is not valid", code="session_invalid")

    now = _now()
    if session.revoked_at is not None:
        if session.replaced_by_id is not None:
            if now - session.revoked_at <= _ROTATION_GRACE:
                raise UnauthorizedError("Session was just renewed", code="refresh_in_progress")
            db.query(UserSession).filter(UserSession.user_id == session.user_id, UserSession.revoked_at.is_(None)).update(
                {UserSession.revoked_at: now}, synchronize_session=False
            )
            db.commit()
        raise UnauthorizedError("Session is not valid", code="session_invalid")
    if session.expires_at <= now:
        raise UnauthorizedError("Session has expired", code="session_expired")

    user = db.get(User, session.user_id)
    if user is None or not user.is_active or user.deleted_at is not None:
        raise UnauthorizedError("User account is inactive", code="account_inactive")

    new_session, access_token, new_refresh = _issue_session(db, user, ip_address=ip_address, user_agent=user_agent)
    session.revoked_at = now
    session.replaced_by_id = new_session.id
    db.commit()
    return user, access_token, new_refresh


def revoke_session(db: Session, *, session_id: uuid.UUID) -> None:
    session = db.get(UserSession, session_id)
    if session is not None and session.revoked_at is None:
        session.revoked_at = _now()
        db.commit()


def revoke_by_refresh_token(db: Session, *, refresh_token: str) -> None:
    session = db.query(UserSession).filter(UserSession.token_hash == hash_token(refresh_token)).first()
    if session is not None and session.revoked_at is None:
        session.revoked_at = _now()
        db.commit()
