from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from jose import JWTError, jwt
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Annotated

from app.core.database import get_db
from app.services.user_services import UserService
from datetime import timedelta
from app.core.security import create_token
from app.core.config import settings
from app.core.exceptions import CredentialsException
from app.schemas.token import Token, RefreshRequest


router = APIRouter()


def issue_tokens(email: str) -> dict:
    """Return a fresh access/refresh pair for the given user."""
    access_token = create_token(subject=email, token_type="access")
    refresh_token = create_token(
        subject=email,
        expires_delta=timedelta(minutes=settings.REFRESH_TOKEN_EXPIRE_MINUTES),
        token_type="refresh",
    )
    return {"access_token": access_token, "refresh_token": refresh_token, "token_type": "bearer"}


@router.post("/login",response_model=Token)
async def login_for_token(
    form_data: Annotated[OAuth2PasswordRequestForm, Depends()],
    session: AsyncSession = Depends(get_db)
):
    user = await UserService.authenticate_user(
        session= session,
        email= form_data.username,
        password=form_data.password
    )

    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return issue_tokens(user.email)


@router.post("/refresh", response_model=Token)
async def refresh_tokens(
    body: RefreshRequest,
    session: AsyncSession = Depends(get_db)
):
    """
    Exchanges a valid refresh token for a new access/refresh pair.

    Only tokens whose "type" claim is "refresh" are accepted, so an access
    token cannot be used to extend a session.
    """
    try:
        payload = jwt.decode(body.refresh_token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
    except JWTError:
        raise CredentialsException()

    email = payload.get("sub")
    if not email or payload.get("type") != "refresh":
        raise CredentialsException()

    user = await UserService.find_user(session, email)
    if not user:
        raise CredentialsException()

    return issue_tokens(user.email)
