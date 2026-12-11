
import pytest

from plagiarism_checker.db import database
from plagiarism_checker.repositories import user_repository
from plagiarism_checker.repositories.history_repository import get_check_detail, list_check_history
from plagiarism_checker.services.user_service import (
    UserInputError,
    change_password,
    create_initial_admin_account,
    login,
    register,
    update_profile,
    verify_password,
)
from plagiarism_checker.services.reference_service import can_manage_reference_corpus


@pytest.fixture
def isolated_db(backend_database):
    pass


def test_registration_login_and_password_hash(isolated_db):
    user_id = register("student_01", "student@example.com", "Student One", "a-strong-password", "a-strong-password", acting_user_id=None)
    user = user_repository.get_user_by_id(user_id)
    assert user["vai_tro"] == "user"
    assert user["trang_thai"] == "active"
    assert user["mat_khau_bam"] != "a-strong-password"
    assert verify_password("a-strong-password", user["mat_khau_bam"])
    signed_in, error = login("student_01", "a-strong-password")
    assert error is None
    assert signed_in["ma_nguoi_dung"] == user_id
    assert "mat_khau_bam" not in signed_in
    assert user_repository.get_user_by_id(user_id)["lan_dang_nhap_cuoi"] is not None


def test_registration_rejects_duplicate_and_invalid_password(isolated_db):
    register("student_01", "student@example.com", "Student One", "a-strong-password", "a-strong-password", acting_user_id=None)
    with pytest.raises(UserInputError, match="đã được sử dụng"):
        register("student_01", "second@example.com", "Student Two", "a-strong-password", "a-strong-password", acting_user_id=None)
    with pytest.raises(UserInputError, match="ít nhất"):
        register("student_02", "second@example.com", "Student Two", "short", "short", acting_user_id=None)
    with pytest.raises(UserInputError, match="đã được sử dụng"):
        register("student_02", "student@example.com", "Student Two", "a-strong-password", "a-strong-password", acting_user_id=None)


def test_profile_and_password_updates(isolated_db):
    user_id = register("student_01", "student@example.com", "Student One", "a-strong-password", "a-strong-password", acting_user_id=None)
    updated = update_profile(user_id, "Student Updated", "updated@example.com")
    assert updated["ten_hien_thi"] == "Student Updated"
    assert updated["email"] == "updated@example.com"
    change_password(user_id, "a-strong-password", "another-strong-password", "another-strong-password")
    assert login("student_01", "a-strong-password")[0] is None
    assert login("student_01", "another-strong-password")[0]["ma_nguoi_dung"] == user_id
    with pytest.raises(UserInputError, match="hiện tại"):
        change_password(user_id, "incorrect-password", "new-password-long", "new-password-long")


def test_disabled_user_cannot_login(isolated_db):
    user_id = register("student_01", "student@example.com", "Student One", "a-strong-password", "a-strong-password", acting_user_id=None)
    with database.managed_connection() as con:
        con.execute("UPDATE nguoi_dung SET trang_thai = 'disabled' WHERE ma_nguoi_dung = %s", (user_id,))
    user, error = login("student_01", "a-strong-password")
    assert user is None
    assert "vô hiệu hóa" in error


def test_history_reads_are_scoped_to_owner(isolated_db):
    first = register("student_01", "one@example.com", "Student One", "a-strong-password", "a-strong-password", acting_user_id=None)
    second = register("student_02", "two@example.com", "Student Two", "a-strong-password", "a-strong-password", acting_user_id=None)
    with database.managed_connection() as con:
        check_id = database.insert_id(
            con,
            "ma_lan_kiem_tra",
            "INSERT INTO lan_kiem_tra (ma_nguoi_dung, loai_nguon_dau_vao, van_ban_goc_dau_vao, hash_kho_tham_chieu, so_phien_ban_kho) VALUES (%s, 'paste', 'private text', 'hash', 1)",
            (first,),
        )
    assert [r["ma_lan_kiem_tra"] for r in list_check_history(user_id=first)] == [check_id]
    assert list_check_history(user_id=second) == []
    assert get_check_detail(check_id, user_id=first) is not None
    assert get_check_detail(check_id, user_id=second) is None


def test_admin_bootstrap_and_last_admin_protection(isolated_db):
    first = register("admin_user", "admin@example.com", "Admin User", "a-strong-password", "a-strong-password", acting_user_id=None)
    second = register("normal_user", "normal@example.com", "Normal User", "a-strong-password", "a-strong-password", acting_user_id=None)
    user_repository.bootstrap_first_admin("admin_user")
    assert user_repository.count_active_admins() == 1
    with pytest.raises(user_repository.UserRepositoryError, match="cuối cùng"):
        user_repository.set_user_status(first, "disabled", second)
    with pytest.raises(user_repository.UserRepositoryError, match="đã có"):
        user_repository.bootstrap_first_admin("normal_user")


def test_one_step_initial_admin_is_also_authorized_for_reference_corpus(isolated_db):
    admin_id = create_initial_admin_account(
        "single_admin", "single-admin@example.com", "Single Admin",
        "a-strong-password", "a-strong-password",
    )
    user = user_repository.get_user_by_id(admin_id)
    assert user["vai_tro"] == "admin"
    assert user["trang_thai"] == "active"
    assert can_manage_reference_corpus(admin_id)
    assert user_repository.count_admin_accounts() == 1
    with pytest.raises(user_repository.UserRepositoryError, match="đã có tài khoản admin"):
        create_initial_admin_account(
            "another_admin", "another-admin@example.com", "Another Admin",
            "a-strong-password", "a-strong-password",
        )


def test_admin_role_management_and_system_stats(isolated_db):
    admin_id = register("admin_01", "admin01@example.com", "Admin One", "a-strong-password", "a-strong-password", acting_user_id=None)
    user_id = register("user_01", "user01@example.com", "User One", "a-strong-password", "a-strong-password", acting_user_id=None)
    user_repository.bootstrap_first_admin("admin_01")

    with pytest.raises(user_repository.UserRepositoryError, match="chính mình"):
        user_repository.set_user_role(admin_id, "user", admin_id)

    user_repository.set_user_role(user_id, "admin", admin_id)
    assert user_repository.count_active_admins() == 2

    user_repository.set_user_role(user_id, "user", admin_id)
    assert user_repository.count_active_admins() == 1

    stats = user_repository.get_admin_system_stats()
    assert stats["total_users"] >= 2
    assert stats["admin_users"] == 1

    users = user_repository.list_users_with_stats(role_filter="admin")
    assert [u["ten_dang_nhap"] for u in users] == ["admin_01"]
    assert user_repository.list_recent_checks_admin() == []
