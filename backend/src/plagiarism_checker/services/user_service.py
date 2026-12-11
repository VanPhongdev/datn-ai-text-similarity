"""Account validation and password hashing for the application."""

import base64
import hashlib
import hmac
import re
import secrets

from plagiarism_checker.repositories import user_repository as repo
from plagiarism_checker.core.browser_sessions import revoke_user_sessions
from plagiarism_checker.services.access_service import require_standard_user


_ITERATIONS = 600_000
_USERNAME_RE = re.compile(r"^[A-Za-z0-9_.-]{3,32}$")
_EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")


class UserInputError(ValueError):
    pass


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, _ITERATIONS)
    return "pbkdf2_sha256${}${}${}".format(
        _ITERATIONS,
        base64.urlsafe_b64encode(salt).decode("ascii"),
        base64.urlsafe_b64encode(digest).decode("ascii"),
    )


def verify_password(password: str, encoded: str) -> bool:
    try:
        algorithm, rounds, salt, expected = encoded.split("$", 3)
        if algorithm != "pbkdf2_sha256":
            return False
        actual = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), base64.urlsafe_b64decode(salt), int(rounds)
        )
        return hmac.compare_digest(actual, base64.urlsafe_b64decode(expected))
    except (ValueError, TypeError, AttributeError):
        return False


def _validate_registration(username: str, email: str, display_name: str,
                           password: str, confirmation: str):
    username, email, display_name = username.strip().lower(), email.strip().lower(), display_name.strip()
    if not _USERNAME_RE.fullmatch(username):
        raise UserInputError("Tên đăng nhập cần 3–32 ký tự: chữ không dấu, số, dấu chấm, gạch dưới hoặc gạch nối.")
    if not _EMAIL_RE.fullmatch(email):
        raise UserInputError("Email chưa đúng định dạng.")
    if not 2 <= len(display_name) <= 80:
        raise UserInputError("Tên hiển thị cần từ 2 đến 80 ký tự.")
    if len(password) < 8:
        raise UserInputError("Mật khẩu cần ít nhất 8 ký tự.")
    if password != confirmation:
        raise UserInputError("Mật khẩu xác nhận chưa khớp.")
    if repo.username_or_email_exists(username, email):
        raise UserInputError("Tên đăng nhập hoặc email đã được sử dụng.")
    return username, email, display_name


def register(
    username: str,
    email: str,
    display_name: str,
    password: str,
    confirmation: str,
    acting_user_id: int | None,
) -> int:
    if acting_user_id is not None:
        require_standard_user(acting_user_id)
    username, email, display_name = _validate_registration(
        username, email, display_name, password, confirmation
    )
    return repo.create_user(username, hash_password(password), display_name, email)


def create_initial_admin_account(
    username: str, email: str, display_name: str, password: str, confirmation: str
) -> int:
    """Create the initial admin in one operation; admins also manage the corpus."""
    username, email, display_name = _validate_registration(
        username, email, display_name, password, confirmation
    )
    return repo.create_initial_admin(
        username, hash_password(password), display_name, email
    )


def login(username: str, password: str):
    user = repo.get_user_by_username(username)
    if user is None or not verify_password(password, user["mat_khau_bam"]):
        return None, "Tên đăng nhập hoặc mật khẩu không chính xác."
    if user["trang_thai"] != "active":
        return None, "Tài khoản đang bị vô hiệu hóa. Hãy liên hệ quản trị viên."
    user = repo.record_login(user["ma_nguoi_dung"])
    if user is None:
        return None, "Tài khoản đang bị vô hiệu hóa. Hãy liên hệ quản trị viên."
    user.pop("mat_khau_bam", None)
    return user, None


def update_profile(user_id: int, display_name: str, email: str):
    display_name, email = display_name.strip(), email.strip().lower()
    if not 2 <= len(display_name) <= 80:
        raise UserInputError("Tên hiển thị cần từ 2 đến 80 ký tự.")
    if email and not _EMAIL_RE.fullmatch(email):
        raise UserInputError("Email chưa đúng định dạng.")
    if repo.username_or_email_exists("", email or None, exclude_id=user_id):
        raise UserInputError("Email này đã được tài khoản khác sử dụng.")
    repo.update_profile(user_id, display_name, email or None)
    return repo.get_user_by_id(user_id)


def change_password(user_id: int, old_password: str, new_password: str, confirmation: str):
    user = repo.get_user_by_id(user_id)
    if not user or not verify_password(old_password, user["mat_khau_bam"]):
        raise UserInputError("Mật khẩu hiện tại không chính xác.")
    if len(new_password) < 10:
        raise UserInputError("Mật khẩu mới cần ít nhất 10 ký tự.")
    if new_password != confirmation:
        raise UserInputError("Mật khẩu xác nhận chưa khớp.")
    repo.update_password(user_id, hash_password(new_password))
    revoke_user_sessions(user_id)

