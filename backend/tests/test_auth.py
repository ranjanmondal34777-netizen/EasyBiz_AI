import httpx
import pytest


@pytest.mark.asyncio
async def test_register_and_login_flow(client: httpx.AsyncClient) -> None:
    register_res = await client.post(
        "/api/v1/auth/register",
        json={
            "name": "Aarav Sharma",
            "email": "aarav@example.com",
            "phone": "+919876543210",
            "password": "StrongPassword123!",
        },
    )
    assert register_res.status_code == 201, register_res.text
    data = register_res.json()
    assert data["user"]["email"] == "aarav@example.com"
    assert data["tokens"]["access_token"]
    assert data["tokens"]["refresh_token"]
    assert data["tokens"]["token_type"] == "bearer"

    # Duplicate email should fail with 409 Conflict
    dup_res = await client.post(
        "/api/v1/auth/register",
        json={
            "name": "Aarav Duplicate",
            "email": "aarav@example.com",
            "password": "StrongPassword123!",
        },
    )
    assert dup_res.status_code == 409

    # Login with valid credentials
    login_res = await client.post(
        "/api/v1/auth/login",
        json={
            "email": "aarav@example.com",
            "password": "StrongPassword123!",
        },
    )
    assert login_res.status_code == 200
    login_data = login_res.json()
    assert login_data["user"]["id"] == data["user"]["id"]
    assert login_data["tokens"]["access_token"]

    # Login with wrong password should fail with 401
    bad_login = await client.post(
        "/api/v1/auth/login",
        json={
            "email": "aarav@example.com",
            "password": "WrongPassword!",
        },
    )
    assert bad_login.status_code == 401
