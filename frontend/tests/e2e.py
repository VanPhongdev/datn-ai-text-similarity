"""Exercise React and FastAPI on disposable PostgreSQL."""
import csv
import io
import os
import shutil
import subprocess
import sys
import tempfile
import time
from contextlib import ExitStack, closing
from pathlib import Path
from urllib.request import urlopen
from uuid import uuid4

import psycopg
from docx import Document
from playwright.sync_api import expect, sync_playwright
from psycopg import sql

FRONTEND = Path(__file__).resolve().parents[1]
ROOT = FRONTEND.parent
BASE = "http://127.0.0.1:55173"
API = "http://127.0.0.1:58000"
DEFAULT_PASSWORD = "frontend-local-test"
USERNAME = "frontend_student"
ADMIN = "frontend_admin"


def start(stack, args, cwd, env, url):
    log = stack.enter_context(tempfile.TemporaryFile(mode="w+b"))
    proc = subprocess.Popen(args, cwd=cwd, env=env, stdout=log, stderr=subprocess.STDOUT)

    def stop():
        if proc.poll() is None:
            proc.terminate()
            proc.wait(timeout=15)

    stack.callback(stop)
    deadline = time.monotonic() + 90
    while time.monotonic() < deadline and proc.poll() is None:
        try:
            with urlopen(url, timeout=1):
                return
        except OSError:
            time.sleep(0.5)
    log.seek(0)
    raise RuntimeError(log.read().decode(errors="replace"))


def login(page, username, password=DEFAULT_PASSWORD):
    expect(page.get_by_role("heading", name="Đăng nhập", exact=True)).to_be_visible()
    page.get_by_label("Tên đăng nhập", exact=True).fill(username)
    page.get_by_label("Mật khẩu", exact=True).fill(password)
    page.get_by_role("button", name="Đăng nhập", exact=True).click()


def nav(page, name):
    page.get_by_role("navigation").get_by_role("link", name=name, exact=True).click()


def tab(page, name):
    page.get_by_role("button", name=name, exact=True).first.click()


def check_download(page, name, extension):
    with page.expect_download() as captured:
        page.get_by_role("button", name=name).click()
    assert captured.value.suggested_filename.endswith(extension)
    assert Path(captured.value.path()).read_bytes()


