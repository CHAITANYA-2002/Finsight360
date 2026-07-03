"""Registration, login, token refresh, and workspace user management."""

from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.events import DomainEvent, bus
from app.core.security import create_access_token, create_refresh_token, hash_password, verify_password
from app.models.tenancy import Tenant, User
from app.schemas.auth import InviteUserRequest, RegisterRequest, TokenPair
from app.services.audit_service import write_audit


def register(db: Session, req: RegisterRequest) -> tuple[User, TokenPair]:
    existing = db.scalar(select(User).where(User.email == req.email.lower()))
    if existing:
        raise HTTPException(status.HTTP_409_CONFLICT, "An account with this email already exists")

    tenant = Tenant(name=req.workspace_name, kind=req.workspace_kind)
    db.add(tenant)
    db.flush()

    user = User(
        tenant_id=tenant.id,
        email=req.email.lower(),
        password_hash=hash_password(req.password),
        full_name=req.full_name,
        role="owner",
        monthly_income=req.monthly_income,
    )
    db.add(user)
    db.flush()

    write_audit(db, tenant_id=tenant.id, user_id=user.id, action="workspace.created",
                entity_type="tenant", entity_id=tenant.id, meta={"kind": req.workspace_kind})
    bus.publish(db, DomainEvent(name="user.registered", tenant_id=tenant.id, user_id=user.id))
    db.commit()
    return user, _issue_tokens(user)


def login(db: Session, email: str, password: str) -> tuple[User, TokenPair]:
    user = db.scalar(select(User).where(User.email == email.lower()))
    # verify against a dummy hash on unknown email to keep timing uniform
    if user is None:
        verify_password(password, "$2b$12$C6UzMDM.H6dfI/f/IKcEeO7ZBpEsQpaRnOxi9Jvbq0kA5eGxLR7Pu")
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid email or password")
    if not verify_password(password, user.password_hash):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid email or password")
    if not user.is_active:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Account is deactivated")

    user.last_login_at = datetime.now(timezone.utc)
    write_audit(db, tenant_id=user.tenant_id, user_id=user.id, action="user.logged_in",
                entity_type="user", entity_id=user.id)
    db.commit()
    return user, _issue_tokens(user)


def refresh(db: Session, refresh_token: str) -> TokenPair:
    import jwt as pyjwt

    from app.core.security import decode_token

    try:
        payload = decode_token(refresh_token, expected_type="refresh")
    except pyjwt.InvalidTokenError as exc:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid refresh token") from exc
    user = db.get(User, int(payload["sub"]))
    if user is None or not user.is_active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "User not found or deactivated")
    return _issue_tokens(user)


def invite_user(db: Session, actor: User, req: InviteUserRequest) -> User:
    existing = db.scalar(select(User).where(User.email == req.email.lower()))
    if existing:
        raise HTTPException(status.HTTP_409_CONFLICT, "An account with this email already exists")
    user = User(
        tenant_id=actor.tenant_id,
        email=req.email.lower(),
        password_hash=hash_password(req.password),
        full_name=req.full_name,
        role=req.role,
    )
    db.add(user)
    db.flush()
    write_audit(db, tenant_id=actor.tenant_id, user_id=actor.id, action="user.invited",
                entity_type="user", entity_id=user.id, meta={"role": req.role})
    db.commit()
    return user


def _issue_tokens(user: User) -> TokenPair:
    return TokenPair(
        access_token=create_access_token(user.id, user.tenant_id, user.role),
        refresh_token=create_refresh_token(user.id),
    )
