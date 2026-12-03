"""Declarative base and column types shared by all models."""

import uuid
from datetime import datetime

from sqlalchemy import DateTime, FetchedValue, MetaData, Uuid, func, text
from sqlalchemy.dialects.postgresql import DOMAIN, DOUBLE_PRECISION
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

# The migration creates the domain; SQLAlchemy only refers to it.
FINITE_FLOAT = DOMAIN("finite_float", DOUBLE_PRECISION(), create_type=False)


class Base(DeclarativeBase):
    # Matches PostgreSQL's default names, as used in database/schema.sql.
    metadata = MetaData(
        naming_convention={
            "pk": "%(table_name)s_pkey",
            "fk": "%(table_name)s_%(column_0_name)s_fkey",
        }
    )


class UUIDPrimaryKey:
    id: Mapped[uuid.UUID] = mapped_column(
        Uuid, primary_key=True, server_default=text("gen_random_uuid()"), sort_order=-1
    )


class Timestamps:
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), sort_order=100
    )
    # Kept current by a database trigger.
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        server_onupdate=FetchedValue(),
        sort_order=101,
    )
