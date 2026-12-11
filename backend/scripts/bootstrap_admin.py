"""Create the sole initial admin account in one interactive run."""

import getpass
import sys
from pathlib import Path

from dotenv import load_dotenv

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from plagiarism_checker.repositories.user_repository import (  # noqa: E402
    UserRepositoryError,
    count_admin_accounts,
)
from plagiarism_checker.services.user_service import (  # noqa: E402
    UserInputError,
    create_initial_admin_account,
)


def main() -> None:
    load_dotenv(ROOT / ".env", interpolate=False)
    existing_count = count_admin_accounts()
    if existing_count:
        print(f"Database da co {existing_count} tai khoan admin. Admin hien tai cung quan ly kho; khong tao them.")
        return

    print("Tao tai khoan admin dau tien (tai khoan nay cung quan ly kho tai lieu).")
    username = input("Ten dang nhap: ").strip()
    email = input("Email: ").strip()
    display_name = input("Ten hien thi: ").strip()
    password = getpass.getpass("Mat khau (it nhat 10 ky tu): ")
    confirmation = getpass.getpass("Nhap lai mat khau: ")

    try:
        user_id = create_initial_admin_account(username, email, display_name, password, confirmation)
    except (UserInputError, UserRepositoryError) as error:
        raise SystemExit(str(error)) from error

    print(f"Da tao tai khoan admin duy nhat (ma tai khoan: {user_id}).")
    print("Tai khoan nay co quyen quan ly kho. Dang nhap de su dung.")


if __name__ == "__main__":
    main()
