from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.user import User
from app.models.face_profile import FaceProfile
from app.schemas.face_profile import FaceRegisterRequest, FaceProfileResponse, FaceRegistrationResult
from app.services.face_recognition import face_service
from app.core.config import settings
from app.api.v1.auth import get_current_admin
from app.models.admin import Admin

router = APIRouter(prefix="/face-profiles", tags=["Facial Profiles"])


@router.post("/register", response_model=FaceRegistrationResult)
def register_face_profile(
    req: FaceRegisterRequest,
    db: Session = Depends(get_db),
    current_admin: Admin = Depends(get_current_admin),
):
    """
    Registers or updates a user's facial representation.
    Processes multi-frame webcam samples, rejects improper frames,
    generates a normalized centroid embedding, and stores it in MySQL.
    """
    user = db.query(User).filter(User.id == req.user_id, User.admin_id == current_admin.id).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    if not req.images or len(req.images) < 1:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="At least 1 face image sample is required.")

    valid_embeddings: List[List[float]] = []
    errors: List[str] = []

    for idx, base64_img in enumerate(req.images):
        try:
            bgr_img = face_service.decode_base64_image(base64_img)
            embedding, meta = face_service.extract_face_embedding(bgr_img, enforce_single_face=True)
            valid_embeddings.append(embedding)
        except Exception as e:
            errors.append(f"Sample #{idx + 1}: {str(e)}")

    if not valid_embeddings:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Face registration failed. All samples were rejected: {'; '.join(errors)}",
        )

    # Compute centroid representation from valid samples
    final_embedding = face_service.aggregate_embeddings(valid_embeddings)

    # Check if face profile already exists for this user
    existing_profile = db.query(FaceProfile).filter(FaceProfile.user_id == user.id).first()
    if existing_profile:
        existing_profile.model_name = settings.FACE_MODEL_NAME
        existing_profile.model_version = "1.0"
        existing_profile.embedding_data = final_embedding
        existing_profile.sample_count = len(valid_embeddings)
    else:
        new_profile = FaceProfile(
            user_id=user.id,
            model_name=settings.FACE_MODEL_NAME,
            model_version="1.0",
            embedding_data=final_embedding,
            sample_count=len(valid_embeddings),
        )
        db.add(new_profile)

    db.commit()

    return FaceRegistrationResult(
        success=True,
        message=f"Facial data registered successfully for {user.full_name} using {len(valid_embeddings)} sample(s).",
        user_id=user.id,
        user_name=user.full_name,
        sample_count=len(valid_embeddings),
    )


@router.get("/{user_id}", response_model=FaceProfileResponse)
def get_face_profile(
    user_id: int,
    db: Session = Depends(get_db),
    current_admin: Admin = Depends(get_current_admin),
):
    """Retrieves biometric profile metadata for a user (without exposing raw vector data)."""
    profile = (
        db.query(FaceProfile)
        .join(User, FaceProfile.user_id == User.id)
        .filter(FaceProfile.user_id == user_id, User.admin_id == current_admin.id)
        .first()
    )
    if not profile:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No face profile found for this user.")

    return profile


@router.delete("/{user_id}", status_code=status.HTTP_200_OK)
def delete_face_profile(
    user_id: int,
    db: Session = Depends(get_db),
    current_admin: Admin = Depends(get_current_admin),
):
    """Deletes the facial profile of a user (biometric deletion policy)."""
    profile = (
        db.query(FaceProfile)
        .join(User, FaceProfile.user_id == User.id)
        .filter(FaceProfile.user_id == user_id, User.admin_id == current_admin.id)
        .first()
    )
    if not profile:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Face profile not found.")

    db.delete(profile)
    db.commit()
    return {"message": "Facial biometric data deleted successfully."}
