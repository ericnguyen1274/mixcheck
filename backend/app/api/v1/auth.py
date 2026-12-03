from fastapi import APIRouter, Depends, status

from app.api.deps import SessionDep, SettingsDep, limit_auth_attempts
from app.api.v1.responses import errors
from app.schemas.auth import LoginRequest, RegisterRequest, TokenResponse
from app.schemas.user import UserOut
from app.services import auth

router = APIRouter(prefix="/auth", tags=["auth"], dependencies=[Depends(limit_auth_attempts)])


@router.post(
    "/register",
    response_model=UserOut,
    status_code=status.HTTP_201_CREATED,
    responses=errors(409, 422, 429),
)
def register(body: RegisterRequest, session: SessionDep):
    return auth.register(session, body.email, body.password, body.display_name)


@router.post("/login", response_model=TokenResponse, responses=errors(401, 422, 429))
def login(body: LoginRequest, session: SessionDep, settings: SettingsDep):
    token = auth.login(session, settings, body.email, body.password)
    return TokenResponse(access_token=token, expires_in=settings.access_token_minutes * 60)
