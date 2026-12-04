"""
Authentication & user management routes.

POST  /api/auth/register
POST  /api/auth/login
POST  /api/auth/logout
POST  /api/auth/children/{childId}/select
GET   /api/me
GET   /api/users/check-username
"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.app.core.accessibility import flags_to_need
from backend.app.core.config import settings
from backend.app.core.dependencies import get_current_user, get_db
from backend.app.core.errors import ApiError
from backend.app.core.security import (
    create_child_token,
    create_parent_token,
    decode_token,
    hash_password,
    verify_password,
)
from backend.app.db.models.child import Child
from backend.app.db.models.parent import Parent
from backend.app.db.models.progress import Progress
from backend.app.schemas.auth import (
    ChildOut,
    ChildSummary,
    LoginRequest,
    LoginResponse,
    ParentOut,
    ParentRef,
    RegisterRequest,
    RegisterResponse,
    SelectChildRequest,
    SelectChildResponse,
    UserOut,
    UsernameCheckResponse,
)
from backend.app.schemas.common import AccessibilitySettings

router = APIRouter()
_bearer = HTTPBearer()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _flags(child: Child) -> AccessibilitySettings:
    return AccessibilitySettings(
        dyslexiaFont=child.dyslexia_font,
        highContrast=child.high_contrast,
        readAloud=child.read_aloud,
    )


def _child_to_out(child: Child) -> ChildOut:
    return ChildOut(
        id=child.id,
        name=child.name,
        username=child.username,
        grade=child.grade,
        lang=child.lang,
        accessibility=_flags(child),
    )


def _child_to_summary(child: Child) -> ChildSummary:
    return ChildSummary(
        id=child.id,
        name=child.name,
        username=child.username,
        grade=child.grade,
        accessibility=_flags(child),
    )


def _user_out(child: Child, parent: Parent) -> UserOut:
    """Build the frontend `user` shape matching GET /api/me for a child."""
    return UserOut(
        id=child.id,
        name=child.name,
        username=child.username,
        grade=child.grade,
        lang=child.lang,
        accessibility=flags_to_need(child.dyslexia_font, child.read_aloud),
        settings=_flags(child),
        parent=ParentRef(name=parent.name, email=parent.email),
    )


def _parent_out(parent: Parent) -> ParentOut:
    return ParentOut(id=parent.id, name=parent.name, email=parent.email)


def _username_taken(db: Session, username: str) -> bool:
    cleaned = username.replace("@", "").strip().lower()
    return cleaned in settings.reserved_usernames or (
        db.query(Child).filter(func.lower(Child.username) == cleaned).first() is not None
    )


def _resolve_login_account(db: Session, ident: str) -> tuple[Parent | None, Child | None]:
    """Resolve parent and optional selected child from an email or (@)username identifier."""
    if "@" in ident[1:]:
        parent = db.query(Parent).filter(func.lower(Parent.email) == ident.lower()).first()
        if parent is not None:
            return parent, None
    uname = ident.lstrip("@").strip().lower()
    child = db.query(Child).filter(func.lower(Child.username) == uname).first()
    if child is not None:
        return db.get(Parent, child.parent_id), child
    return None, None


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@router.post("/auth/register", response_model=RegisterResponse, status_code=201)
def register(body: RegisterRequest, db: Session = Depends(get_db)):
    if body.child.grade not in settings.supported_grades:
        raise ApiError(
            400, "unsupported_grade", f"Grade must be one of {settings.supported_grades}"
        )

    email = body.parent.email
    if db.query(Parent).filter(func.lower(Parent.email) == email).first():
        raise ApiError(409, "email_taken", "Email already registered")

    if _username_taken(db, body.child.username):
        raise ApiError(409, "username_taken", "Username already taken")

    parent = Parent(
        name=body.parent.name,
        email=email,
        hashed_password=hash_password(body.parent.password),
    )
    db.add(parent)
    db.flush()

    acc = body.child.accessibility
    child = Child(
        parent_id=parent.id,
        name=body.child.name,
        username=body.child.username,
        grade=body.child.grade,
        lang=body.child.lang,
        dyslexia_font=acc.dyslexiaFont,
        high_contrast=acc.highContrast,
        read_aloud=acc.readAloud,
    )
    db.add(child)
    try:
        db.flush()
        db.add(Progress(child_id=child.id))
        db.commit()
    except IntegrityError:
        db.rollback()
        taken_email = db.query(Parent).filter(func.lower(Parent.email) == email).first() is not None
        raise ApiError(
            409,
            "email_taken" if taken_email else "username_taken",
            "Email already registered" if taken_email else "Username already taken",
        )
    db.refresh(parent)
    db.refresh(child)

    child_token = create_child_token(child.id, parent.id)
    return RegisterResponse(
        token=child_token,
        user=_user_out(child, parent),
        parentToken=create_parent_token(parent.id),
        childToken=child_token,
        parent=_parent_out(parent),
        child=_child_to_out(child),
    )


@router.post("/auth/login", response_model=LoginResponse)
def login(body: LoginRequest, db: Session = Depends(get_db)):
    ident = (body.identifier or body.email or "").strip()
    parent, selected = _resolve_login_account(db, ident)

    if not parent or not verify_password(body.password, parent.hashed_password):
        raise ApiError(401, "invalid_credentials", "Invalid email/username or password")

    children = db.query(Child).filter(Child.parent_id == parent.id).order_by(Child.id).all()
    if not children:
        raise ApiError(404, "no_child_profile", "This account has no child profile yet")
    if selected is None:
        selected = children[0]

    return LoginResponse(
        token=create_child_token(selected.id, parent.id),
        user=_user_out(selected, parent),
        parentToken=create_parent_token(parent.id),
        parent=_parent_out(parent),
        children=[_child_to_summary(c) for c in children],
    )


@router.post("/auth/logout", status_code=204)
def logout() -> Response:
    return Response(status_code=204)


@router.post("/auth/children/{child_id}/select", response_model=SelectChildResponse)
def select_child(
    child_id: int,
    body: SelectChildRequest,
    credentials: HTTPAuthorizationCredentials = Depends(_bearer),
    db: Session = Depends(get_db),
):
    try:
        payload = decode_token(credentials.credentials)
    except JWTError:
        raise HTTPException(401, "Invalid or expired token")

    token_type = payload.get("type")
    if token_type == "parent":
        parent_id = int(payload["sub"])
    elif token_type == "child":
        if not body.parentPassword:
            raise HTTPException(400, "parentPassword is required when switching profiles")
        current_child = db.query(Child).filter(Child.id == int(payload["sub"])).first()
        if not current_child:
            raise HTTPException(401, "Session invalid")
        parent = db.query(Parent).filter(Parent.id == current_child.parent_id).first()
        if not parent or not verify_password(body.parentPassword, parent.hashed_password):
            raise ApiError(401, "wrong_parent_password", "Incorrect parent password")
        parent_id = parent.id
    else:
        raise HTTPException(401, "Invalid token type")

    child = db.query(Child).filter(
        Child.id == child_id, Child.parent_id == parent_id
    ).first()
    if not child:
        raise HTTPException(404, "Child not found or does not belong to this parent")

    parent = db.get(Parent, parent_id)
    return SelectChildResponse(
        token=create_child_token(child.id, parent_id),
        user=_user_out(child, parent),
    )


@router.get("/me")
def get_me(current_user=Depends(get_current_user), db: Session = Depends(get_db)):
    if isinstance(current_user, Parent):
        return {
            "id": current_user.id,
            "name": current_user.name,
            "email": current_user.email,
            "role": "parent",
        }
    parent = db.get(Parent, current_user.parent_id)
    return _user_out(current_user, parent)


@router.get("/users/check-username", response_model=UsernameCheckResponse)
def check_username(
    u: str = Query(..., min_length=1),
    db: Session = Depends(get_db),
):
    return UsernameCheckResponse(available=not _username_taken(db, u))
