
import pytest

from plagiarism_checker.db import database
from plagiarism_checker.repositories import user_repository
from plagiarism_checker.services.access_service import UserFeaturePermissionError
from plagiarism_checker.services.check_service import run_plagiarism_check
from plagiarism_checker.services.history_service import (
    delete_personal_check_record,
    get_latest_personal_check_id,
    get_personal_check_detail,
    list_personal_check_history,
)
from plagiarism_checker.services.user_service import register


@pytest.fixture
def accounts(backend_database):
    user_id = register("regular_user", "user@example.com", "Regular User", "a-strong-password", "a-strong-password", acting_user_id=None)
    admin_id = register("admin_user", "admin@example.com", "Admin User", "a-strong-password", "a-strong-password", acting_user_id=None)
    user_repository.bootstrap_first_admin("admin_user")
    return user_id, admin_id


def test_admin_cannot_register_an_account(accounts):
    _, admin_id = accounts
    with pytest.raises(UserFeaturePermissionError):
        register(
            "blocked_user", "blocked@example.com", "Blocked User",
            "a-strong-password", "a-strong-password", acting_user_id=admin_id,
        )


def test_admin_cannot_submit_check_even_without_persistence(accounts):
    _, admin_id = accounts
    with pytest.raises(UserFeaturePermissionError):
        run_plagiarism_check(
            input_text="A sample text.",
            lexical_matcher=None,
            semantic_matcher=None,
            reference_catalog=[],
            persist=False,
            user_id=admin_id,
        )


def test_admin_cannot_read_or_manage_personal_history(accounts):
    _, admin_id = accounts
    with pytest.raises(UserFeaturePermissionError):
        list_personal_check_history(admin_id)
    with pytest.raises(UserFeaturePermissionError):
        get_latest_personal_check_id(admin_id)
    with pytest.raises(UserFeaturePermissionError):
        get_personal_check_detail(1, admin_id)
    with pytest.raises(UserFeaturePermissionError):
        delete_personal_check_record(1, admin_id)


def test_user_can_use_personal_history_service(accounts):
    user_id, _ = accounts
    assert list_personal_check_history(user_id) == []
    assert get_latest_personal_check_id(user_id) is None
