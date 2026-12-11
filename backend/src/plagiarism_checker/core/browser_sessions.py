"""Browser sessions with expiring access and refresh credentials."""

import hmac
from dataclasses import dataclass
from math import ceil
from secrets import token_bytes, token_urlsafe
from threading import Lock
from time import monotonic

from .config import AuthSettings, secret_key


@dataclass
class BrowserSession:
    user_id: int
    access_token: str
    access_expires: float
    refresh_key: bytes
    refresh_expires: float


_process_secret = token_bytes(32)
_access: dict[bytes, BrowserSession] = {}
_refresh: dict[bytes, BrowserSession] = {}
_lock = Lock()


def _token_key(token: str) -> bytes:
    return hmac.digest(secret_key().encode("utf-8") or _process_secret, token.encode("utf-8"), "sha256")


def _remove(session: BrowserSession) -> None:
    _access.pop(_token_key(session.access_token), None)
    _refresh.pop(session.refresh_key, None)


def issue_session(user_id: int, settings: AuthSettings) -> tuple[str, str]:
    access_token, refresh_token = token_urlsafe(32), token_urlsafe(32)
    now = monotonic()
    session = BrowserSession(user_id, access_token, now + settings.access_seconds,
                             _token_key(refresh_token), now + settings.refresh_seconds)
    with _lock:
        for other in list(_refresh.values()):
            if other.refresh_expires <= now:
                _remove(other)
        _access[_token_key(access_token)] = session
        _refresh[session.refresh_key] = session
    return access_token, refresh_token


def get_session_user(token: str) -> int | None:
    with _lock:
        session = _access.get(_token_key(token))
        if session and monotonic() < session.access_expires:
            return session.user_id
    return None


def _live_refresh(token: str, now: float) -> BrowserSession | None:
    session = _refresh.get(_token_key(token))
    if session and session.refresh_expires <= now:
        _remove(session)
        return None
    return session


def get_refresh_user(token: str) -> int | None:
    with _lock:
        session = _live_refresh(token, monotonic())
        return session.user_id if session else None


def refresh_access(token: str, settings: AuthSettings) -> tuple[str, int] | None:
    with _lock:
        now = monotonic()
        session = _live_refresh(token, now)
        if session is None:
            return None
        if session.access_expires <= now:
            _access.pop(_token_key(session.access_token), None)
            session.access_token = token_urlsafe(32)
            session.access_expires = min(now + settings.access_seconds, session.refresh_expires)
            _access[_token_key(session.access_token)] = session
        return session.access_token, ceil(session.access_expires - now)


def revoke_session(access_token: str | None, refresh_token: str | None = None) -> None:
    with _lock:
        access = _access.get(_token_key(access_token)) if access_token else None
        refresh = _refresh.get(_token_key(refresh_token)) if refresh_token else None
        for session in (access, refresh):
            if session is not None:
                _remove(session)


def revoke_user_sessions(user_id: int) -> None:
    with _lock:
        for session in list(_refresh.values()):
            if session.user_id == user_id:
                _remove(session)
