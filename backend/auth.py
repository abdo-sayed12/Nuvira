import jwt
from fastapi import HTTPException

from backend.auth_middleware import SupabaseConfig, UserIdentity
from backend.token_verifier import TokenVerificationError, TokenVerificationUnavailable, get_verifier

def _decode_token(token: str) -> UserIdentity:
    """
    Compatibility layer for token decoding. 
    Validates the JWT signature and returns a UserIdentity object.
    """
    config = SupabaseConfig()
    verifier = get_verifier(config.url or "", config.jwt_secret or "")
    if verifier is None:
        raise HTTPException(
            status_code=500,
            detail="Server authentication not configured. Contact administrator.",
        )

    try:
        payload = verifier.verify(token)

        user_id = payload.get("sub")
        email = payload.get("email")
        email_verified = payload.get("email_verified", False)

        if not user_id:
            raise HTTPException(status_code=401, detail="Invalid token: missing user ID")

        return UserIdentity(
            user_id=user_id,
            email=email,
            email_verified=email_verified
        )
    except TokenVerificationUnavailable:
        raise HTTPException(status_code=503, detail="Authentication is temporarily unavailable")
    except (TokenVerificationError, jwt.InvalidTokenError):
        raise HTTPException(status_code=401, detail="Invalid authentication token")
