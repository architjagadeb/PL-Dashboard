"""Who is asking: checks the Supabase access token sent with a request (ADR-0006).

Tokens are signed by the Supabase project's private key and checked here with its public keys, so no
secret is held by this app. Only the signature, issuer, audience and expiry matter: the API does not read
or keep who the user is.
"""

from __future__ import annotations

import json
import threading
import time
import urllib.request
from urllib.parse import urlsplit

import jwt

ALGORITHM = "ES256"             # never taken from the token
AUDIENCE = "authenticated"
KEYS_SECONDS = 600              # how long fetched keys are trusted
RETRY_SECONDS = 30              # an unknown key ID or a failed fetch causes at most one fetch in this time
TIMEOUT_SECONDS = 5
LEEWAY_SECONDS = 10


class SignInRequired(Exception):
    """No token, or one that is not valid (401)."""


class KeysUnavailable(Exception):
    """The public keys could not be fetched, so no token can be checked (503)."""


def fetch_keys(url: str) -> dict:
    with urllib.request.urlopen(url, timeout=TIMEOUT_SECONDS) as response:
        return json.load(response)


class AccountCheck:
    def __init__(self, supabase_url: str, *, fetch=fetch_keys, clock=time.monotonic):
        parts = urlsplit(supabase_url)
        if parts.scheme != "https" or not parts.netloc or parts.path.strip("/") or parts.query:
            raise ValueError("the Supabase address must look like https://<project>.supabase.co")
        self.origin = f"https://{parts.netloc}"
        self.issuer = f"{self.origin}/auth/v1"
        self._fetch, self._clock = fetch, clock
        self._lock = threading.Lock()
        self._keys: dict[str, jwt.PyJWK] = {}
        self._fetched: float | None = None      # the last success
        self._tried: float | None = None        # the last attempt

    def _key(self, kid: str) -> jwt.PyJWK:
        with self._lock:
            now = self._clock()
            fresh = self._fetched is not None and now - self._fetched < KEYS_SECONDS
            may_try = self._tried is None or now - self._tried >= RETRY_SECONDS
            if (not fresh or kid not in self._keys) and may_try:
                self._tried = now
                try:
                    found = self._fetch(f"{self.issuer}/.well-known/jwks.json")["keys"]
                    self._keys = {k["kid"]: jwt.PyJWK(k, algorithm=ALGORITHM) for k in found
                                  if k.get("kid") and k.get("kty") == "EC" and k.get("crv") == "P-256"}
                    self._fetched, fresh = now, True
                except (OSError, ValueError, KeyError, TypeError, AttributeError, jwt.PyJWTError) as e:
                    if not fresh:
                        raise KeysUnavailable("the public keys could not be fetched") from e
            if not fresh:
                raise KeysUnavailable("the public keys could not be fetched")
            if kid not in self._keys:
                raise SignInRequired("unknown key")
            return self._keys[kid]

    def check(self, authorization: str | None) -> None:
        """Returns for a valid ``Bearer`` token, otherwise raises."""
        scheme, _, token = (authorization or "").partition(" ")
        if scheme.lower() != "bearer" or not token:
            raise SignInRequired("no token")
        try:
            header = jwt.get_unverified_header(token)
            if header.get("alg") != ALGORITHM or not isinstance(header.get("kid"), str):
                raise SignInRequired("wrong kind of token")
            claims = jwt.decode(token, self._key(header["kid"]), algorithms=[ALGORITHM], audience=AUDIENCE,
                                issuer=self.issuer, leeway=LEEWAY_SECONDS,
                                options={"require": ["exp", "iss", "aud", "sub"]})
        except jwt.PyJWTError as e:
            raise SignInRequired("invalid token") from e
        if claims.get("is_anonymous"):
            raise SignInRequired("not a full account")
