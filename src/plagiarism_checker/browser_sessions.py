"""Short-lived browser sessions backed by the current server process."""

from hashlib import sha256
from secrets import token_urlsafe
from threading import Lock
from time import monotonic


SESSION_SECONDS = 8 * 60 * 60
_sessions: dict[bytes, tuple[int, float]] = {}
_lock = Lock()


def _token_key(token: str) -> bytes:
    return sha256(token.encode("utf-8")).digest()


def issue_session(user_id: int) -> str:
    token = token_urlsafe(32)
    now = monotonic()
    with _lock:
        for key, (_, expires) in list(_sessions.items()):
            if expires <= now:
                del _sessions[key]
        _sessions[_token_key(token)] = (user_id, now + SESSION_SECONDS)
    return token


def get_session_user(token: str) -> int | None:
    key = _token_key(token)
    with _lock:
        session = _sessions.get(key)
        if session is None:
            return None
        user_id, expires = session
        if expires <= monotonic():
            del _sessions[key]
            return None
        return user_id


def revoke_session(token: str) -> None:
    with _lock:
        _sessions.pop(_token_key(token), None)


def revoke_user_sessions(user_id: int) -> None:
    with _lock:
        for key, (owner, _) in list(_sessions.items()):
            if owner == user_id:
                del _sessions[key]
