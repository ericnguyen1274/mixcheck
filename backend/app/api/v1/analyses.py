import gzip
import uuid
from typing import Literal

from fastapi import APIRouter, Request, Response, status

from app.api.deps import CurrentUser, PageDep, SessionDep, StorageDep
from app.api.v1.responses import errors
from app.schemas.analysis import HistoryItem, JobOut, ResultOut
from app.schemas.common import Page
from app.services import analyses

router = APIRouter(tags=["analyses"], responses=errors(401))


@router.post(
    "/tracks/{track_id}/analyses",
    response_model=JobOut,
    status_code=status.HTTP_202_ACCEPTED,
    responses=errors(404, 409),
    summary="Queue an analysis",
)
def start_analysis(track_id: uuid.UUID, user: CurrentUser, session: SessionDep):
    return analyses.start(session, user, track_id)


@router.get("/analyses", response_model=Page[HistoryItem], responses=errors(422))
def history(
    user: CurrentUser,
    session: SessionDep,
    page: PageDep,
    track_id: uuid.UUID | None = None,
    status: Literal["queued", "running", "succeeded", "failed"] | None = None,
):
    items, total = analyses.history(session, user, track_id, status, page.limit, page.offset)
    return Page(items=items, total=total, limit=page.limit, offset=page.offset)


@router.get("/analyses/{job_id}", response_model=JobOut, responses=errors(404))
def job_status(job_id: uuid.UUID, user: CurrentUser, session: SessionDep):
    return analyses.get(session, user, job_id)[0]


@router.get("/analyses/{job_id}/result", response_model=ResultOut, responses=errors(404, 409))
def result(job_id: uuid.UUID, user: CurrentUser, session: SessionDep):
    return analyses.result(session, user, job_id)


@router.get(
    "/analyses/{job_id}/visualization",
    responses=errors(404, 409),
    summary="Waveform peaks, average spectrum and spectrogram",
)
def visualization(
    job_id: uuid.UUID,
    request: Request,
    user: CurrentUser,
    session: SessionDep,
    storage: StorageDep,
):
    data = analyses.artifact(session, storage, user, job_id)
    headers = {"Cache-Control": "private, max-age=3600", "Vary": "Accept-Encoding"}
    if "gzip" in request.headers.get("accept-encoding", ""):
        headers["Content-Encoding"] = "gzip"
    else:
        data = gzip.decompress(data)
    return Response(data, media_type="application/json", headers=headers)
