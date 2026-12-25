"""Session cookies.

The access and refresh tokens live in HttpOnly cookies so the browser never
has to keep them in JavaScript.
"""

from fastapi import Response

from backend.security_config import secure_cookies

ACCESS_COOKIE = "nuvira_access_token"
REFRESH_COOKIE = "nuvira_refresh_token"
ACCESS_MAX_AGE = 3600  # 1 hour
REFRESH_MAX_AGE = 60 * 60 * 24 * 7  # 7 days


def set_session_cookies(response: Response, access_token: str, refresh_token: str) -> None:
    """Set the HttpOnly session cookies."""
    response.set_cookie(
        key=ACCESS_COOKIE,
        value=access_token,
        httponly=True,
        secure=secure_cookies(),
        samesite="lax",
        path="/",
        max_age=ACCESS_MAX_AGE,
    )
    response.set_cookie(
        key=REFRESH_COOKIE,
        value=refresh_token,
        httponly=True,
        secure=secure_cookies(),
        samesite="lax",
        path="/",
        max_age=REFRESH_MAX_AGE,
    )


def clear_session_cookies(response: Response) -> None:
    """Remove both session cookies."""
    response.delete_cookie(
        key=ACCESS_COOKIE, path="/", secure=secure_cookies(), httponly=True, samesite="lax"
    )
    response.delete_cookie(
        key=REFRESH_COOKIE, path="/", secure=secure_cookies(), httponly=True, samesite="lax"
    )
