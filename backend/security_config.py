"""Environment-driven security settings shared across the backend.

Every value here is read from the process environment when it is asked for, so
a deployment (or a test) can change it without re-importing anything. Nothing
in this module has side effects and it imports nothing heavy.

The variables are documented for operators in backend/config.example.py.
"""

import ipaddress
import logging
import os
from typing import List, Union

logger = logging.getLogger(__name__)

# Identity used by the development authentication fallback (see auth_middleware).
DEVELOPMENT_FALLBACK_USER_ID = "dev-fallback-user-1234"
DEVELOPMENT_FALLBACK_EMAIL = "dev@nuvira.local"

ENVIRONMENT_VAR = "ENVIRONMENT"
DEV_FALLBACK_VAR = "ALLOW_DEV_FALLBACK"
TRUSTED_PROXY_VAR = "TRUSTED_PROXY_IPS"

Network = Union[ipaddress.IPv4Network, ipaddress.IPv6Network]

# Bad TRUSTED_PROXY_IPS entries are logged once each, not once per request.
_unparsable_proxy_entries = set()


def environment() -> str:
    """Deployment environment name. "development" when ENVIRONMENT is unset."""
    return (os.getenv(ENVIRONMENT_VAR) or "development").strip().lower()


def is_production() -> bool:
    return environment() == "production"


def dev_fallback_enabled() -> bool:
    """Whether a request with no valid token may authenticate as the dev user.

    Two conditions, both required:

    * ENVIRONMENT is not "production" - production never gets the fallback,
      whatever ALLOW_DEV_FALLBACK says;
    * ALLOW_DEV_FALLBACK is exactly "true" (that literal string, lower case).

    Anything else leaves the fallback off, which is the default.
    """
    if is_production():
        return False
    return os.getenv(DEV_FALLBACK_VAR, "").strip() == "true"


def secure_cookies() -> bool:
    """Session cookies carry the Secure flag only in production."""
    return is_production()


def trusted_proxy_networks() -> List[Network]:
    """Networks whose X-Forwarded-For header we are willing to believe.

    Empty by default: with no configured proxy, no forwarded header is trusted
    and the socket address is used as the client address.
    """
    raw = os.getenv(TRUSTED_PROXY_VAR, "")
    networks: List[Network] = []
    for entry in raw.split(","):
        entry = entry.strip()
        if not entry:
            continue
        try:
            networks.append(ipaddress.ip_network(entry, strict=False))
        except ValueError:
            if entry not in _unparsable_proxy_entries:
                _unparsable_proxy_entries.add(entry)
                logger.warning(
                    "Ignoring unparsable %s entry %r: it will not be trusted.",
                    TRUSTED_PROXY_VAR,
                    entry,
                )
    return networks


def is_trusted_proxy(address: str) -> bool:
    """True when address is one of the proxies listed in TRUSTED_PROXY_IPS."""
    if not address:
        return False
    networks = trusted_proxy_networks()
    if not networks:
        return False
    try:
        parsed = ipaddress.ip_address(address)
    except ValueError:
        return False
    return any(parsed in network for network in networks)
