"""User management endpoints — create, list, update, deactivate."""
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from database import get_db
from models import User, AuditLog
from schemas import UserCreate, UserUpdate, UserOut
from auth import hash_password, get_current_user, require_admin

router = APIRouter(prefix="/api/users", tags=["Users"])


@router.get("", response_model=List[UserOut])
def list_users(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Return all users. Any authenticated user can view the list (needed for CAB assignment)."""
    return db.query(User).order_by(User.name).all()


@router.get("/cab-members", response_model=List[UserOut])
def list_cab_members(
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    """Return active CAB members only — used when assigning reviewers to a change."""
    return (
        db.query(User)
        .filter(User.role == "CAB Member", User.is_active == True)
        .order_by(User.name)
        .all()
    )


@router.post("", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def create_user(
    payload: UserCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """Create a new user (Admin only)."""
    if db.query(User).filter(User.email == payload.email).first():
        raise HTTPException(status_code=409, detail="Email already registered")

    user = User(
        name=payload.name,
        email=payload.email,
        password_hash=hash_password(payload.password),
        role=payload.role,
        department=payload.department,
    )
    db.add(user)
    db.flush()

    db.add(AuditLog(
        user_id=current_user.id,
        action="USER_CREATED",
        details=f"Created user {user.email} with role {user.role}",
    ))
    db.commit()
    db.refresh(user)
    return user


@router.get("/{user_id}", response_model=UserOut)
def get_user(
    user_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return user


@router.put("/{user_id}", response_model=UserOut)
def update_user(
    user_id: int,
    payload: UserUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """Update a user's details (Admin only)."""
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    # Prevent removing the last admin
    if payload.role and user.role == "Admin" and payload.role != "Admin":
        admin_count = db.query(User).filter(User.role == "Admin", User.is_active == True).count()
        if admin_count <= 1:
            raise HTTPException(status_code=400, detail="Cannot remove the only admin account")

    update_data = payload.model_dump(exclude_unset=True)
    if "password" in update_data:
        update_data["password_hash"] = hash_password(update_data.pop("password"))

    for field, value in update_data.items():
        setattr(user, field, value)

    db.add(AuditLog(
        user_id=current_user.id,
        action="USER_UPDATED",
        details=f"Updated user {user.email}: {list(update_data.keys())}",
    ))
    db.commit()
    db.refresh(user)
    return user


@router.post("/{user_id}/deactivate", response_model=UserOut)
def deactivate_user(
    user_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """Deactivate a user (soft delete — Admin only)."""
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if user.id == current_user.id:
        raise HTTPException(status_code=400, detail="Cannot deactivate your own account")

    admin_count = db.query(User).filter(User.role == "Admin", User.is_active == True).count()
    if user.role == "Admin" and admin_count <= 1:
        raise HTTPException(status_code=400, detail="Cannot deactivate the only admin account")

    user.is_active = False
    db.add(AuditLog(
        user_id=current_user.id,
        action="USER_DEACTIVATED",
        details=f"Deactivated user {user.email}",
    ))
    db.commit()
    db.refresh(user)
    return user


@router.post("/{user_id}/activate", response_model=UserOut)
def activate_user(
    user_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """Re-activate a previously deactivated user (Admin only)."""
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    user.is_active = True
    db.add(AuditLog(
        user_id=current_user.id,
        action="USER_ACTIVATED",
        details=f"Activated user {user.email}",
    ))
    db.commit()
    db.refresh(user)
    return user
