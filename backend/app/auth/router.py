from fastapi import APIRouter, Response

from app.auth.dependencies import CurrentUser, RequestSettings
from app.auth.schemas import LoginRequest, RegisterRequest, TokenResponse, UserResponse
from app.auth.security import issue_token, signing_key
from app.auth.service import authenticate_user, register_user
from app.core.errors import ErrorResponse
from app.db.session import DatabaseSession

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", status_code=201, responses={409: {"model": ErrorResponse}})
def register(payload: RegisterRequest, session: DatabaseSession) -> UserResponse:
    return UserResponse.model_validate(register_user(session, payload))


@router.post("/login", responses={401: {"model": ErrorResponse}, 503: {"model": ErrorResponse}})
def login(
    payload: LoginRequest, response: Response, session: DatabaseSession, settings: RequestSettings
) -> TokenResponse:
    signing_key(settings)
    user = authenticate_user(session, payload)
    response.headers["Cache-Control"] = "no-store"
    return TokenResponse(access_token=issue_token(user.id, settings))


@router.get("/me", responses={401: {"model": ErrorResponse}, 503: {"model": ErrorResponse}})
def me(user: CurrentUser) -> UserResponse:
    return UserResponse.model_validate(user)
