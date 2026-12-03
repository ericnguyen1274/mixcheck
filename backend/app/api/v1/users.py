from fastapi import APIRouter, Depends, Response, status

from app.api.deps import CurrentUser, SessionDep, SettingsDep, limit_auth_attempts
from app.api.v1.responses import errors
from app.schemas.user import PasswordChange, ProfileUpdate, UserOut, UserStats
from app.services import auth, users

router = APIRouter(prefix="/users", tags=["users"], responses=errors(401))


@router.get("/me", response_model=UserOut)
def me(user: CurrentUser):
    return user


@router.patch("/me", response_model=UserOut, responses=errors(422))
def update_me(body: ProfileUpdate, user: CurrentUser, session: SessionDep):
    return auth.update_profile(session, user, body.display_name)


@router.put(
    "/me/password",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=errors(422, 429),
    dependencies=[Depends(limit_auth_attempts)],
)
def change_password(body: PasswordChange, user: CurrentUser, session: SessionDep):
    auth.change_password(session, user, body.current_password, body.new_password)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/me/stats", response_model=UserStats)
def my_stats(user: CurrentUser, session: SessionDep, settings: SettingsDep):
    return users.stats(session, settings, user)
