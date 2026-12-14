from __future__ import annotations

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.deps import AuthContext, get_auth_context
from app.core.errors import UnauthorizedError
from app.core.rate_limit import client_ip, enforce_auth_rate_limit
from app.db.session import get_db
from app.schemas.auth import (
    AcceptInviteRequest,
    AccountRef,
    AccountResponse,
    ForgotPasswordRequest,
    ResetPasswordRequest,
    TokenOnly,
    LoginRequest,
    MeResponse,
    RegisterRequest,
    RegisterResponse,
    TokenResponse,
    UserResponse,
    WorkspaceResponse,
)
from app.services import account_service
from app.services.auth_service import (
    authenticate_user,
    refresh_session,
    register_user,
    revoke_by_refresh_token,
    revoke_session,
)

router = APIRouter(prefix="/auth", tags=["auth"])

_COOKIE_PATH = f"{settings.api_v1_prefix}/auth"


def _set_refresh_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        key=settings.refresh_cookie_name,
        value=token,
        httponly=True,
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,
        max_age=settings.refresh_token_expire_days * 86400,
        path=_COOKIE_PATH,
    )


def _clear_refresh_cookie(response: Response) -> None:
    response.delete_cookie(key=settings.refresh_cookie_name, path=_COOKIE_PATH)


def _no_store(response: Response) -> None:
    response.headers["Cache-Control"] = "no-store"


@router.post("/register", status_code=201, response_model=RegisterResponse)
def register(body: RegisterRequest, request: Request, response: Response, db: Session = Depends(get_db)) -> RegisterResponse:
    enforce_auth_rate_limit(request, "register")
    user, account, workspace, access_token, refresh_token = register_user(
        db,
        email=body.email,
        password=body.password,
        full_name=body.full_name,
        company_name=body.company_name,
        ip_address=client_ip(request),
        user_agent=request.headers.get("user-agent"),
    )
    try:
        account_service.send_verification(db, user)
    except Exception:  # sending is best effort and must never block sign-up
        db.rollback()
    _set_refresh_cookie(response, refresh_token)
    _no_store(response)
    return RegisterResponse(
        access_token=access_token,
        expires_in=settings.access_token_expire_minutes * 60,
        user=UserResponse.model_validate(user),
        account=AccountResponse.model_validate(account),
        workspace=WorkspaceResponse.model_validate(workspace),
    )


@router.post("/login", response_model=TokenResponse)
def login(body: LoginRequest, request: Request, response: Response, db: Session = Depends(get_db)) -> TokenResponse:
    enforce_auth_rate_limit(request, "login")
    user, access_token, refresh_token = authenticate_user(
        db,
        email=body.email,
        password=body.password,
        ip_address=client_ip(request),
        user_agent=request.headers.get("user-agent"),
    )
    _set_refresh_cookie(response, refresh_token)
    _no_store(response)
    return TokenResponse(
        access_token=access_token,
        expires_in=settings.access_token_expire_minutes * 60,
        user=UserResponse.model_validate(user),
    )


@router.post("/refresh", response_model=TokenResponse)
def refresh(request: Request, response: Response, db: Session = Depends(get_db)) -> TokenResponse:
    enforce_auth_rate_limit(request, "refresh")
    token = request.cookies.get(settings.refresh_cookie_name)
    if not token:
        raise UnauthorizedError("Not signed in", code="not_authenticated")
    try:
        user, access_token, new_refresh = refresh_session(
            db,
            refresh_token=token,
            ip_address=client_ip(request),
            user_agent=request.headers.get("user-agent"),
        )
    except UnauthorizedError:
        _clear_refresh_cookie(response)
        raise
    _set_refresh_cookie(response, new_refresh)
    _no_store(response)
    return TokenResponse(
        access_token=access_token,
        expires_in=settings.access_token_expire_minutes * 60,
        user=UserResponse.model_validate(user),
    )


@router.post("/logout", status_code=204)
def logout(request: Request, response: Response, db: Session = Depends(get_db)) -> Response:
    token = request.cookies.get(settings.refresh_cookie_name)
    if token:
        revoke_by_refresh_token(db, refresh_token=token)
    _clear_refresh_cookie(response)
    response.status_code = 204
    return response


@router.get("/me", response_model=MeResponse)
def me(response: Response, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> MeResponse:
    _no_store(response)
    from app.models.enums import MembershipStatus
    from app.models.identity import Account, Membership

    rows = (db.query(Membership, Account).join(Account, Membership.account_id == Account.id)
            .filter(Membership.user_id == ctx.user.id, Membership.status == MembershipStatus.ACTIVE)
            .order_by(Membership.created_at.asc()).all())
    return MeResponse(
        user=UserResponse.model_validate(ctx.user),
        account=AccountResponse.model_validate(ctx.account),
        workspace=WorkspaceResponse.model_validate(ctx.workspace),
        role=ctx.role_key,
        permissions=sorted(ctx.permissions),
        email_verified=ctx.user.email_verified_at is not None,
        accounts=[AccountRef(id=a.id, name=a.name, role=m.role.key.value) for m, a in rows],
    )


@router.post("/forgot-password", status_code=202)
def forgot_password(body: ForgotPasswordRequest, request: Request, db: Session = Depends(get_db)) -> dict[str, str]:
    enforce_auth_rate_limit(request, "forgot")
    account_service.request_password_reset(db, body.email)
    return {"message": "If an account exists for that email, a reset link has been sent."}


@router.post("/reset-password", status_code=204)
def reset_password(body: ResetPasswordRequest, request: Request, db: Session = Depends(get_db)) -> Response:
    enforce_auth_rate_limit(request, "reset")
    account_service.reset_password(db, body.token, body.password)
    return Response(status_code=204)


@router.post("/verify-email", status_code=204)
def verify_email(body: TokenOnly, request: Request, db: Session = Depends(get_db)) -> Response:
    enforce_auth_rate_limit(request, "verify")
    account_service.verify_email(db, body.token)
    return Response(status_code=204)


@router.post("/resend-verification", status_code=202)
def resend_verification(request: Request, ctx: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> dict[str, bool]:
    enforce_auth_rate_limit(request, "resend")
    return {"sent": account_service.send_verification(db, ctx.user)}


@router.post("/accept-invite", response_model=TokenResponse)
def accept_invite(body: AcceptInviteRequest, request: Request, response: Response, db: Session = Depends(get_db)) -> TokenResponse:
    enforce_auth_rate_limit(request, "invite")
    user, access_token, refresh_token = account_service.accept_invitation(
        db, token=body.token, password=body.password, full_name=body.full_name,
        ip=client_ip(request), ua=request.headers.get("user-agent"))
    _set_refresh_cookie(response, refresh_token)
    _no_store(response)
    return TokenResponse(access_token=access_token, expires_in=settings.access_token_expire_minutes * 60,
                         user=UserResponse.model_validate(user))
