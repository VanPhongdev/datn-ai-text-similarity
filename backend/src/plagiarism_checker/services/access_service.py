"""Authorization helpers for user-only plagiarism features."""

from plagiarism_checker.repositories import user_repository


class UserFeaturePermissionError(PermissionError):
    """Raised when an account cannot use personal plagiarism features."""


def require_standard_user(user_id: int) -> int:
    """Require an active, persisted standard-user account."""
    try:
        user_id = int(user_id)
    except (TypeError, ValueError) as error:
        raise UserFeaturePermissionError("Cần đăng nhập bằng tài khoản người dùng.") from error

    user = user_repository.get_user_by_id(user_id)
    if not user or user.get("trang_thai") != "active":
        raise UserFeaturePermissionError("Tài khoản không tồn tại hoặc đã bị vô hiệu hóa.")
    if user.get("vai_tro") != "user":
        raise UserFeaturePermissionError(
            "Tài khoản quản trị không được sử dụng chức năng kiểm tra cá nhân."
        )
    return user_id
