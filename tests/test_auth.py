import pytest
from httpx import AsyncClient
from typing import Any
from app.models import User
from app.core.security import get_password_hash
from tests.conftest import TestingSessionLocal


@pytest.mark.asyncio(loop_scope="session")
async def test_successful_login(async_client: AsyncClient, setup_database: Any) -> None:

    async with TestingSessionLocal() as session:
        hashed_pw = get_password_hash("strongpassword123")
        test_user = User(
            email="testuser@example.com",
            hashed_password=hashed_pw
        )
        session.add(test_user)
        await session.commit()


    login_data = {
        "username": "testuser@example.com",
        "password": "strongpassword123",
        "grant_type": "password" 
    }

    headers = {
        "Content-Type": "application/x-www-form-urlencoded"
    }

    response = await async_client.post("/auth/login", data=login_data, headers=headers)

    assert response.status_code == 200

    data = response.json()

    assert "access_token" in data
    assert "refresh_token" in data
    assert data["token_type"] == "bearer"

    
@pytest.mark.asyncio(loop_scope="session")
async def test_login_wrong_password(async_client: AsyncClient, setup_database: Any) -> None:

    async with TestingSessionLocal() as session:
        hashed_pw = get_password_hash("strongpassword123")
        test_user = User(
            email="testuser@example.com",
            hashed_password=hashed_pw
        )
        session.add(test_user)
        await session.commit()


    login_data = {
        "username": "testuser@example.com",
        "password": "strongpassword13",
        "grant_type": "password" 
    }

    headers = {
        "Content-Type": "application/x-www-form-urlencoded"
    }

    response = await async_client.post("/auth/login", data=login_data, headers=headers)

    assert response.status_code == 401


async def _login(async_client: AsyncClient) -> dict:
    async with TestingSessionLocal() as session:
        session.add(User(email="tokens@example.com", hashed_password=get_password_hash("strongpassword123")))
        await session.commit()

    response = await async_client.post(
        "/auth/login",
        data={"username": "tokens@example.com", "password": "strongpassword123", "grant_type": "password"},
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    assert response.status_code == 200
    return response.json()


@pytest.mark.asyncio(loop_scope="session")
async def test_refresh_token_is_not_an_access_token(async_client: AsyncClient, setup_database: Any) -> None:
    tokens = await _login(async_client)

    ok = await async_client.get("/users/me", headers={"Authorization": f"Bearer {tokens['access_token']}"})
    assert ok.status_code == 200

    rejected = await async_client.get("/users/me", headers={"Authorization": f"Bearer {tokens['refresh_token']}"})
    assert rejected.status_code == 401


@pytest.mark.asyncio(loop_scope="session")
async def test_refresh_returns_new_working_access_token(async_client: AsyncClient, setup_database: Any) -> None:
    tokens = await _login(async_client)

    response = await async_client.post("/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert response.status_code == 200
    new_access = response.json()["access_token"]

    me = await async_client.get("/users/me", headers={"Authorization": f"Bearer {new_access}"})
    assert me.status_code == 200
    assert me.json()["email"] == "tokens@example.com"


@pytest.mark.asyncio(loop_scope="session")
async def test_refresh_rejects_access_token(async_client: AsyncClient, setup_database: Any) -> None:
    tokens = await _login(async_client)

    response = await async_client.post("/auth/refresh", json={"refresh_token": tokens["access_token"]})
    assert response.status_code == 401


@pytest.mark.asyncio(loop_scope="session")
async def test_refresh_rejects_garbage(async_client: AsyncClient, setup_database: Any) -> None:
    response = await async_client.post("/auth/refresh", json={"refresh_token": "not-a-jwt"})
    assert response.status_code == 401
