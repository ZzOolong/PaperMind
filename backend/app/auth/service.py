from sqlalchemy import select
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.orm import Session

from app.auth.schemas import LoginRequest, RegisterRequest
from app.auth.security import hash_password, invalid_credentials, verify_password
from app.core.errors import AppError
from app.db.models import User


def register_user(session: Session, request: RegisterRequest) -> User:
    statement = (
        insert(User)
        .values(
            email=request.email.casefold(),
            password_hash=hash_password(request.password.get_secret_value()),
        )
        .on_conflict_do_nothing(index_elements=[User.email])
        .returning(User)
    )
    user = session.scalar(statement)
    if user is None:
        raise AppError(409, "email_in_use", "An account with this email already exists.")
    session.commit()
    return user


def authenticate_user(session: Session, request: LoginRequest) -> User:
    user = session.scalar(select(User).where(User.email == request.email.casefold()))
    valid_password = verify_password(
        request.password.get_secret_value(), user.password_hash if user else None
    )
    if user is None or not valid_password:
        raise invalid_credentials()
    return user
