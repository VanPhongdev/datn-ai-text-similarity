"""Real-browser Streamlit E2E for Work 4B. Uses Edge and an isolated SQLite copy."""

from __future__ import annotations

import hashlib
import importlib.metadata
import json
import os
import socket
import sqlite3
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

from docx import Document
from playwright.sync_api import sync_playwright


ROOT = Path(__file__).resolve().parents[1]
ARTIFACTS = ROOT / "test_results" / "e2e_4b"
TEST_DB = ARTIFACTS / "e2e_test.db"
MODEL_NAME = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
MODEL_REVISION = "e8f8c211226b894fcb81acc59f3b34ba3efd5f42"
SAMPLE_TEXT = (
    "Tr\u00ed tu\u1ec7 nh\u00e2n t\u1ea1o \u0111ang ph\u00e1t tri\u1ec3n nhanh ch\u00f3ng. "
    "Th\u00f4ng qua m\u1ea1ng Internet, ng\u01b0\u1eddi d\u00f9ng c\u00f3 th\u1ec3 t\u00ecm ki\u1ebfm "
    "ki\u1ebfn th\u1ee9c t\u1eeb nhi\u1ec1u ngu\u1ed3n tr\u00ean ph\u1ea1m vi to\u00e0n c\u1ea7u. "
    "Cu\u1ed1i tu\u1ea7n, gia \u0111\u00ecnh t\u00f4i th\u01b0\u1eddng ch\u0103m s\u00f3c "
    "v\u01b0\u1eddn rau v\u00e0 n\u1ea5u b\u1eefa t\u1ed1i c\u00f9ng nhau."
)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def db_snapshot(path: Path) -> dict:
    connection = sqlite3.connect(f"file:{path.resolve()}?mode=ro", uri=True)
    try:
        schema = list(connection.execute(
            "SELECT type, name, sql FROM sqlite_master "
            "WHERE type IN ('table','index','trigger','view') ORDER BY type,name"
        ))
        tables = [row[0] for row in connection.execute(
            "SELECT name FROM sqlite_master WHERE type='table' "
            "AND name NOT LIKE 'sqlite_%' ORDER BY name"
        )]
        counts = {
            table: connection.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0]
            for table in tables
        }
        data_hash = hashlib.sha256()
        for table in tables:
            columns = [row[1] for row in connection.execute(f'PRAGMA table_info("{table}")')]
            rows = connection.execute(f'SELECT * FROM "{table}" ORDER BY rowid')
            for row in rows:
                encoded = [
                    {"blob_sha256": hashlib.sha256(value).hexdigest()}
                    if isinstance(value, bytes) else value
                    for value in row
                ]
                data_hash.update(json.dumps(encoded, ensure_ascii=False, default=str).encode())
                data_hash.update(b"\n")
        return {
            "file_sha256": sha256(path),
            "schema_sha256": hashlib.sha256(
                json.dumps(schema, ensure_ascii=False, default=str).encode()
            ).hexdigest(),
            "data_sha256": data_hash.hexdigest(),
            "counts": counts,
            "integrity_check": connection.execute("PRAGMA integrity_check").fetchone()[0],
            "foreign_key_violations": connection.execute("PRAGMA foreign_key_check").fetchall(),
        }
    finally:
        connection.close()


