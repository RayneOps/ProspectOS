from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, UnauthorizedError, ValidationAppError
from app.core.security import (
    create_access_token,
    generate_refresh_token,
    hash_password,
    hash_token,
    verify_password,
)
from app.models.identity import (
    Account,
    Membership,
    Role,
    User,
    UserSession,
    Workspace,
)
from app.models.enums import RoleKey, AccountStatus, MembershipStatus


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
    existing = db.query(User).filter(User.email == email.lower()).first()
    if existing:
        raise ConflictError("A user with this email already exists", code="email_exists")

    pwd_hash = hash_password(password)
    user = User(
        email=email.lower(),
        password_hash=pwd_hash,
        full_name=full_name,
        is_active=True,
    )
    db.add(user)
    db.flush()

    slug = company_name.lower().strip()
    slug = "".join(c if c.isalnum() else "-" for c in slug).strip("-")
    if not slug:
        slug = f"org-{uuid.uuid4().hex[:6]}"

    existing_account = db.query(Account).filter(Account.slug == slug).first()
    if existing_account:
        slug = f"{slug}-{uuid.uuid4().hex[:4]}"

    account = Account(
        name=company_name,
        slug=slug,
        owner_user_id=user.id,
        status=AccountStatus.ACTIVE,
        plan="team",
    )
    db.add(account)
    db.flush()

    workspace = Workspace(
        account_id=account.id,
        name="Default",
        slug="default",
        is_default=True,
    )
    db.add(workspace)
    db.flush()

    role = db.query(Role).filter(Role.account_id == account.id, Role.key == RoleKey.OWNER).first()
    if not role:
        role = Role(
            account_id=account.id,
            key=RoleKey.OWNER,
            name="Owner",
            description="Account owner with full permissions",
            permissions=["*"],
            is_system=True,
        )
        db.add(role)
        db.flush()

    membership = Membership(
        account_id=account.id,
        user_id=user.id,
        role_id=role.id,
        status=MembershipStatus.ACTIVE,
    )
    db.add(membership)
    db.flush()

    session_id = uuid.uuid4()
    refresh_token = generate_refresh_token()
    refresh_hash = hash_token(refresh_token)
    expires_at = datetime.now(timezone.utc) + timedelta(days=30)

    user_session = UserSession(
        id=session_id,
        user_id=user.id,
        token_hash=refresh_hash,
        expires_at=expires_at,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    db.add(user_session)
    db.commit()

    access_token, _ = create_access_token(user_id=user.id, session_id=session_id)
    return user, account, workspace, access_token, refresh_token


def authenticate_user(
    db: Session,
    *,
    email: str,
    password: str,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> tuple[User, str, str]:
    user = db.query(User).filter(User.email == email.lower()).first()
    if not user or not verify_password(password, user.password_hash):
        raise UnauthorizedError("Invalid email or password", code="invalid_credentials")
    if not user.is_active:
        raise UnauthorizedError("User account is inactive", code="account_inactive")

    user.last_login_at = datetime.now(timezone.utc)

    session_id = uuid.uuid4()
    refresh_token = generate_refresh_token()
    refresh_hash = hash_token(refresh_token)
    expires_at = datetime.now(timezone.utc) + timedelta(days=30)

    user_session = UserSession(
        id=session_id,
        user_id=user.id,
        token_hash=refresh_hash,
        expires_at=expires_at,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    db.add(user_session)
    db.commit()

    access_token, _ = create_access_token(user_id=user.id, session_id=session_id)
    return user, access_token, refresh_token
