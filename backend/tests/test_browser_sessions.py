from plagiarism_checker.core import browser_sessions
from plagiarism_checker.core.config import auth_settings


def test_session_expires_and_revocation_is_scoped(monkeypatch):
    now = 100.0
    monkeypatch.setattr(browser_sessions, "monotonic", lambda: now)
    settings = auth_settings()
    current, current_refresh = browser_sessions.issue_session(1, settings)
    other_tab, other_refresh = browser_sessions.issue_session(1, settings)
    another_user, another_refresh = browser_sessions.issue_session(2, settings)

    assert browser_sessions.get_session_user(current) == 1
    assert browser_sessions.get_session_user("invalid") is None

    browser_sessions.revoke_session(current)
    assert browser_sessions.get_session_user(current) is None
    assert browser_sessions.get_refresh_user(current_refresh) is None
    assert browser_sessions.get_session_user(other_tab) == 1

    browser_sessions.revoke_user_sessions(1)
    assert browser_sessions.get_session_user(other_tab) is None
    assert browser_sessions.get_refresh_user(other_refresh) is None
    assert browser_sessions.get_session_user(another_user) == 2

    now += settings.access_seconds
    assert browser_sessions.get_session_user(another_user) is None
    new_access, max_age = browser_sessions.refresh_access(another_refresh, settings)
    assert new_access != another_user
    assert max_age == settings.access_seconds
    assert browser_sessions.get_session_user(new_access) == 2
    assert browser_sessions.refresh_access(another_refresh, settings)[0] == new_access

    now = 100.0 + settings.refresh_seconds - 10
    _, max_age = browser_sessions.refresh_access(another_refresh, settings)
    assert max_age == 10
    now += 10
    assert browser_sessions.refresh_access(another_refresh, settings) is None
