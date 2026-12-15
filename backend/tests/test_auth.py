from datetime import UTC, datetime, timedelta

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.auth.security import JWT_ALGORITHM, JWT_AUDIENCE, JWT_ISSUER
from app.core.config import Settings
from app.db.models import Paper, User
from app.main import create_app

AUTH_URL = "/api/v1/auth"
TEST_PASSWORD = "Only for pytest fixtures"


def register(client: TestClient, email: str) -> int:
    response = client.post(f"{AUTH_URL}/register", json={"email": email, "password": TEST_PASSWORD})
    assert response.status_code == 201
    assert response.json() == {"id": response.json()["id"], "email": email.casefold()}
    return response.json()["id"]


def login(client: TestClient, email: str) -> dict[str, str]:
    response = client.post(f"{AUTH_URL}/login", json={"email": email, "password": TEST_PASSWORD})
    assert response.status_code == 200
    assert response.json()["token_type"] == "bearer"
    assert response.headers["Cache-Control"] == "no-store"
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_register_login_and_current_user(client: TestClient) -> None:
    user_id = register(client, "Alice@example.com")
    with client.app.state.session_factory() as session:
        stored = session.scalar(select(User).where(User.id == user_id))
        assert stored is not None
        assert stored.password_hash.startswith("$argon2id$")

    response = client.get(f"{AUTH_URL}/me", headers=login(client, "ALICE@example.com"))
    assert response.status_code == 200
    assert response.json() == {"id": user_id, "email": "alice@example.com"}


def test_duplicate_email_conflicts_after_case_normalization(client: TestClient) -> None:
    register(client, "alice@example.com")
    response = client.post(
        f"{AUTH_URL}/register", json={"email": "ALICE@example.com", "password": TEST_PASSWORD}
    )
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "email_in_use"


def test_wrong_password_and_unknown_email_return_same_error(client: TestClient) -> None:
    register(client, "alice@example.com")
    responses = [
        client.post(f"{AUTH_URL}/login", json={"email": email, "password": "incorrect"})
        for email in ("alice@example.com", "unknown@example.com")
    ]
    for response in responses:
        assert response.status_code == 401
        assert response.headers["WWW-Authenticate"] == "Bearer"
    assert responses[0].json() == responses[1].json()


def test_validation_errors_do_not_echo_passwords(client: TestClient) -> None:
    invalid_password = "short-test"
    response = client.post(
        f"{AUTH_URL}/register", json={"email": "alice@example.com", "password": invalid_password}
    )
    assert response.status_code == 422
    assert invalid_password not in response.text
    assert response.json()["detail"][0]["loc"] == ["body", "password"]


@pytest.mark.parametrize("path", [f"{AUTH_URL}/me", "/api/v1/papers/1"])
def test_private_routes_require_bearer_token(client: TestClient, path: str) -> None:
    response = client.get(path)
    assert response.status_code == 401
    assert response.headers["WWW-Authenticate"] == "Bearer"


@pytest.mark.parametrize(
    "failure", ["expired", "wrong_audience", "wrong_signature", "unknown_user"]
)
def test_bad_tokens_are_rejected(client: TestClient, settings: Settings, failure: str) -> None:
    user_id = register(client, "alice@example.com")
    now = datetime.now(UTC)
    claims = {
        "sub": str(user_id),
        "iat": now - timedelta(minutes=5),
        "exp": now + timedelta(minutes=5),
        "iss": JWT_ISSUER,
        "aud": JWT_AUDIENCE,
    }
    assert settings.jwt_secret is not None
    key = settings.jwt_secret.get_secret_value()
    if failure == "expired":
        claims["exp"] = now - timedelta(minutes=1)
    if failure == "wrong_audience":
        claims["aud"] = "other"
    if failure == "wrong_signature":
        key = "different-test-signing-key-for-jwt"
    if failure == "unknown_user":
        claims["sub"] = str(user_id + 1)
    token = jwt.encode(claims, key, algorithm=JWT_ALGORITHM)
    response = client.get(f"{AUTH_URL}/me", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 401
    assert response.json()["detail"]["code"] == "invalid_credentials"


def test_paper_read_is_scoped_to_authenticated_owner(client: TestClient) -> None:
    owner = register(client, "alice@example.com")
    register(client, "bob@example.com")
    with client.app.state.session_factory() as session:
        paper = Paper(user_id=owner, title="Private paper")
        session.add(paper)
        session.commit()
        paper_id = paper.id

    owner_token = login(client, "alice@example.com")
    other_token = login(client, "bob@example.com")
    path = f"/api/v1/papers/{paper_id}"
    allowed = client.get(path, headers=owner_token)
    denied = client.get(f"{path}?user_id={owner}", headers=other_token)
    missing = client.get(f"/api/v1/papers/{paper_id + 1}", headers=owner_token)

    assert allowed.status_code == 200
    assert allowed.json()["title"] == "Private paper"
    assert denied.status_code == missing.status_code == 404
    assert denied.json() == missing.json()


def test_login_fails_closed_without_signing_secret(settings: Settings) -> None:
    app = create_app(settings.model_copy(update={"jwt_secret": None}))
    with TestClient(app) as client:
        response = client.post(
            f"{AUTH_URL}/login", json={"email": "alice@example.com", "password": TEST_PASSWORD}
        )
    assert response.status_code == 503
    assert response.json()["detail"]["code"] == "auth_not_configured"


def test_cors_allows_only_configured_origins(client: TestClient, settings: Settings) -> None:
    headers = {
        "Access-Control-Request-Method": "GET",
        "Access-Control-Request-Headers": "authorization",
    }
    allowed_origin = settings.cors_origins[0]
    allowed = client.options(f"{AUTH_URL}/me", headers={**headers, "Origin": allowed_origin})
    denied = client.options(f"{AUTH_URL}/me", headers={**headers, "Origin": "https://other.test"})
    assert allowed.status_code == 200
    assert allowed.headers["Access-Control-Allow-Origin"] == allowed_origin
    assert denied.status_code == 400
    assert "Access-Control-Allow-Origin" not in denied.headers
