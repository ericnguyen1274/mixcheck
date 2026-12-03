import uuid
from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.auth import DisplayName, NewPassword, StrictModel


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    display_name: str
    created_at: datetime


class ProfileUpdate(StrictModel):
    display_name: DisplayName


class PasswordChange(StrictModel):
    current_password: Annotated[str, Field(max_length=128)]
    new_password: NewPassword


class Limits(BaseModel):
    max_upload_bytes: int
    max_duration_seconds: int
    quota_bytes: int


class UserStats(BaseModel):
    track_count: int
    analyzed_track_count: int
    active_job_count: int
    comparison_count: int
    storage_bytes: int
    limits: Limits
