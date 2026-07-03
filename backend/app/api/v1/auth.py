from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_user, require_role
from app.models.tenancy import User
from app.schemas.auth import (
    InviteUserRequest,
    LoginRequest,
    RefreshRequest,
    RegisterRequest,
    TokenPair,
    UpdateProfileRequest,
    UserOut,
)
from app.services import auth_service

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=TokenPair, status_code=201)
def register(req: RegisterRequest, db: Session = Depends(get_db)):
    _, tokens = auth_service.register(db, req)
    return tokens


@router.post("/login", response_model=TokenPair)
def login(req: LoginRequest, db: Session = Depends(get_db)):
    _, tokens = auth_service.login(db, req.email, req.password)
    return tokens


@router.post("/refresh", response_model=TokenPair)
def refresh(req: RefreshRequest, db: Session = Depends(get_db)):
    return auth_service.refresh(db, req.refresh_token)


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)):
    return user


@router.patch("/me", response_model=UserOut)
def update_profile(
    req: UpdateProfileRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if req.full_name is not None:
        user.full_name = req.full_name
    if req.monthly_income is not None:
        user.monthly_income = req.monthly_income
    db.commit()
    return user


@router.post("/users", response_model=UserOut, status_code=201)
def invite_user(
    req: InviteUserRequest,
    actor: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    return auth_service.invite_user(db, actor, req)


@router.get("/users", response_model=list[UserOut])
def list_users(
    actor: User = Depends(require_role("admin")),
    db: Session = Depends(get_db),
):
    from sqlalchemy import select

    return list(db.scalars(select(User).where(User.tenant_id == actor.tenant_id)))