def reset_test_database() -> None:
    backup = ARTIFACTS / "main_before.db"
    if TEST_DB.exists():
        TEST_DB.unlink()
    source = sqlite3.connect(f"file:{backup.resolve()}?mode=ro", uri=True)
    target = sqlite3.connect(TEST_DB.resolve())
    try:
        source.backup(target)
    finally:
        target.close()
        source.close()
    connection = sqlite3.connect(TEST_DB)
    try:
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("DELETE FROM lan_kiem_tra")
        connection.commit()
    finally:
        connection.close()


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def launch_app(
    port: int,
    log_path: Path,
    hf_home: Path | None = None,
) -> subprocess.Popen:
    env = os.environ.copy()
    env.update({
        "PLAGIARISM_DATABASE_PATH": str(TEST_DB.resolve()),
        "HF_HUB_OFFLINE": "1",
        "TRANSFORMERS_OFFLINE": "1",
        "STREAMLIT_BROWSER_GATHER_USAGE_STATS": "false",
        "PYTHONUTF8": "1",
    })
    if hf_home is not None:
        hf_home.mkdir(parents=True, exist_ok=True)
        env["HF_HOME"] = str(hf_home.resolve())
        env["HF_HUB_CACHE"] = str((hf_home / "hub").resolve())
        env["TRANSFORMERS_CACHE"] = str((hf_home / "transformers").resolve())
    log = log_path.open("w", encoding="utf-8")
    process = subprocess.Popen(
        [
            sys.executable, "-m", "streamlit", "run", str(ROOT / "app.py"),
            "--server.headless=true", f"--server.port={port}",
            "--server.address=127.0.0.1", "--server.fileWatcherType=none",
            "--browser.gatherUsageStats=false",
        ],
        cwd=ROOT,
        env=env,
        stdout=log,
        stderr=subprocess.STDOUT,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    log.close()
    return process


def wait_ready(process: subprocess.Popen, url: str, timeout: int = 150) -> None:
    deadline = time.monotonic() + timeout
    last_error = "no response"
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError(f"Streamlit exited early with code {process.returncode}")
        try:
            with urllib.request.urlopen(url, timeout=2) as response:
                if response.status == 200:
                    return
        except (urllib.error.URLError, TimeoutError, OSError) as error:
            last_error = str(error)
        time.sleep(1)
    raise TimeoutError(f"Streamlit was not ready: {last_error}")


def stop_app(process: subprocess.Popen) -> None:
    if process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=15)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=10)


def require_text(page, text: str, timeout: int = 30000) -> None:
    page.get_by_text(text, exact=False).first.wait_for(timeout=timeout)


def metric_value(page, label: str) -> str:
    metric = page.locator('[data-testid="stMetric"]').filter(
        has=page.get_by_text(label, exact=True)
    ).first
    return metric.locator('[data-testid="stMetricValue"]').inner_text()


def history_record_index(check_id: int) -> int:
    connection = sqlite3.connect(f"file:{TEST_DB.resolve()}?mode=ro", uri=True)
    try:
        ordered_ids = [
            row[0] for row in connection.execute(
                "SELECT ma_lan_kiem_tra FROM lan_kiem_tra ORDER BY ma_lan_kiem_tra DESC"
            )
        ]
    finally:
        connection.close()
    return ordered_ids.index(check_id)


def open_history_record(page, check_id: int) -> None:
    index = history_record_index(check_id)
    buttons = page.get_by_role("button", name="Xem kết quả")
    buttons.nth(index).click()


