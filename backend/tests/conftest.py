import os
import uuid

import pytest

# must be set before app modules import the engine
os.environ["DATABASE_URL"] = f"sqlite:///./test_{uuid.uuid4().hex[:8]}.db"
os.environ["SECRET_KEY"] = "test-secret-key"
os.environ["ENVIRONMENT"] = "test"
os.environ["RATE_LIMIT_REQUESTS"] = "10000"

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402


@pytest.fixture(scope="session")
def client():
    db_file = os.environ["DATABASE_URL"].replace("sqlite:///", "")
    with TestClient(app) as test_client:
        yield test_client
    from app.core.database import engine

    engine.dispose()
    if os.path.exists(db_file):
        os.remove(db_file)


@pytest.fixture(scope="session")
def owner(client):
    """Register the primary test workspace; returns auth headers + user info."""
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "email": "owner@finsightdemo.in",
            "password": "s3cure-pass!",
            "full_name": "Asha Verma",
            "workspace_name": "Asha Consulting",
            "workspace_kind": "freelancer",
            "monthly_income": "150000",
        },
    )
    assert resp.status_code == 201, resp.text
    tokens = resp.json()
    return {"headers": {"Authorization": f"Bearer {tokens['access_token']}"}, "tokens": tokens}


@pytest.fixture(scope="session")
def viewer(client, owner):
    """A viewer-role user inside the owner's workspace."""
    resp = client.post(
        "/api/v1/auth/users",
        json={
            "email": "viewer@finsightdemo.in",
            "password": "viewer-pass1",
            "full_name": "View Only",
            "role": "viewer",
        },
        headers=owner["headers"],
    )
    assert resp.status_code == 201, resp.text
    login = client.post(
        "/api/v1/auth/login",
        json={"email": "viewer@finsightdemo.in", "password": "viewer-pass1"},
    )
    assert login.status_code == 200
    return {"headers": {"Authorization": f"Bearer {login.json()['access_token']}"}}


@pytest.fixture(scope="session")
def other_tenant(client):
    """A completely separate workspace, for tenant-isolation tests."""
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "email": "stranger@otherco.in",
            "password": "stranger-pass1",
            "full_name": "Other Owner",
            "workspace_name": "Other Co",
            "workspace_kind": "business",
        },
    )
    assert resp.status_code == 201
    return {"headers": {"Authorization": f"Bearer {resp.json()['access_token']}"}}
