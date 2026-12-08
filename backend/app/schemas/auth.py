from pydantic import BaseModel, ConfigDict, Field, field_validator
from typing import Optional


class LoginRequest(BaseModel):
    username: str
    password: str


class RegisterRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=50, pattern=r"^[a-zA-Z0-9_.-]+$")
    password: str = Field(..., min_length=6, max_length=72)
    organization_name: Optional[str] = Field(None, max_length=120)

    @field_validator("username", mode="before")
    @classmethod
    def strip_username(cls, v):
        return v.strip() if isinstance(v, str) else v

    @field_validator("organization_name", mode="before")
    @classmethod
    def empty_org_to_none(cls, v):
        if isinstance(v, str) and not v.strip():
            return None
        return v.strip() if isinstance(v, str) else v


class AdminResponse(BaseModel):
    id: int
    username: str
    organization_name: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    admin: Optional[AdminResponse] = None


class TokenData(BaseModel):
    username: Optional[str] = None
