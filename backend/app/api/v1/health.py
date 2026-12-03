"""Liveness and readiness checks."""

import logging

from fastapi import APIRouter
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.api.deps import SessionDep
from app.core.exceptions import ServiceUnavailableError
from app.schemas.common import ErrorResponse, HealthResponse

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/health", tags=["health"])


@router.get("/live", response_model=HealthResponse, summary="Is the process running?")
def live() -> HealthResponse:
    return HealthResponse()


@router.get(
    "/ready",
    response_model=HealthResponse,
    responses={503: {"model": ErrorResponse}},
    summary="Is the database reachable and migrated?",
)
def ready(session: SessionDep) -> HealthResponse:
    try:
        # Fails if no migration has been applied yet.
        revision = session.execute(text("SELECT version_num FROM alembic_version")).scalar()
    except SQLAlchemyError as exc:
        logger.warning("Readiness check failed: %s", type(exc).__name__)
        raise ServiceUnavailableError("The database is not ready.") from exc
    if revision is None:
        raise ServiceUnavailableError("The database is not ready.")
    return HealthResponse()