def user_flow(page, sample):
    page.goto(BASE)
    expect(page).to_have_url(BASE + "/dang-nhap")
    login(page, USERNAME, "incorrect")
    expect(page.get_by_role("alert")).to_contain_text("Tên đăng nhập hoặc mật khẩu")
    page.get_by_role("link", name="Tạo tài khoản mới").click()
    for label, value in [("Tên đăng nhập", USERNAME), ("Email", "student@example.org"),
                         ("Tên hiển thị", "Sinh viên thử nghiệm"), ("Mật khẩu", DEFAULT_PASSWORD),
                         ("Xác nhận mật khẩu", DEFAULT_PASSWORD)]:
        page.get_by_label(label, exact=True).fill(value)
    page.get_by_role("button", name="Đăng ký", exact=True).click()
    expect(page.get_by_text("Tạo tài khoản thành công", exact=False)).to_be_visible()
    page.get_by_role("link", name="Đăng nhập", exact=True).click()
    login(page, USERNAME)
    expect(page).to_have_url(BASE + "/trang-chu")
    expect(page.get_by_text("Chưa có lượt kiểm tra nào", exact=False)).to_be_visible()
    page.goto(BASE + "/quan-tri")
    expect(page).to_have_url(BASE + "/trang-chu")
    page.context.clear_cookies(name="text_similarity_session")
    with page.expect_response(lambda r: r.url.endswith("/api/auth/refresh") and r.request.method == "POST") as renewal:
        page.reload()
    assert renewal.value.status == 204
    expect(page.get_by_role("heading", name="Trang chủ")).to_be_visible()

    nav(page, "Kiểm tra mới")
    page.get_by_role("button", name="Kiểm tra trùng lặp", exact=True).click()
    expect(page.get_by_role("alert")).to_contain_text("Vui lòng nhập nội dung")
    page.get_by_role("button", name="Nạp văn bản mẫu").click()
    expect(page.get_by_label("Nội dung văn bản cần kiểm tra")).not_to_have_value("")
    page.get_by_role("button", name="Xóa nội dung").click()
    expect(page.get_by_label("Nội dung văn bản cần kiểm tra")).to_have_value("")
    page.get_by_label("Nội dung văn bản cần kiểm tra").fill("🚀. " + sample)
    with page.expect_response(lambda r: r.url.endswith("/api/checks") and r.request.method == "POST", timeout=180_000) as response:
        page.get_by_role("button", name="Kiểm tra trùng lặp", exact=True).click()
    assert response.value.ok, response.value.text()
    original = response.value.json()
    expect(page).to_have_url(BASE + "/ket-qua")
    expect(page.locator(".overall strong")).to_have_text(f"{original['summary']['diem_tong_the']:.2f}%")
    flagged = [segment for segment in original["input_segments"] if segment["dang_chu_y"]]
    assert flagged
    normalized = original["summary"]["van_ban_chuan_hoa_dau_vao"]
    actual = page.locator("mark").evaluate_all(
        "(nodes) => nodes.map(node => node.firstChild.textContent)"
    )
    expected = [normalized[row["vi_tri_bat_dau"]:row["vi_tri_ket_thuc"]] for row in flagged]
    assert actual == expected, (actual, expected)
    page.get_by_label("Phạm vi câu hiển thị").select_option("all")
    expect(page.get_by_text("Nội dung câu đầu vào", exact=True).first).to_be_visible()
    tab(page, "Tài liệu tham chiếu khớp nhất")
    expect(page.get_by_role("heading", name="Nguồn có điểm tương đồng cao nhất")).to_be_visible()
    tab(page, "Phân tích điểm")
    expect(page.get_by_role("heading", name="Phân bố điểm tương đồng")).to_be_visible()
    expect(page.locator(".heatmap")).to_be_visible()

    page.get_by_role("link", name="Xuất báo cáo").click()
    expect(page.get_by_role("heading", name="Bảng phân tích chi tiết theo câu")).to_be_visible()
    for name, ext in [("Tải báo cáo Markdown", ".md"), ("Tải báo cáo HTML", ".html"), ("Tải bảng câu CSV", ".csv")]:
        check_download(page, name, ext)
    page.get_by_text("Xem trước nội dung báo cáo Markdown", exact=True).click()
    expect(page.locator("pre")).to_contain_text("# BÁO CÁO")
    page.get_by_role("link", name="Mở trang Kết quả").click()
    expect(page.locator(".overall strong")).to_have_text(f"{original['summary']['diem_tong_the']:.2f}%")

    nav(page, "Kiểm tra mới")
    tab(page, "Tải tệp (.txt, .docx)")
    file_input = page.get_by_label("Chọn tệp văn bản", exact=False)
    file_input.set_input_files(dict(name="loi.docx", mimeType="application/octet-stream", buffer=b"invalid"))
    expect(page.get_by_role("alert")).to_contain_text("docx")
    document = Document()
    document.add_paragraph(sample)
    buffer = io.BytesIO()
    document.save(buffer)
    file_input.set_input_files(dict(name="mau.docx", mimeType="application/octet-stream", buffer=buffer.getvalue()))
    expect(page.get_by_text("Đã đọc tệp mau.docx thành công.")).to_be_visible()
    page.get_by_role("button", name="Kiểm tra trùng lặp", exact=True).click()
    expect(page.get_by_text("Tải tệp lên: mau.docx", exact=False)).to_be_visible(timeout=120_000)

    nav(page, "Lịch sử")
    expect(page.get_by_role("heading", name="Tỷ lệ trùng lặp theo thời gian")).to_be_visible()
    page.get_by_label("Nguồn đầu vào").select_option("upload")
    expect(page.locator(".check-row")).to_have_count(1)
    check_download(page, "Tải CSV lịch sử", ".csv")
    page.get_by_role("button", name="Xóa", exact=True).click()
    expect(page.get_by_text("Chưa tìm thấy lần kiểm tra nào", exact=False)).to_be_visible()
    page.get_by_label("Nguồn đầu vào").select_option("all")
    page.get_by_role("button", name="Báo cáo", exact=True).click()
    expect(page).to_have_url(BASE + "/bao-cao")

    nav(page, "Tài khoản")
    page.get_by_label("Tên hiển thị").fill("Sinh viên cập nhật")
    page.get_by_role("button", name="Lưu thay đổi").click()
    expect(page.get_by_text("Đã cập nhật hồ sơ.")).to_be_visible()
    page.get_by_label("Mật khẩu hiện tại").fill(DEFAULT_PASSWORD)
    for label in ["Mật khẩu mới", "Xác nhận mật khẩu mới"]:
        page.get_by_label(label, exact=True).fill("frontend-new-password")
    page.get_by_role("button", name="Đổi mật khẩu").click()
    expect(page.get_by_text("Đã đổi mật khẩu thành công.")).to_be_visible()
    login(page, USERNAME, "frontend-new-password")
    expect(page).to_have_url(BASE + "/trang-chu")
    page.get_by_role("button", name="Đăng xuất", exact=True).click()
    expect(page).to_have_url(BASE + "/dang-nhap")


