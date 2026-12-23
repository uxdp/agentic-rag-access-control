"""Who is asking? The answer comes from the token signed by the company login, never from
the question or from the person's own claims."""

from collections.abc import Callable

import jwt

from .search import User


def online_keys(jwks_url: str) -> Callable:
    """Fetch the public keys that the login provider publishes."""
    client = jwt.PyJWKClient(jwks_url)
    return lambda token: client.get_signing_key_from_jwt(token).key


class Sso:
    def __init__(self, find_key: Callable, issuer: str, audience: str) -> None:
        self.find_key = find_key  # token -> the public key that must have signed it
        self.issuer = issuer
        self.audience = audience

    def user(self, token: str) -> User:
        """Raise jwt.PyJWTError when the token is forged, expired or made for another app."""
        claims = jwt.decode(
            token,
            self.find_key(token),
            algorithms=["RS256"],  # fixed here: a token must not choose how it is checked
            issuer=self.issuer,
            audience=self.audience,
            options={"require": ["exp", "iss", "aud", "sub"]},
        )
        roles = claims.get("roles", [])
        if not isinstance(roles, list):
            raise jwt.InvalidTokenError("roles must be a list")
        return User(claims["sub"], tuple(roles))
