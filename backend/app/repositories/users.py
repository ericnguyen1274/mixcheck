import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import User


def get(session: Session, user_id: uuid.UUID) -> User | None:
    return session.get(User, user_id)


def get_by_email(session: Session, email: str) -> User | None:
    return session.scalar(select(User).where(User.email == email))


def lock(session: Session, user_id: uuid.UUID) -> User | None:
    """Serialises changes that depend on a user's totals, such as the storage quota."""
    statement = select(User).where(User.id == user_id).with_for_update()
    return session.scalar(statement.execution_options(populate_existing=True))
