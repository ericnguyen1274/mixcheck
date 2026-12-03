import uuid

from fastapi import APIRouter, Response, status

from app.api.deps import CurrentUser, PageDep, SessionDep
from app.api.v1.responses import errors
from app.schemas.common import Page
from app.schemas.comparison import ComparisonCreate, ComparisonOut, ComparisonSummary
from app.services import comparisons

router = APIRouter(prefix="/comparisons", tags=["comparisons"], responses=errors(401))


@router.post(
    "",
    response_model=ComparisonOut,
    status_code=status.HTTP_201_CREATED,
    responses={200: {"description": "This pair already existed"}, **errors(404, 409, 422)},
)
def create(body: ComparisonCreate, response: Response, user: CurrentUser, session: SessionDep):
    comparison, created = comparisons.create(session, user, body.job_a_id, body.job_b_id)
    if not created:
        response.status_code = status.HTTP_200_OK
    return comparison


@router.get("", response_model=Page[ComparisonSummary], responses=errors(422))
def list_comparisons(user: CurrentUser, session: SessionDep, page: PageDep):
    items, total = comparisons.history(session, user, page.limit, page.offset)
    return Page(items=items, total=total, limit=page.limit, offset=page.offset)


@router.get("/{comparison_id}", response_model=ComparisonOut, responses=errors(404))
def get_comparison(comparison_id: uuid.UUID, user: CurrentUser, session: SessionDep):
    return comparisons.get(session, user, comparison_id)


@router.delete("/{comparison_id}", status_code=204, responses=errors(404))
def delete_comparison(comparison_id: uuid.UUID, user: CurrentUser, session: SessionDep):
    comparisons.delete(session, user, comparison_id)
    return Response(status_code=204)