def admin_flow(page, connect):
    login(page, ADMIN)
    expect(page).to_have_url(BASE + "/quan-tri")
    expect(page.get_by_role("heading", name="Phiên kiểm tra gần đây")).to_be_visible()
    tab(page, "Quản lý tài khoản & Phân quyền")
    page.get_by_label("Tìm kiếm tài khoản").fill(USERNAME)
    expect(page.get_by_role("cell", name=USERNAME, exact=True)).to_be_visible()
    page.get_by_role("button", name="Vô hiệu hóa tài khoản").click()
    expect(page.get_by_role("cell", name="Vô hiệu hóa", exact=True)).to_be_visible()
    page.get_by_role("button", name="Kích hoạt tài khoản").click()
    expect(page.get_by_text("Đã cập nhật trạng thái tài khoản.")).to_be_visible()
    page.get_by_label("Chọn vai trò mới").select_option("admin")
    page.get_by_role("button", name="Cập nhật vai trò").click()
    expect(page.get_by_role("cell", name="Quản trị viên", exact=True)).to_be_visible()
    page.get_by_label("Chọn vai trò mới").select_option("user")
    page.get_by_role("button", name="Cập nhật vai trò").click()
    expect(page.get_by_role("cell", name="Người dùng", exact=True)).to_be_visible()
    tab(page, "Giám sát & Thống kê kiểm tra")
    page.get_by_label("Tìm kiếm phiên kiểm tra").fill(USERNAME)
    expect(page.get_by_role("heading", name="Lượt kiểm tra theo ngày")).to_be_visible()

    nav(page, "Quản lý kho tài liệu")
    expect(page.get_by_role("heading", name="Tình trạng chỉ mục so khớp")).to_be_visible()
    page.get_by_label("Thống kê theo thời gian").select_option("daily")
    expect(page.get_by_role("heading", name="Biến động kho theo ngày")).to_be_visible()
    tab(page, "Thêm tài liệu tham chiếu")
    page.get_by_label("Tiêu đề / Mã tài liệu").fill("Tham chiếu kiểm thử")
    page.get_by_label("Nội dung văn bản tham chiếu").fill("Văn bản tham chiếu riêng cho kiểm thử giao diện.")
    page.get_by_role("button", name="Lưu tài liệu tham chiếu").click()
    expect(page.get_by_text("Đã thêm tài liệu tham chiếu", exact=False)).to_be_visible(timeout=90_000)

    tab(page, "Danh sách & Chi tiết tài liệu")
    page.get_by_role("button", name="Trang sau").click()
    expect(page.get_by_text("Trang 2", exact=True)).to_be_visible()
    expect(page.get_by_role("button", name="Trang trước")).to_be_enabled()
    page.get_by_label("Tìm kiếm tài liệu").fill("Tham chiếu kiểm thử")
    expect(page.get_by_text("Lịch sử các phiên bản của tài liệu")).to_be_visible()
    page.get_by_label("Tôi xác nhận muốn ngừng sử dụng tài liệu này").check()
    page.get_by_role("button", name="Ngừng sử dụng tài liệu", exact=True).click()
    page.get_by_label("Tôi xác nhận muốn đưa tài liệu này vào kho đối chiếu").check()
    page.get_by_role("button", name="Kích hoạt tài liệu", exact=True).click()
    expect(page.get_by_text("Đã kích hoạt tài liệu", exact=False)).to_be_visible()

    tab(page, "Tạo phiên bản mới")
    version = page.get_by_label("Chọn tài liệu cần cập nhật phiên bản")
    option = version.locator("option").filter(has_text="Tham chiếu kiểm thử")
    version.select_option(option.get_attribute("value"))
    page.get_by_label("Ghi chú thay đổi", exact=False).fill("Thử nghiệm phiên bản")
    tab(page, "Tải tệp (.txt, .docx)")
    page.get_by_label("Chọn tệp văn bản", exact=False).set_input_files(
        dict(name="version.txt", mimeType="text/plain", buffer="Nội dung đã cập nhật.".encode())
    )
    expect(page.get_by_text("Đã đọc tệp version.txt thành công.")).to_be_visible()
    page.locator("form").get_by_role("button", name="Tạo phiên bản mới", exact=True).click()
    expect(page.get_by_text("Đã tạo phiên bản v2", exact=False)).to_be_visible(timeout=90_000)

    tab(page, "Thêm tài liệu tham chiếu")
    tab(page, "Nhập nhiều tệp")
    page.get_by_label("Chọn các tệp TXT hoặc DOCX").set_input_files([
        dict(name="tai-lieu-lo.txt", mimeType="text/plain", buffer="Tài liệu nhập lô dùng kiểm thử.".encode()),
        dict(name="loi.docx", mimeType="application/octet-stream", buffer=b"invalid"),
    ])
    page.get_by_role("button", name="Kiểm tra danh sách tệp").click()
    expect(page.get_by_role("cell", name="Không hợp lệ", exact=True)).to_be_visible()
    page.get_by_role("button", name="Nhập 1 tệp hợp lệ").click()
    expect(page.get_by_role("cell", name="Đã nhập")).to_be_visible(timeout=90_000)
    expect(page.get_by_text("Đã xử lý 2/2")).to_be_visible()

    with closing(connect()) as connection, connection:
        segment, content = connection.execute(
            "SELECT ma_doan, noi_dung_chuan_hoa FROM doan_tham_chieu ORDER BY ma_doan DESC LIMIT 1"
        ).fetchone()
        connection.execute("DELETE FROM vector_nhung WHERE ma_doan = %s", (segment,))
        connection.execute("UPDATE doan_tham_chieu SET noi_dung_chuan_hoa = '' WHERE ma_doan = %s", (segment,))
    tab(page, "Đồng bộ embedding")
    page.get_by_role("button", name="Đồng bộ 1 đoạn").click()
    expect(page.get_by_role("cell", name="Lỗi đồng bộ", exact=True)).to_be_visible(timeout=90_000)
    with closing(connect()) as connection, connection:
        connection.execute("UPDATE doan_tham_chieu SET noi_dung_chuan_hoa = %s WHERE ma_doan = %s", (content, segment))
    page.get_by_role("button", name="Thử lại 1 đoạn bị lỗi").click()
    expect(page.get_by_role("cell", name="Đã đồng bộ")).to_be_visible(timeout=90_000)
    tab(page, "Lịch sử phiên bản")
    page.get_by_label("Loại nguồn phiên bản").select_option("upload")
    expect(page.get_by_role("cell", name="version.txt")).to_be_visible()

    nav(page, "Phương pháp & đánh giá")
    expect(page.get_by_role("heading", name="Công thức điểm lai (Hybrid Similarity)")).to_be_visible()
    tab(page, "Khảo sát ngưỡng")
    expect(page.get_by_role("heading", name="Kết quả theo ngưỡng")).to_be_visible()
    tab(page, "Đánh giá trên ViePAWS & tập độc lập")
    expect(page.get_by_role("heading", name="Kết quả trên tập kiểm thử độc lập")).to_be_visible()
    nav(page, "Hồ sơ quản trị")
    expect(page.get_by_role("link", name="Mở Dashboard Admin")).to_be_visible()
    page.goto(BASE + "/kiem-tra-moi")
    expect(page).to_have_url(BASE + "/quan-tri")


