from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, Field, ConfigDict


class FaceRegisterRequest(BaseModel):
    user_id: int
    images: List[str] = Field(..., min_length=1, max_length=10, description="List of base64 data URLs captured from camera")


class FaceProfileResponse(BaseModel):
    id: int
    user_id: int
    model_name: str
    model_version: Optional[str]
    sample_count: int
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class FaceRegistrationResult(BaseModel):
    success: bool
    message: str
    user_id: int
    user_name: str
    sample_count: int
