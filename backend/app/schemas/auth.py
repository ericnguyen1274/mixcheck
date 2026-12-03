import re
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, Field

EMAIL = re.compile(r"[^@\s\x00]+@[^@\s\x00]+\.[^@\s\x00]+")


def normalize_email(value: str) -> str:
    value = value.strip().lower()
    if not EMAIL.fullmatch(value):
        raise ValueError("Enter a valid email address")
    return value


def clean_text(value: str) -> str:
    value = value.strip()
    if not value or any(ord(character) < 32 for character in value):
        raise ValueError("Must not be blank or contain control characters")
    return value


Email = Annotated[str, Field(max_length=320), AfterValidator(normalize_email)]
DisplayName = Annotated[str, Field(max_length=80), AfterValidator(clean_text)]
NewPassword = Annotated[str, Field(min_length=10, max_length=128)]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class RegisterRequest(StrictModel):
    email: Email
    password: NewPassword
    display_name: DisplayName


class LoginRequest(StrictModel):
    email: Annotated[str, Field(max_length=320)]
    password: Annotated[str, Field(max_length=128)]


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"  # noqa: S105
    expires_in: int