def prepare_database(stack, env):
    admin_dsn = os.getenv("PLAGIARISM_TEST_POSTGRES_DSN")
    if not admin_dsn:
        raise RuntimeError("Set PLAGIARISM_TEST_POSTGRES_DSN to a dedicated PostgreSQL test server.")
    maintenance = stack.enter_context(psycopg.connect(admin_dsn, autocommit=True))
    name = "similarity_browser_" + uuid4().hex
    maintenance.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
    stack.callback(maintenance.execute, sql.SQL("DROP DATABASE {}").format(sql.Identifier(name)))
    dsn = psycopg.conninfo.make_conninfo(admin_dsn, dbname=name)
    env["PLAGIARISM_POSTGRES_DSN"] = dsn
    with psycopg.connect(dsn) as connection:
        connection.execute((ROOT / "database/schema.sql").read_text(encoding="utf-8"))
    seed = (
        "from plagiarism_checker.services.user_service import create_initial_admin_account;"
        f"create_initial_admin_account({ADMIN!r},'browser-admin@example.org','Quản trị thử nghiệm',{DEFAULT_PASSWORD!r},{DEFAULT_PASSWORD!r})"
    )
    subprocess.run([sys.executable, "-c", seed], cwd=ROOT,
                   env={**env, "PYTHONPATH": str(ROOT / "backend" / "src")}, check=True)
    return lambda: psycopg.connect(dsn)


