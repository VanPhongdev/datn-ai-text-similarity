"""Authorized service operations for a user's own check history."""

from plagiarism_checker.services.access_service import require_standard_user
from plagiarism_checker.repositories import history_repository as repository


def list_personal_check_history(user_id: int, **filters) -> list[dict]:
    actor_id = require_standard_user(user_id)
    return repository.list_check_history(user_id=actor_id, **filters)


def get_personal_check_overview(user_id: int, **filters) -> dict:
    return repository.get_check_overview(require_standard_user(user_id), **filters)


def get_latest_personal_check_id(user_id: int) -> int | None:
    actor_id = require_standard_user(user_id)
    return repository.get_latest_check_id(user_id=actor_id)


def get_personal_check_detail(
    check_id: int, user_id: int, metadata_by_key: dict | None = None
) -> dict | None:
    actor_id = require_standard_user(user_id)
    return repository.get_check_detail(
        check_id, metadata_by_key=metadata_by_key, user_id=actor_id
    )


def delete_personal_check_record(check_id: int, user_id: int) -> bool:
    actor_id = require_standard_user(user_id)
    return repository.delete_check_record(check_id, user_id=actor_id)