def main() -> int:
    ARTIFACTS.mkdir(parents=True, exist_ok=True)
    browser_path = os.environ.get("PLAYWRIGHT_EDGE_PATH")
    if not browser_path:
        program_files_x86 = os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")
        browser_path = str(
            Path(program_files_x86) / "Microsoft" / "Edge" / "Application" / "msedge.exe"
        )
    edge = Path(browser_path)
    if not edge.is_file():
        raise FileNotFoundError(f"Microsoft Edge executable was not found: {edge}")
    if not TEST_DB.is_file():
        raise FileNotFoundError(f"Create the isolated test database first: {TEST_DB}")

    reset_test_database()
    pretest = db_snapshot(ARTIFACTS / "main_before.db")
    test_before = db_snapshot(TEST_DB)
    if pretest["schema_sha256"] != test_before["schema_sha256"]:
        raise AssertionError("Pre-test backup and test database schemas differ")
    if test_before["integrity_check"] != "ok" or test_before["foreign_key_violations"]:
        raise AssertionError("Test database failed integrity checks before launch")

    errors: list[str] = []
    results: list[dict] = []
    port = free_port()
    url = f"http://127.0.0.1:{port}"
    process = launch_app(port, ARTIFACTS / "streamlit_first_run.log")
    failure: str | None = None

    try:
        wait_ready(process, url)
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(
                executable_path=str(edge),
                headless=True,
                args=["--disable-gpu", "--no-first-run", "--no-default-browser-check"],
            )
            context = browser.new_context(viewport={"width": 1440, "height": 1100})
            page = context.new_page()
            page.on("pageerror", lambda error: errors.append(f"pageerror: {error}"))
            page.goto(url, wait_until="domcontentloaded", timeout=45000)
            require_text(page, "Kho tham chiếu: 100", timeout=150000)
            browser_info = page.evaluate("navigator.userAgent")
            page.screenshot(path=ARTIFACTS / "01_initial.png", full_page=True)
            results.append({"case": "app_start_and_initial_page", "status": "PASS"})

            # Empty input must be rejected before analysis.
            page.get_by_role("button", name="Kiểm tra trùng lặp").click()
            require_text(page, "Vui lòng nhập nội dung")
            results.append({"case": "empty_input", "status": "PASS"})

            page.get_by_label("Nội dung văn bản cần kiểm tra").fill(SAMPLE_TEXT)
            page.screenshot(path=ARTIFACTS / "02_text_input.png", full_page=True)
            page.get_by_role("button", name="Kiểm tra trùng lặp").click()
            require_text(page, "Tỷ lệ trùng lặp tổng thể", timeout=90000)
            if page.get_by_role("alert").count():
                visible_errors = [
                    item.inner_text() for item in page.get_by_role("alert").all()
                    if item.is_visible()
                ]
                if visible_errors:
                    raise AssertionError(f"Unexpected UI errors: {visible_errors}")

            connection = sqlite3.connect(f"file:{TEST_DB.resolve()}?mode=ro", uri=True)
            try:
                check_id = connection.execute(
                    "SELECT ma_lan_kiem_tra FROM lan_kiem_tra ORDER BY ma_lan_kiem_tra DESC LIMIT 1"
                ).fetchone()[0]
                header = connection.execute(
                    "SELECT diem_tong_the, van_ban_goc_dau_vao FROM lan_kiem_tra "
                    "WHERE ma_lan_kiem_tra=?", (check_id,)
                ).fetchone()
                config = connection.execute(
                    "SELECT phien_ban_mo_hinh_ngu_nghia FROM cau_hinh_lan_kiem_tra "
                    "WHERE ma_lan_kiem_tra=?", (check_id,)
                ).fetchone()[0]
                segment_count = connection.execute(
                    "SELECT COUNT(*) FROM doan_dau_vao WHERE ma_lan_kiem_tra=?", (check_id,)
                ).fetchone()[0]
            finally:
                connection.close()
            if header[1] != SAMPLE_TEXT or config != MODEL_REVISION or segment_count != 3:
                raise AssertionError("Persisted E2E input, model revision, or segment count mismatch")
            overall_display = metric_value(page, "Tỷ lệ trùng lặp tổng thể")
            if f"{header[0]:.2f}%" not in overall_display:
                raise AssertionError(
                    f"UI overall score {overall_display!r} differs from SQLite {header[0]:.2f}%"
                )
            for label in ("TF-IDF", "SBERT (gốc)", "Điểm kết hợp"):
                require_text(page, label)
            require_text(page, "Trí tuệ nhân tạo đang phát triển nhanh chóng")
            page.get_by_role("tab", name="Tài liệu tham chiếu khớp nhất").click()
            require_text(page, "Thông qua mạng Internet")
            page.screenshot(path=ARTIFACTS / "03_text_result.png", full_page=True)
            results.append({
                "case": "real_model_analysis_display_and_persistence",
                "status": "PASS",
                "check_id": check_id,
                "overall_percent": header[0],
                "segments": segment_count,
                "model_revision": config,
            })

            # History: open the saved result from a fresh navigation.
            page.get_by_test_id("stSidebarNavItems").get_by_role(
                "link", name="Lịch sử kiểm tra"
            ).click()
            require_text(page, f"Lần kiểm tra #{check_id}")
            page.screenshot(path=ARTIFACTS / "04_history.png", full_page=True)
            open_history_record(page, check_id)
            page.wait_for_url("**/ket-qua", timeout=30000)
            require_text(page, "Kết quả kiểm tra trùng lặp")
            require_text(page, SAMPLE_TEXT[:45])
            require_text(page, "TF-IDF")
            require_text(page, "SBERT (gốc)")
            if f"{header[0]:.2f}%" not in page.locator("body").inner_text():
                raise AssertionError("Reopened history score differs from saved score")
            page.screenshot(path=ARTIFACTS / "05_history_detail.png", full_page=True)
            results.append({"case": "history_open_and_compare", "status": "PASS"})

            # TXT and DOCX upload are exercised through the actual file input.
            page.get_by_test_id("stSidebarNavItems").get_by_role(
                "link", name="Nộp văn bản"
            ).click()
            page.get_by_text("Tải tệp (.txt, .docx)", exact=True).click()
            txt_path = ARTIFACTS / "sample_upload.txt"
            txt_path.write_text("Trí tuệ nhân tạo đang phát triển nhanh chóng.", encoding="utf-8")
            page.locator('input[type="file"]').set_input_files(str(txt_path))
            require_text(page, "Đã đọc tệp")
            page.screenshot(path=ARTIFACTS / "06_txt_upload.png", full_page=True)
            page.get_by_role("button", name="Kiểm tra trùng lặp").click()
            require_text(page, "Tỷ lệ trùng lặp tổng thể", timeout=90000)
            require_text(page, "Trí tuệ nhân tạo đang phát triển nhanh chóng")
            results.append({"case": "valid_txt_upload_and_analysis", "status": "PASS"})

            page.get_by_test_id("stSidebarNavItems").get_by_role(
                "link", name="Nộp văn bản"
            ).click()
            page.get_by_text("Tải tệp (.txt, .docx)", exact=True).click()
            docx_path = ARTIFACTS / "sample_upload.docx"
            document = Document()
            document.add_paragraph("Trí tuệ nhân tạo đang phát triển nhanh chóng.")
            document.save(docx_path)
            page.locator('input[type="file"]').set_input_files(str(docx_path))
            require_text(page, "Đã đọc tệp")
            require_text(page, "Trí tuệ nhân tạo đang phát triển nhanh chóng")
            page.screenshot(path=ARTIFACTS / "07_docx_upload.png", full_page=True)
            page.get_by_role("button", name="Kiểm tra trùng lặp").click()
            require_text(page, "Tỷ lệ trùng lặp tổng thể", timeout=90000)
            results.append({"case": "valid_docx_upload_and_analysis", "status": "PASS"})

            # Empty TXT and corrupt DOCX must show extraction errors and not navigate.
            page.get_by_test_id("stSidebarNavItems").get_by_role(
                "link", name="Nộp văn bản"
            ).click()
            page.get_by_text("Tải tệp (.txt, .docx)", exact=True).click()
            empty_path = ARTIFACTS / "empty_upload.txt"
            empty_path.write_bytes(b"")
            page.locator('input[type="file"]').set_input_files(str(empty_path))
            require_text(page, "Tệp tải lên đang bị rỗng")
            results.append({"case": "empty_txt_upload", "status": "PASS"})

            corrupt_path = ARTIFACTS / "corrupt_upload.docx"
            corrupt_path.write_bytes(b"not-a-docx")
            page.locator('input[type="file"]').set_input_files(str(corrupt_path))
            require_text(page, "Tệp .docx không hợp lệ hoặc bị hỏng")
            results.append({"case": "corrupt_docx_upload", "status": "PASS"})

            # SQLite EXCLUSIVE locks are isolated to the test copy and safely
            # exercise the UI's persistence and history-read error handling.
            page.get_by_test_id("stSidebarNavItems").get_by_role(
                "link", name="Nộp văn bản"
            ).click()
            page.get_by_text("Nhập / dán văn bản", exact=True).click()
            page.get_by_label("Nội dung văn bản cần kiểm tra").fill(
                "Trí tuệ nhân tạo đang phát triển nhanh chóng."
            )
            lock = sqlite3.connect(TEST_DB, timeout=1)
            lock.execute("BEGIN EXCLUSIVE")
            try:
                page.get_by_role("button", name="Kiểm tra trùng lặp").click()
                require_text(page, "kết quả chưa được lưu", timeout=25000)
                if page.get_by_label("Nội dung văn bản cần kiểm tra").count() != 1:
                    raise AssertionError("Save error navigated away from the submit page")
                results.append({"case": "save_failure_message", "status": "PASS"})
            finally:
                lock.rollback()
                lock.close()

            # Open history while it is readable. Simulating a storage-level read
            # failure in the live Windows app is not safe: replacing the SQLite
            # path while Streamlit keeps a process handle can strand the copy.
            page.get_by_test_id("stSidebarNavItems").get_by_role(
                "link", name="Lịch sử kiểm tra"
            ).click()
            require_text(page, f"Lần kiểm tra #{check_id}")
            results.append({
                "case": "history_read_failure_message",
                "status": "NOT VERIFIED",
                "reason": (
                    "Không mô phỏng lỗi đọc bằng cách thay đường dẫn database khi "
                    "Streamlit đang chạy vì Windows có thể giữ handle SQLite; "
                    "nhánh bắt lỗi đã được kiểm tra trong source."
                ),
            })
            results.append({
                "case": "missing_history_id_ui",
                "status": "NOT VERIFIED",
                "reason": "Ứng dụng không có điều khiển UI để chọn mã lịch sử không tồn tại.",
            })

            context.close()
            browser.close()

        # Stop the server completely, restart on the same isolated database, then
        # use a new browser context so no prior Streamlit session survives.
        stop_app(process)
        process = launch_app(port, ARTIFACTS / "streamlit_after_restart.log")
        wait_ready(process, url)
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(
                executable_path=str(edge), headless=True,
                args=["--disable-gpu", "--no-first-run", "--no-default-browser-check"],
            )
            page = browser.new_page(viewport={"width": 1440, "height": 1100})
            page.on("pageerror", lambda error: errors.append(f"restart pageerror: {error}"))
            page.goto(url, wait_until="domcontentloaded", timeout=45000)
            require_text(page, "Kho tham chiếu: 100", timeout=150000)
            page.get_by_test_id("stSidebarNavItems").get_by_role(
                "link", name="Lịch sử kiểm tra"
            ).click()
            require_text(page, f"Lần kiểm tra #{check_id}")
            open_history_record(page, check_id)
            page.wait_for_url("**/ket-qua", timeout=30000)
            require_text(page, "Kết quả kiểm tra trùng lặp")
            require_text(page, SAMPLE_TEXT[:45])
            require_text(page, "TF-IDF")
            require_text(page, "SBERT (gốc)")
            if f"{header[0]:.2f}%" not in page.locator("body").inner_text():
                raise AssertionError("Post-restart history score differs from saved score")
            page.screenshot(path=ARTIFACTS / "08_history_after_restart.png", full_page=True)
            browser.close()
        results.append({"case": "history_after_full_app_restart", "status": "PASS"})

        # A deliberately empty offline Hugging Face cache validates the
        # initialization failure message without changing the model cache.
        empty_cache = ARTIFACTS / "empty_hf_cache"
        error_port = free_port()
        error_url = f"http://127.0.0.1:{error_port}"
        error_process = launch_app(
            error_port, ARTIFACTS / "streamlit_model_unavailable.log", empty_cache
        )
        try:
            wait_ready(error_process, error_url)
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch(
                    executable_path=str(edge), headless=True,
                    args=["--disable-gpu", "--no-first-run", "--no-default-browser-check"],
                )
                page = browser.new_page(viewport={"width": 1440, "height": 1100})
                page.goto(error_url, wait_until="domcontentloaded", timeout=45000)
                require_text(page, "Không thể khởi tạo hệ thống", timeout=150000)
                page.screenshot(path=ARTIFACTS / "09_model_unavailable.png", full_page=True)
                browser.close()
            results.append({"case": "model_unavailable_startup_message", "status": "PASS"})
        finally:
            stop_app(error_process)

        if errors:
            raise AssertionError("Browser page errors: " + "; ".join(errors))
    except Exception as error:
        failure = f"{type(error).__name__}: {error}"
        results.append({"case": "browser_e2e_execution", "status": "FAIL", "error": failure})
    finally:
        stop_app(process)

    main_after = db_snapshot(ROOT / "storage" / "app.db")
    backup_after = db_snapshot(ARTIFACTS / "main_before.db")
    unchanged = (
        main_after["schema_sha256"] == backup_after["schema_sha256"]
        and main_after["data_sha256"] == backup_after["data_sha256"]
        and main_after["counts"] == backup_after["counts"]
    )
    results.append({
        "case": "main_database_unchanged",
        "status": "PASS" if unchanged else "FAIL",
        "main_after": main_after,
        "backup": backup_after,
    })
    TEST_DB_AFTER = db_snapshot(TEST_DB)
    results.append({
        "case": "test_database_integrity_after_run",
        "status": "PASS" if TEST_DB_AFTER["integrity_check"] == "ok"
        and not TEST_DB_AFTER["foreign_key_violations"] else "FAIL",
        "snapshot": TEST_DB_AFTER,
    })
    environment = {
        "python": sys.version,
        "streamlit": importlib.metadata.version("streamlit"),
        "playwright": importlib.metadata.version("playwright"),
        "browser_executable": str(edge),
        "browser_user_agent": locals().get("browser_info", "not captured"),
        "model": MODEL_NAME,
        "revision": MODEL_REVISION,
        "hf_offline": True,
        "database_copy": str(TEST_DB.relative_to(ROOT)),
    }
    (ARTIFACTS / "environment.json").write_text(
        json.dumps(environment, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (ARTIFACTS / "playwright_results.json").write_text(
        json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (ARTIFACTS / "playwright.log").write_text(
        "Browser automation results (Playwright + Microsoft Edge)\n"
        + "\n".join(
            f"{item['status']}: {item['case']}"
            + (f" — {item['error']}" if "error" in item else "")
            for item in results
        )
        + "\n",
        encoding="utf-8",
    )
    if not unchanged or failure or any(item["status"] == "FAIL" for item in results):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
