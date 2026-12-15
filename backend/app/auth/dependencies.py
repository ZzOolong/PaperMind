from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.auth.security import invalid_credentials, read_token
from app.core.config import Settings
from app.db.models import User
from app.db.session import DatabaseSession

bearer_auth = HTTPBearer(auto_error=False)


def request_settings(request: Request) -> Settings:
    return request.app.state.settings


RequestSettings = Annotated[Settings, Depends(request_settings)]


def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_auth)],
    session: DatabaseSession,
    settings: RequestSettings,
) -> User:
    if credentials is None:
        raise invalid_credentials()
    user = session.get(User, read_token(credentials.credentials, settings))
    if user is None:
        raise invalid_credentials()
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]
