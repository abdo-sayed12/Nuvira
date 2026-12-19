from backend.auth_middleware import UserIdentity, decode_supabase_jwt


def _decode_token(token: str) -> UserIdentity:
    """Compatibility wrapper validating a Supabase JWT token."""
    return decode_supabase_jwt(token)
