"""Accounts and authentication."""

import uuid
from datetime import timedelta

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core import security
from app.core.config import Settings
from app.core.exceptions import ConflictError, UnauthorizedError, UnprocessableError
from app.models import User
from app.repositories import users

ACCESS = "access"


def register(session: Session, email: str, password: str, display_name: str) -> User:
    duplicate = ConflictError("An account with this email already exists.", code="email_taken")
    if users.get_by_email(session, email):
        raise duplicate
    user = User(
        email=email, password_hash=security.hash_password(password), display_name=display_name
    )
    session.add(user)
    try:
        session.commit()
    except IntegrityError as exc:  # two registrations at the same moment
        session.rollback()
        raise duplicate from exc
    return user


def login(session: Session, settings: Settings, email: str, password: str) -> str:
    user = users.get_by_email(session, email.strip().lower()) if "\x00" not in email else None
    stored = user.password_hash if user else security.DUMMY_HASH
    if not security.verify_password(stored, password) or not user or not user.is_active:
        raise UnauthorizedError("Incorrect email or password.", code="invalid_credentials")
    return security.create_token(
        settings.jwt_secret.get_secret_value(),
        ACCESS,
        timedelta(minutes=settings.access_token_minutes),
        sub=str(user.id),
        ver=user.token_version,
    )


def user_for_claims(session: Session, user_id: uuid.UUID, token_version: object) -> User:
    user = users.get(session, user_id)
    if not user or not user.is_active or user.token_version != token_version:
        raise UnauthorizedError("Invalid or expired token.")
    return user


def authenticate(session: Session, settings: Settings, token: str) -> User:
    claims = security.decode_token(settings.jwt_secret.get_secret_value(), token, ACCESS)
    return user_for_claims(session, claims["sub"], claims.get("ver"))


def update_profile(session: Session, user: User, display_name: str) -> User:
    user.display_name = display_name
    session.commit()
    session.refresh(user)
    return user


def change_password(session: Session, user: User, current: str, new: str) -> None:
    locked = users.lock(session, user.id)
    if not locked or not security.verify_password(locked.password_hash, current):
        raise UnprocessableError("The current password is incorrect.", code="wrong_password")
    locked.password_hash = security.hash_password(new)
    locked.token_version += 1  # signs out every existing token
    session.commit()
