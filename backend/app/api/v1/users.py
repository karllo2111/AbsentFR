from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from sqlalchemy import or_

from app.db.session import get_db
from app.models.user import User
from app.models.face_profile import FaceProfile
from app.schemas.user import UserCreate, UserUpdate, UserResponse, UserListResponse
from app.api.v1.auth import get_current_admin
from app.models.admin import Admin

router = APIRouter(prefix="/users", tags=["Users"])


@router.get("", response_model=UserListResponse)
def list_users(
    page: int = Query(1, ge=1, description="Page number"),
    limit: int = Query(10, ge=1, le=100, description="Items per page"),
    search: Optional[str] = Query(None, description="Search by name or identity number"),
    department: Optional[str] = Query(None, description="Filter by department"),
    is_active: Optional[bool] = Query(None, description="Filter active/inactive"),
    has_face: Optional[bool] = Query(None, description="Filter by facial registration status"),
    db: Session = Depends(get_db),
    current_admin: Admin = Depends(get_current_admin),
):
    """Lists registered users belonging to the active admin with search, filtering, and pagination."""
    query = db.query(User).filter(User.admin_id == current_admin.id)

    if search:
        search_filter = f"%{search.strip()}%"
        query = query.filter(
            or_(
                User.full_name.ilike(search_filter),
                User.identity_number.ilike(search_filter),
                User.email.ilike(search_filter),
            )
        )

    if department:
        query = query.filter(User.department == department)

    if is_active is not None:
        query = query.filter(User.is_active == is_active)

    if has_face is not None:
        if has_face:
            query = query.join(FaceProfile, User.id == FaceProfile.user_id)
        else:
            query = query.outerjoin(FaceProfile, User.id == FaceProfile.user_id).filter(FaceProfile.id == None)

    total = query.count()
    users = (
        query.order_by(User.created_at.desc())
        .offset((page - 1) * limit)
        .limit(limit)
        .all()
    )

    items = []
    for user in users:
        items.append(
            UserResponse(
                id=user.id,
                identity_number=user.identity_number,
                full_name=user.full_name,
                email=user.email,
                department=user.department,
                is_active=user.is_active,
                has_face_profile=user.face_profile is not None,
                created_at=user.created_at,
                updated_at=user.updated_at,
            )
        )

    return UserListResponse(total=total, page=page, limit=limit, items=items)


@router.post("", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def create_user(
    user_in: UserCreate,
    db: Session = Depends(get_db),
    current_admin: Admin = Depends(get_current_admin),
):
    """Creates a new user record scoped to the current administrator."""
    # Check identity number uniqueness within this admin
    existing_id = (
        db.query(User)
        .filter(
            User.admin_id == current_admin.id,
            User.identity_number == user_in.identity_number.strip(),
        )
        .first()
    )
    if existing_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"User with ID number '{user_in.identity_number}' already exists.",
        )

    # Check email uniqueness within this admin if provided
    if user_in.email:
        existing_email = (
            db.query(User)
            .filter(
                User.admin_id == current_admin.id,
                User.email == user_in.email.strip().lower(),
            )
            .first()
        )
        if existing_email:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"User with email '{user_in.email}' already exists.",
            )

    new_user = User(
        admin_id=current_admin.id,
        identity_number=user_in.identity_number.strip(),
        full_name=user_in.full_name.strip(),
        email=user_in.email.strip().lower() if user_in.email else None,
        department=user_in.department.strip() if user_in.department else None,
        is_active=user_in.is_active,
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)

    return UserResponse(
        id=new_user.id,
        identity_number=new_user.identity_number,
        full_name=new_user.full_name,
        email=new_user.email,
        department=new_user.department,
        is_active=new_user.is_active,
        has_face_profile=False,
        created_at=new_user.created_at,
        updated_at=new_user.updated_at,
    )


@router.get("/{user_id}", response_model=UserResponse)
def get_user(
    user_id: int,
    db: Session = Depends(get_db),
    current_admin: Admin = Depends(get_current_admin),
):
    """Retrieves user profile by ID for the active administrator."""
    user = db.query(User).filter(User.id == user_id, User.admin_id == current_admin.id).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    return UserResponse(
        id=user.id,
        identity_number=user.identity_number,
        full_name=user.full_name,
        email=user.email,
        department=user.department,
        is_active=user.is_active,
        has_face_profile=user.face_profile is not None,
        created_at=user.created_at,
        updated_at=user.updated_at,
    )


@router.put("/{user_id}", response_model=UserResponse)
def update_user(
    user_id: int,
    user_in: UserUpdate,
    db: Session = Depends(get_db),
    current_admin: Admin = Depends(get_current_admin),
):
    """Updates user information scoped to the active administrator."""
    user = db.query(User).filter(User.id == user_id, User.admin_id == current_admin.id).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    if user_in.identity_number and user_in.identity_number.strip() != user.identity_number:
        existing_id = (
            db.query(User)
            .filter(
                User.admin_id == current_admin.id,
                User.identity_number == user_in.identity_number.strip(),
            )
            .first()
        )
        if existing_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Identity number '{user_in.identity_number}' is already in use.",
            )
        user.identity_number = user_in.identity_number.strip()

    if user_in.email is not None:
        email_str = user_in.email.strip().lower() if user_in.email else None
        if email_str != user.email:
            if email_str:
                existing_email = (
                    db.query(User)
                    .filter(User.admin_id == current_admin.id, User.email == email_str)
                    .first()
                )
                if existing_email:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail=f"Email '{email_str}' is already in use.",
                    )
            user.email = email_str

    if user_in.full_name is not None:
        user.full_name = user_in.full_name.strip()

    if user_in.department is not None:
        user.department = user_in.department.strip() if user_in.department else None

    if user_in.is_active is not None:
        user.is_active = user_in.is_active

    db.commit()
    db.refresh(user)

    return UserResponse(
        id=user.id,
        identity_number=user.identity_number,
        full_name=user.full_name,
        email=user.email,
        department=user.department,
        is_active=user.is_active,
        has_face_profile=user.face_profile is not None,
        created_at=user.created_at,
        updated_at=user.updated_at,
    )


@router.delete("/{user_id}", status_code=status.HTTP_200_OK)
def delete_user(
    user_id: int,
    db: Session = Depends(get_db),
    current_admin: Admin = Depends(get_current_admin),
):
    """Deletes a user belonging to the active admin along with associated face profiles and attendance records."""
    user = db.query(User).filter(User.id == user_id, User.admin_id == current_admin.id).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    db.delete(user)
    db.commit()
    return {"message": f"User '{user.full_name}' and related records were deleted successfully."}
