from plagiarism_checker import browser_sessions


def test_session_expires_and_revocation_is_scoped(monkeypatch):
    now = 100.0
    monkeypatch.setattr(browser_sessions, "monotonic", lambda: now)
    current = browser_sessions.issue_session(1)
    other_tab = browser_sessions.issue_session(1)
    another_user = browser_sessions.issue_session(2)

    assert browser_sessions.get_session_user(current) == 1
    assert browser_sessions.get_session_user("invalid") is None

    browser_sessions.revoke_session(current)
    assert browser_sessions.get_session_user(current) is None
    assert browser_sessions.get_session_user(other_tab) == 1

    browser_sessions.revoke_user_sessions(1)
    assert browser_sessions.get_session_user(other_tab) is None
    assert browser_sessions.get_session_user(another_user) == 2

    now += browser_sessions.SESSION_SECONDS
    assert browser_sessions.get_session_user(another_user) is None
