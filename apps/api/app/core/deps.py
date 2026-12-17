from __future__ import annotations

import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timezone

from fastapi import Depends, Header, Request
from sqlalchemy.orm import Session

from app.core.errors import ForbiddenError, UnauthorizedError, WorkspaceForbiddenError
from app.core.permissions import require_permission
from app.core.security import decode_access_token
from app.db.session import get_db
from app.models.enums import AccountStatus, MembershipStatus
from app.models.identity import Account, Membership, User, UserSession, Workspace
from app.services.access import accessible_workspaces


@dataclass
class AuthContext:
    """The authenticated caller and the one account and workspace the request is scoped to."""

    user: User
    session_id: uuid.UUID
    account: Account
    workspace: Workspace
    membership: Membership
    permissions: set[str]
    role_key: str


def _bearer_token(request: Request) -> str:
    header = request.headers.get("authorization", "")
    scheme, _, token = header.partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        raise UnauthorizedError("Authentication required", code="not_authenticated")
    return token.strip()


def get_auth_context(
    request: Request,
    db: Session = Depends(get_db),
    x_workspace_id: str | None = Header(default=None, alias="X-Workspace-ID"),
    x_account_id: str | None = Header(default=None, alias="X-Account-ID"),
) -> AuthContext:
    payload = decode_access_token(_bearer_token(request))
    try:
        user_id = uuid.UUID(payload["sub"])
        session_id = uuid.UUID(payload["sid"])
    except (ValueError, KeyError) as exc:
        raise UnauthorizedError("Invalid access token", code="invalid_token") from exc

    session = db.get(UserSession, session_id)
    now = datetime.now(timezone.utc)
    if session is None or session.user_id != user_id or session.revoked_at is not None or session.expires_at <= now:
        raise UnauthorizedError("Session is no longer valid", code="session_invalid")

    user = db.get(User, user_id)
    if user is None or not user.is_active or user.deleted_at is not None:
        raise UnauthorizedError("User account is inactive", code="account_inactive")

    memberships = (
        db.query(Membership)
        .filter(Membership.user_id == user.id, Membership.status == MembershipStatus.ACTIVE)
        .order_by(Membership.created_at.asc())
        .all()
    )
    membership = None
    if x_account_id:
        try:
            wanted_account = uuid.UUID(x_account_id)
        except ValueError as exc:
            raise ForbiddenError("You do not have access to this account", code="account_forbidden") from exc
        membership = next((m for m in memberships if m.account_id == wanted_account), None)
        if membership is None:
            raise ForbiddenError("You do not have access to this account", code="account_forbidden")
    elif memberships:
        membership = memberships[0]
    if membership is None:
        raise ForbiddenError("No active account membership", code="no_membership")
    account = db.get(Account, membership.account_id)
    if account is None or account.status != AccountStatus.ACTIVE:
        raise ForbiddenError("Account is not active", code="account_inactive")

    role = membership.role
    role_key_value = role.key.value if hasattr(role.key, "value") else str(role.key)
    # Owners and Admins reach every workspace in the account; Members and Viewers only those assigned to them.
    # The answer is the same for "missing", "someone else's" and "not assigned to you", so ids cannot be probed.
    allowed = accessible_workspaces(db, account_id=account.id, user_id=user.id, role_key=role_key_value)
    if x_workspace_id:
        try:
            wanted = uuid.UUID(x_workspace_id)
        except ValueError as exc:
            raise WorkspaceForbiddenError("Invalid workspace") from exc
        workspace = next((w for w in allowed if w.id == wanted), None)
        if workspace is None:
            raise WorkspaceForbiddenError("You do not have access to this workspace")
    else:
        if not allowed:
            raise WorkspaceForbiddenError("You have not been given access to a workspace yet. Ask an admin.")
        workspace = allowed[0]

    return AuthContext(
        user=user,
        session_id=session_id,
        account=account,
        workspace=workspace,
        membership=membership,
        permissions=set(role.permissions or []),
        role_key=role.key.value if hasattr(role.key, "value") else str(role.key),
    )


def require(permission: str) -> Callable[[AuthContext], AuthContext]:
    """Dependency factory: `ctx: AuthContext = Depends(require(MANAGE_SETTINGS))`."""

    def dependency(ctx: AuthContext = Depends(get_auth_context)) -> AuthContext:
        require_permission(ctx.permissions, permission)
        return ctx

    return dependency