def main():
    with ExitStack() as stack:
        env = {**os.environ, "PLAGIARISM_COOKIE_SECURE": "false", "HF_HUB_OFFLINE": "1",
               "OMP_NUM_THREADS": "1", "MKL_NUM_THREADS": "1", "API_PROXY_TARGET": API,
               "VITE_API_BASE_URL": "/api"}
        env.pop("PLAGIARISM_POSTGRES_DSN", None)
        node = shutil.which("node")
        connect = prepare_database(stack, env)
        vite = [node, "node_modules/vite/bin/vite.js"]
        subprocess.run([*vite, "build"], cwd=FRONTEND, env=env, check=True)
        start(stack, [sys.executable, "-m", "uvicorn", "plagiarism_checker.api.main:app",
                      "--app-dir", "backend/src", "--host", "127.0.0.1", "--port", "58000"], ROOT, env, API + "/openapi.json")
        start(stack, [*vite, "preview", "--host", "127.0.0.1",
                      "--port", "55173", "--strictPort"], FRONTEND, env, BASE)
        with (ROOT / "datasets/text_pairs.csv").open(encoding="utf-8-sig") as data:
            sample = next(csv.DictReader(data))["input_text"]
        playwright = stack.enter_context(sync_playwright())
        browser = playwright.chromium.launch(channel=os.getenv("PLAYWRIGHT_CHANNEL", "msedge"))
        stack.callback(browser.close)
        page = browser.new_page(accept_downloads=True)
        errors = []
        page.on("pageerror", lambda err: errors.append(str(err)))
        user_flow(page, sample)
        print("User flow passed", flush=True)
        admin_flow(page, connect)
        print("Admin flow passed", flush=True)
        page.set_viewport_size({"width": 390, "height": 844})
        page.get_by_role("button", name="Mở menu").click()
        nav(page, "Phương pháp & đánh giá")
        expect(page.get_by_role("heading", name="Phương pháp & đánh giá thực nghiệm")).to_be_visible()
        assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
        assert not errors, errors
        print("Mobile navigation and browser error checks passed", flush=True)


if __name__ == "__main__":
    main()
