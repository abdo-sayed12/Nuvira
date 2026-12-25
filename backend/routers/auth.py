"""Session endpoints: establish, refresh, inspect and end a login."""

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import JSONResponse

from backend.auth_middleware import UserIdentity, get_verified_user
from backend.providers import get_auth_service
from backend.schemas import SessionRequest
from backend.services.auth_service import AuthService
from backend.services.session import (
    REFRESH_COOKIE,
    clear_session_cookies,
    set_session_cookies,
)

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/session")
async def establish_session(
    request: SessionRequest,
    service: AuthService = Depends(get_auth_service),
):
    if not request.access_token or not request.refresh_token:
        return JSONResponse({"authenticated": False})

    if not service.is_valid_token(request.access_token):
        return JSONResponse({"authenticated": False})

    response = JSONResponse({"authenticated": True})
    set_session_cookies(response, request.access_token, request.refresh_token)
    return response


@router.post("/refresh")
async def refresh_session(
    request: Request,
    service: AuthService = Depends(get_auth_service),
):
    refresh_token = request.cookies.get(REFRESH_COOKIE)
    if not refresh_token or not service.can_refresh():
        raise HTTPException(status_code=401, detail="Authentication required")

    tokens = await service.refresh(refresh_token)
    if not tokens or not service.is_valid_token(tokens.get("access_token", "")):
        response = JSONResponse({"authenticated": False}, status_code=401)
        clear_session_cookies(response)
        return response

    response = JSONResponse({"authenticated": True})
    set_session_cookies(response, tokens["access_token"], tokens["refresh_token"])
    return response


@router.post("/logout")
async def logout(response: Response):
    clear_session_cookies(response)
    return {"authenticated": False}


@router.get("/session")
async def session(user: UserIdentity = Depends(get_verified_user)):
    return {"authenticated": True, "user": {"id": user.user_id, "email": user.email}}
