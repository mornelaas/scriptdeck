from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from scriptdeck.models import ScriptStatus, UserRole


class ScriptBase(BaseModel):
    title: str = Field(min_length=3, max_length=120)
    platform: str | None = None
    hook: str | None = None
    notes: str | None = None
    creator_id: int


class ScriptCreate(ScriptBase):
    pass


class ScriptUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=3, max_length=120)
    status: ScriptStatus | None = None
    platform: str | None = None
    hook: str | None = None
    notes: str | None = None
    creator_id: int | None = None

    @field_validator("title", "status", "creator_id")
    @classmethod
    def reject_null(cls, value: object) -> object:
        """These fields can be left out, but they can't be set to null."""
        if value is None:
            raise ValueError("cannot be null")
        return value


class ScriptOut(ScriptBase):
    model_config = ConfigDict(from_attributes=True)
    id: int
    status: ScriptStatus
    created_at: datetime
    updated_at: datetime


class CreatorBase(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    niche: str | None = None
    handle: str | None = None


class CreatorCreate(CreatorBase):
    pass


class CreatorUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=80)
    niche: str | None = None
    handle: str | None = None

    @field_validator("name")
    @classmethod
    def reject_null(cls, value: object) -> object:
        """Name can be left out, but it can't be set to null."""
        if value is None:
            raise ValueError("cannot be null")
        return value


class CreatorOut(CreatorBase):
    model_config = ConfigDict(from_attributes=True)
    id: int
    owner_id: int
    created_at: datetime


class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(min_length=15, max_length=128)


class UserOut(BaseModel):
    """Show the user, but never show the password or hash."""

    model_config = ConfigDict(from_attributes=True)
    id: int
    email: EmailStr
    role: UserRole
    created_at: datetime


class Token(BaseModel):
    """What the login returns: the access token and its type."""

    access_token: str
    token_type: str
