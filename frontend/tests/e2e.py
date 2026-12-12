"""Exercise React and FastAPI on disposable PostgreSQL."""
import csv
import io
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from contextlib import ExitStack, closing
from pathlib import Path
from urllib.request import urlopen
from uuid import uuid4

from admin_workspace import admin_workspace_flow
from warehouse_workspace import warehouse_flow
from methodology_workspace import methodology_flow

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
    page.get_by_role("tab", name=name, exact=True).click()


def open_profile(page):
    page.get_by_role("button", name="Tài khoản", exact=True).click()
    page.get_by_role("link", name="Hồ sơ", exact=True).click()
    expect(page).to_have_url(BASE + "/tai-khoan")


def drawer_flow(page):
    for width, height in [(320, 568), (390, 844)]:
        page.set_viewport_size({"width": width, "height": height})
        trigger = page.get_by_role("button", name="Mở menu")
        trigger.click()
        dialog = page.get_by_role("dialog")
        expect(dialog.get_by_role("button", name="Đóng menu")).to_be_focused()
        for key in ["Tab"] * 18 + ["Shift+Tab"] * 18:
            page.keyboard.press(key)
            assert dialog.evaluate("node => node.contains(document.activeElement)")
        page.keyboard.press("Escape")
        expect(dialog).not_to_be_visible()
        expect(trigger).to_be_focused()


def account_flow(page, connect):
    page.context.clear_cookies()
    page.goto(BASE)
    login(page, USERNAME, "frontend-new-password")
    expect(page).to_have_url(BASE + "/trang-chu")
    uid = page.request.get(BASE + "/api/me").json()["ma_nguoi_dung"]
    with connect() as connection:
        connection.execute(
            """INSERT INTO lan_kiem_tra (ma_nguoi_dung, loai_nguon_dau_vao, van_ban_goc_dau_vao,
                    hash_kho_tham_chieu, so_phien_ban_kho, trang_thai, diem_tong_the)
               SELECT %s, 'paste', 'paginate', 'hash', 1, 'success', (n %% 3) * 30
               FROM generate_series(1, 203) AS n""", (uid,),
        )
    overview = page.request.get(BASE + "/api/checks/overview").json()
    assert overview["count"] > 200
    open_profile(page)
    metrics = page.locator(".metrics")
    expect(metrics.get_by_text(str(overview["count"]), exact=True)).to_be_visible()
    average = f"{overview['average']:.2f}".rstrip("0").rstrip(".").replace(".", ",")
    expect(metrics.get_by_text(average + "%", exact=True)).to_be_visible()
    page.get_by_label("Tên hiển thị").fill("Tên đang sửa")
    page.get_by_role("radio", name="Tối", exact=True).press("Space")
    expect(page.get_by_label("Tên hiển thị")).to_have_value("Tên đang sửa")
    page.reload()
    expect(page.locator("html")).to_have_attribute("data-theme", "dark")
    page.get_by_role("radio", name="Theo hệ thống").press("Space")
    for scheme in ["light", "dark"]:
        page.emulate_media(color_scheme=scheme)
        expect(page.locator("html")).to_have_attribute("data-theme", scheme)
    page.context.clear_cookies()
    nav(page, "Trang chủ")
    expect(page).to_have_url(BASE + "/dang-nhap")
    expect(page.locator(".metrics")).to_have_count(0)


def workspace_flow(page):
    page.set_viewport_size({"width": 1440, "height": 900})
    username = "workspace_student"
    created = page.request.post(BASE + "/api/auth/register", data={
        "username": username, "email": "workspace@example.org", "display_name": "Người đọc",
        "password": DEFAULT_PASSWORD, "confirmation": DEFAULT_PASSWORD,
    })
    assert created.status == 201
    login(page, username)
    quick = page.get_by_label("Văn bản kiểm tra nhanh")
    editor = page.get_by_label("Nội dung văn bản cần kiểm tra")
    submit = page.get_by_role("button", name="Kiểm tra văn bản", exact=True)
    text_a = "Nghiên cứu ngôn ngữ tiếng Việt."
    text_b = "Dữ liệu kiểm tra thứ hai có nội dung khác."
    expect(page.locator("#main")).to_be_focused()
    expect(page).to_have_title(re.compile("Trang chủ"))
    page.locator(".skip-link").press("Enter")
    expect(page.locator("#main")).to_be_focused()
    trigger = page.locator(".account-trigger")
    for mode in ("no-preference", "reduce"):
        page.emulate_media(reduced_motion=mode)
        trigger.press("Space")
        menu = page.locator("#account-links")
        expect(menu).to_be_visible()
        assert menu.evaluate("n => getComputedStyle(n).animationName") == (
            "none" if mode == "reduce" else "appear")
        page.keyboard.press("Tab")
        page.keyboard.press("Escape")
        expect(trigger).to_be_focused()
    page.emulate_media(reduced_motion="no-preference")
    quick.fill("   ")
    submit.click()
    expect(quick).to_be_focused()
    expect(page.get_by_role("alert")).to_contain_text("Vui lòng nhập")
    quick.fill(text_a)
    for status in [409, 413, 422]:
        message = f"Lỗi kiểm thử {status}"
        page.route("**/api/checks", lambda route: route.fulfill(status=status, json={"detail": message}), times=1)
        submit.click()
        expect(page.get_by_role("alert")).to_have_text(message)
        expect(quick).to_have_value(text_a)
        if status != 409:
            expect(quick).to_be_focused()
    page.locator(".theme-toggle").click()
    page.get_by_role("link", name="Tải tài liệu").click()
    expect(page.get_by_role("tab", name="Tải tài liệu")).to_have_attribute("aria-selected", "true")
    picker = page.get_by_label("Chọn tệp văn bản")
    for name, content, error in [("trống.txt", b"", "rỗng"), ("sai.pdf", b"abc", "TXT"),
                                 ("lớn.txt", b"a" * (10 * 1024 * 1024 + 1), "10 MiB")]:
        picker.set_input_files(dict(name=name, mimeType="text/plain", buffer=content))
        expect(page.get_by_role("alert")).to_contain_text(error)
    held = []
    page.route("**/api/files/preview", lambda route: held.append(route), times=1)
    picker.set_input_files(dict(name="a.txt", mimeType="text/plain", buffer=b"First file"))
    expect(page.get_by_text("Đang đọc tệp…")).to_be_visible()
    picker.set_input_files(dict(name="Tiếng Việt.txt", mimeType="text/plain", buffer=text_b.encode()))
    expect(page.locator("pre")).to_have_text(text_b)
    assert len(held) == 1
    held.pop().continue_()
    tab(page, "Nhập văn bản")
    expect(editor).to_have_value(text_a)
    assert 0.4 <= editor.bounding_box()["height"] / page.viewport_size["height"] <= 0.55
    editor.focus()
    page.keyboard.press("Shift+Tab")
    expect(page.get_by_role("button", name="Xóa nội dung")).to_be_focused()
    page.keyboard.press("Tab")
    expect(editor).to_be_focused()
    page.locator(".check-guide summary").press("Space")
    expect(page.locator(".check-guide p")).to_be_visible()
    page.keyboard.press("Enter")
    expect(page.locator(".check-guide p")).not_to_be_visible()
    editor.fill("Tiếng Việt 🚀")
    expect(page.locator(".editor-footer small")).to_have_text("12 ký tự · Khoảng 3 từ")
    editor.fill(text_a)
    page.get_by_role("button", name="Xóa nội dung").click()
    page.get_by_role("button", name="Hoàn tác").click()
    expect(editor).to_have_value(text_a)
    tab(page, "Tải tài liệu")
    expect(page.locator("pre")).to_have_text(text_b)
    nav(page, "Trang chủ")
    expect(quick).to_have_value(text_a)
    page.route("**/api/checks", lambda route: route.abort(), times=1)
    submit.click()
    expect(page.get_by_role("alert")).to_contain_text("kết nối")
    expect(quick).to_have_value(text_a)
    page.route("**/api/checks", lambda route: held.append(route))
    submit.evaluate("button => { button.click(); button.click(); }")
    expect(page.get_by_text("Đang phân tích văn bản…")).to_be_visible()
    expect(page.get_by_text("Đang chờ kết quả kiểm tra văn bản…")).to_be_visible(timeout=9000)
    expect(quick).to_have_value(text_a)
    expect(page.get_by_role("progressbar")).to_have_count(0)
    expect(page).to_have_url(BASE + "/trang-chu")
    expect(submit).to_be_disabled()
    assert len(held) == 1
    with page.expect_response("**/api/checks", timeout=180_000) as first:
        held.pop().continue_()
    page.unroute("**/api/checks")
    assert first.value.status == 201
    id_a = first.value.json()["ma_lan_kiem_tra"]
    expect(page).to_have_url(f"{BASE}/ket-qua?id={id_a}")
    expect(page.locator(".document").first).to_contain_text(text_a)
    nav(page, "Kiểm tra mới")
    editor.fill(text_b)
    with page.expect_response("**/api/checks", timeout=180_000) as second:
        submit.click()
    assert second.value.status == 201
    id_b = second.value.json()["ma_lan_kiem_tra"]
    assert id_a != id_b
    expect(page).to_have_url(f"{BASE}/ket-qua?id={id_b}")
    expect(page.locator(".document").first).to_contain_text(text_b)
    page.route("**/api/checks?limit=5", lambda route: route.abort(), times=1)
    nav(page, "Trang chủ")
    expect(page.locator(".resume")).to_contain_text(text_b)
    expect(quick).to_have_value(text_b)
    page.get_by_role("button", name="Thử lại").click()
    page.locator(".recent-link").filter(has_text=text_a).click()
    expect(page.locator(".document").first).to_contain_text(text_a)
    page.reload()
    expect(page.locator(".document").first).to_contain_text(text_a)
    page.go_back()
    expect(page.locator(".resume a")).to_have_attribute("href", f"/ket-qua?id={id_a}")
    page.go_forward()
    expect(page.locator(".document").first).to_contain_text(text_a)
    assert page.request.delete(f"{BASE}/api/checks/{id_a}").status == 204
    nav(page, "Trang chủ")
    expect(page.locator(".resume")).to_contain_text(text_b)
    expect(page.locator(".resume")).not_to_contain_text(text_a)
    quick.fill("Nội dung riêng tư")
    page.get_by_role("button", name="Tài khoản", exact=True).click()
    page.get_by_role("button", name="Đăng xuất", exact=True).click()
    login(page, USERNAME, "frontend-new-password")
    expect(quick).to_have_value("")
    page.goto(f"{BASE}/ket-qua?id={id_b}")
    expect(page.get_by_role("alert")).to_contain_text("Không tìm thấy")
    expect(page.locator(".reader")).to_have_count(0)


def reader_flow(page, sample):
    """Check real 440-sentence data first, then isolate edge cases with one intercepted GET."""
    page.set_viewport_size({"width": 1440, "height": 900})
    nav(page, "Trang chủ")
    text = ("🚀. " + sample + "\n") * 220
    assert len(text) == 10780
    page.get_by_label("Văn bản kiểm tra nhanh").fill(text)
    with page.expect_response("**/api/checks", timeout=480_000) as response:
        page.get_by_role("button", name="Kiểm tra văn bản", exact=True).click()
    assert response.value.status == 201
    result = response.value.json()
    cid = result["ma_lan_kiem_tra"]
    url = f"{BASE}/ket-qua?id={cid}"
    report = f"/bao-cao?id={cid}"
    expect(page).to_have_url(url)
    expect(page.locator(".sentence")).to_have_count(440)
    expect(page.locator(".density-map button")).to_have_count(440)
    expect(page.locator(".report-link")).to_have_attribute("href", report)
    expect(page.locator("nav a", has_text="Báo cáo")).to_have_attribute("href", report)
    other = page.context.new_page()
    other.goto(url)
    expect(other.locator(".sentence")).to_have_count(440)
    other.close()
    page.reload()
    expect(page.locator(".sentence")).to_have_count(440)
    calls = []

    def observe(request):
        if "/api/checks" in request.url:
            calls.append(request.url)

    page.on("request", observe)
    paper = page.locator(".reading-paper")
    normalized = result["summary"]["van_ban_chuan_hoa_dau_vao"]
    assert paper.text_content() == normalized
    copied = paper.evaluate("""el => {
        const range = document.createRange(), selection = getSelection();
        range.selectNodeContents(el); selection.removeAllRanges(); selection.addRange(range);
        const value = selection.toString(); selection.removeAllRanges(); return value;
    }""")
    assert copied == normalized
    expect(page.locator('.sentence[tabindex="0"]')).to_have_count(1)
    expect(page.locator('.density-map [tabindex="0"]')).to_have_count(1)
    first = page.locator(".sentence").first
    first.press("End")
    expect(page.locator(".sentence").last).to_be_focused()
    page.keyboard.press("Home")
    expect(first).to_be_focused()
    first.press("F6")
    expect(page.locator(".evidence-body")).to_be_focused()
    page.keyboard.press("Escape")
    sentence = page.locator(".sentence").nth(3)
    sentence.click()
    outline = page.get_by_role("button", name="Danh sách câu", exact=True)
    outline.click()
    page.get_by_label("Thứ tự câu").select_option("score")
    page.get_by_label("Chỉ câu đánh dấu").check()
    page.locator(".outline-list button").filter(has_text="Câu 4 ·").click()
    page.locator(".density-map button").nth(3).click()
    expect(sentence).to_have_attribute("aria-pressed", "true")
    expect(page.locator(".evidence-heading")).to_contain_text("Câu 4")
    top = sentence.bounding_box()["y"]
    page.locator(".pair-list button").nth(1).click()
    assert abs(sentence.bounding_box()["y"] - top) <= 2
    page.locator(".theme-toggle").click()
    expect(page.locator(".pair-list button").nth(1)).to_have_attribute("aria-pressed", "true")
    split = page.get_by_role("separator")
    split.press("ArrowLeft")
    expect(split).to_have_attribute("aria-valuenow", "34")
    for label in ["A+ · Tăng cỡ chữ", "A− · Giảm cỡ chữ", "Tập trung đọc", "Thoát tập trung",
                  "Cuộn toàn tài liệu", "Vừa cửa sổ", "Bản gốc", "Bản chuẩn hóa"]:
        page.get_by_role("button", name=label, exact=True).click()
    expect(sentence).to_have_attribute("aria-pressed", "true")
    tab(page, "Nguồn tham chiếu")
    page.locator(".ranked summary").first.click()
    page.locator(".ranked .actions button").nth(1).click()
    expect(page.locator(".excerpt h3")).to_have_text(result["top_references"][0]["pair_id"])
    tab(page, "Phân tích nâng cao")
    for group in ["0", "10", "21"]:
        page.get_by_label("Nhóm câu").select_option(group)
        expect(page.locator(".heatmap tbody tr")).to_have_count(20)
    page.set_viewport_size({"width": 320, "height": 568})
    matrix = page.locator(".matrix-scroll")
    expect(page.locator(".matrix-hint")).to_be_visible()
    matrix.evaluate("el=>el.scrollLeft=el.scrollWidth")
    expect(page.locator(".matrix-hint")).to_be_hidden()
    page.set_viewport_size({"width": 1440, "height": 900})
    page.locator(".heatmap button").first.click()
    expect(page.locator(".evidence-panel")).to_have_count(1)
    for width, height in [(390, 844), (320, 568)]:
        page.set_viewport_size({"width": width, "height": height})
        for mode in ["no-preference", "reduce"]:
            page.emulate_media(reduced_motion=mode)
            for i in [0, 219, 439]:
                target = page.locator(".sentence").nth(i)
                target.evaluate("el=>el.scrollIntoView({block:'center'})")
                pos = "el=>[el.getBoundingClientRect().top,el.closest('.paper-scroll').scrollTop,scrollY]"
                before = target.evaluate(pos)
                target.click()
                dialog = page.get_by_role("dialog")
                expect(dialog).to_be_visible()
                close = dialog.get_by_role("button", name="Đóng", exact=True)
                expect(close).to_be_focused()
                assert dialog.evaluate("n => getComputedStyle(n).animationName") == (
                    "none" if mode == "reduce" else "reader-sheet")
                page.keyboard.press("Shift+Tab")
                assert dialog.evaluate("e=>e.contains(document.activeElement)")
                page.keyboard.press("Tab")
                expect(close).to_be_focused()
                if i:
                    page.keyboard.press("Escape")
                else:
                    close.click()
                expect(target).to_be_focused()
                after = target.evaluate(pos)
                assert max(abs(a-b) for a, b in zip(before, after)) <= 2, (before, after)
                print("Position", width, mode, i+1, before, after, flush=True)
        assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
    spacing = page.add_style_tag(content="""
        * { line-height: 1.5 !important; letter-spacing: .12em !important; word-spacing: .16em !important; }
        p { margin-bottom: 2em !important; }
    """)
    assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
    expect(page.get_by_role("button", name="Câu trước")).to_be_visible()
    spacing.evaluate("el => el.remove()")
    target = page.locator(".sentence").nth(219)
    target.evaluate("el=>el.scrollIntoView({block:'center'})")
    target.click()
    expect(page.get_by_role("dialog")).to_be_visible()
    page.set_viewport_size({"width": 390, "height": 844})
    page.keyboard.press("Escape")
    expect(target).to_be_focused()
    expect(target).to_be_in_viewport()
    page.set_viewport_size({"width": 320, "height": 568})
    page.remove_listener("request", observe)
    assert not calls, calls
    page.emulate_media(reduced_motion="no-preference")
    page.goto(BASE + "/ket-qua?id=-1")
    expect(page.get_by_role("alert")).to_contain_text("không hợp lệ")
    page.goto(BASE + "/ket-qua?id=99999999")
    expect(page.get_by_role("alert")).to_be_visible()
    expect(page.locator(".reader")).to_have_count(0)

    # Controlled fixture only. Preserve real IDs and test zero vs absent and max within a version.
    a, b = result["input_segments"][:2]
    ref = result["top_references"][0]
    pair = {**b["matches"][0], "ma_phien_ban_tai_lieu": ref["ma_phien_ban_tai_lieu"],
            "pair_id": ref["pair_id"], "raw_semantic_score": -0.25, "semantic_score": 0}
    a["matches"] = []
    b["matches"] = [dict(pair, ma_doan=9001, similarity_score=0, similarity_percentage=0),
                    dict(pair, ma_doan=9002, similarity_score=0.66, similarity_percentage=66),
                    dict(pair, ma_doan=9003, ma_phien_ban_tai_lieu=result["top_references"][1]["ma_phien_ban_tai_lieu"],
                         similarity_score=0, similarity_percentage=0)]
    result["summary"]["van_ban_chuan_hoa_dau_vao"] = None
    page.route(f"**/api/checks/{cid}", lambda r: r.fulfill(json=result), times=1)
    page.goto(url)
    expect(paper).to_have_text(normalized)
    tab(page, "Phân tích nâng cao")
    row = page.locator(".heatmap tbody tr").nth(1)
    expect(row.locator("button").nth(1)).to_have_text("0%")
    expect(row.locator("td").nth(2)).to_contain_text("Chưa lưu điểm")
    assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
    row.locator("button").first.click()
    expect(page.locator(".excerpt")).to_contain_text("Đoạn 9002")
    expect(page.locator(".raw-cosine")).to_contain_text("-0,2500")
    page.keyboard.press("Escape")
    page.locator(".sentence").first.click()
    expect(page.get_by_role("dialog")).to_contain_text("Chưa lưu đoạn nguồn")
    page.keyboard.press("Escape")


def history_flow(page, sample):
    """Use a fresh account and actual exports. Intercept only failure and race cases."""
    page.context.clear_cookies()
    page.goto(BASE)
    page.set_viewport_size({"width": 1440, "height": 900})
    expect.set_options(timeout=20_000)
    username = "history_student"
    created = page.request.post(BASE + "/api/auth/register", data={
        "username": username, "email": "history@example.org", "display_name": "Người tra cứu",
        "password": DEFAULT_PASSWORD, "confirmation": DEFAULT_PASSWORD,
    })
    assert created.status == 201
    login(page, username)
    expect(page.get_by_label("Văn bản kiểm tra nhanh")).to_be_visible()
    nav(page, "Lịch sử")
    expect(page.locator(".library-empty a")).to_have_attribute("href", "/kiem-tra-moi")
    nav(page, "Báo cáo")
    expect(page.get_by_text("Chưa có lượt kiểm tra nào được lưu.")).to_be_visible()

    def create(text):
        response = page.request.post(BASE + "/api/checks", multipart={"text": text}, timeout=180_000)
        assert response.status == 201
        return response.json()["summary"]

    first = create("🚀. " + sample)
    other = [create(f"Nghiên cứu hội họa ngoài trời tại Huế, nhóm {n}.") for n in range(13)]
    a, b = (str(row["ma_lan_kiem_tra"]) for row in (first, other[-1]))
    assert first["diem_tong_the"] == 75 and other[-1]["diem_tong_the"] != 75
    calls = []

    def observe(request):
        if "/api/checks" in request.url:
            calls.append((request.method, request.url.split("/api/")[1]))

    def button(label):
        return page.get_by_role("button", name=label, exact=True)

    def settle():
        page.wait_for_load_state("networkidle")

    def download_file(label, filename):
        with page.expect_download() as event:
            button(label).click()
        file = event.value
        assert file.suggested_filename == filename
        raw = file.path().read_bytes()
        if filename.endswith(".csv"):
            assert raw.startswith(b"\xef\xbb\xbf")
        return raw.decode("utf-8-sig")

    page.on("request", observe)
    rows = page.locator(".library-row")
    search = page.get_by_label("Tìm kiếm", exact=True)
    source = page.get_by_label("Nguồn đầu vào")
    low = page.get_by_label("Tối thiểu (%)")
    high = page.get_by_label("Tối đa (%)")
    nav(page, "Lịch sử")
    expect(rows).to_have_count(12)
    expect(page.locator(".library-stats")).to_be_visible()
    settle()
    assert len(calls) == 2
    calls.clear()
    search.press_sequentially("abcde", delay=110)
    expect(page.get_by_text("Không có kết quả phù hợp")).to_be_visible()
    settle()
    assert len(calls) == 2 and all("search_query=abcde" in url for _, url in calls)
    assert sum("overview?" in url for _, url in calls) == 1
    calls.clear()
    low.fill("101")
    high.fill("2")
    low.fill("10")
    expect(page.get_by_role("alert")).to_contain_text("tối thiểu")
    page.wait_for_timeout(450)
    assert not calls
    button("Xóa bộ lọc").click()
    expect(rows).to_have_count(12)
    held = []
    page.route("**/api/checks?*search_query=abcde*", lambda route: held.append(route), times=1)
    with page.expect_request("**/api/checks?*search_query=abcde*"):
        search.fill("abcde")
    search.fill("Nghiên cứu")
    expect(rows).to_have_count(12)
    held.pop().fulfill(json=[])
    source.select_option("paste")
    high.fill("99,9")
    expect(page.locator(".library-stats")).to_contain_text("13 lượt")
    settle()
    calls.clear()
    button("Trang sau").click()
    expect(rows).to_have_count(1)
    settle()
    assert len(calls) == 1 and "limit=12&offset=12" in calls[0][1]
    exported = download_file("Tải CSV lịch sử", "lich_su_kiem_tra.csv")
    records = list(csv.DictReader(io.StringIO(exported)))
    assert len(records) == 13 and {int(r["Mã"]) for r in records} == {r["ma_lan_kiem_tra"] for r in other}
    assert "hội họa" in exported and "offset" not in calls[-1][1] and "max_score=99.9" in calls[-1][1]
    page.route("**/api/checks?*", lambda route: route.abort(), times=1)
    source.select_option("all")
    expect(page.get_by_role("alert")).to_be_visible()
    button("Thử lại danh sách").click()
    expect(search).to_have_value("Nghiên cứu")
    expect(rows).to_have_count(12)
    button("Xóa bộ lọc").click()
    expect(page.locator(".library-stats")).to_contain_text("14 lượt")
    button("Trang sau").click()
    expect(rows).to_have_count(2)
    result = BASE + "/ket-qua?id=" + a
    report = BASE + "/bao-cao?id=" + a
    picker = page.get_by_label("Chọn lượt kiểm tra")
    paper = page.locator(".academic-report")

    def verify_a():
        expect(page).to_have_url(report)
        expect(picker).to_have_value(a)
        expect(page.locator(".report-picker option:checked")).to_contain_text(sample)
        expect(page.locator(".paper-text")).to_contain_text(sample)
        # Admin tests previously added a reference, changing the average Hybrid score.
        average = f"{first['diem_trung_binh_ket_hop']:.2f}".rstrip("0").rstrip(".").replace(".", ",")
        for value in ("75%", "6/8", "1/2", average + "%", "100%"):
            expect(paper).to_contain_text(value)

    expect(rows.last.locator("h2 a")).to_have_attribute("href", result.removeprefix(BASE))
    rows.last.locator("h2 a").press("Enter")
    expect(page).to_have_url(result)
    page.locator(".report-link").click()
    verify_a()
    page.go_back()
    expect(page.locator(".length-score")).to_have_text("75%")
    page.go_forward()
    verify_a()
    page.reload()
    verify_a()
    tab_page = page.context.new_page()
    tab_page.goto(BASE + page.get_by_role("link", name="Mở trang Kết quả").get_attribute("href"))
    expect(tab_page.locator(".length-score")).to_have_text("75%")
    tab_page.close()
    nav(page, "Trang chủ")
    page.locator(".resume a").click()
    page.locator(".report-link").click()
    verify_a()

    page.route(f"**/api/checks/{b}", lambda route: held.append(route), times=1)
    with page.expect_request(f"**/api/checks/{b}"):
        picker.select_option(b)
    expect(paper).to_have_count(0)
    expect(page.locator("nav a", has_text="Kết quả")).to_have_attribute("href", "/ket-qua?id=" + b)
    # A belongs to page two. Back restores its URL while B is still pending.
    page.go_back()
    verify_a()
    held.pop().fulfill(json={})
    page.route(f"**/api/checks/{a}/report?format=md", lambda route: held.append(route), times=1)
    with page.expect_request("**/report?format=md"):
        button("Xem trước nội dung báo cáo Markdown").click()
    picker.select_option(b)
    preview = page.locator(".report-preview pre")
    expect(preview).to_contain_text(f"(#{b})")
    held.pop().fulfill(body="stale")
    expect(preview).to_contain_text(f"(#{b})")
    expect(page.locator(".paper-text")).to_contain_text("hội họa")
    button("Trang sau").click()
    expect(page.locator(".report-picker option", has_text="#" + a + " ·")).to_have_count(1)
    expect(picker).to_have_value(b)
    page.route("**/report?format=md", lambda route: route.abort(), times=1)
    picker.select_option(a)
    verify_a()
    button("Thử lại bản xem trước").click()
    expect(preview).to_contain_text(f"(#{a})")
    page.route("**/report?format=html", lambda route: route.abort(), times=1)
    button("Tải báo cáo HTML").click()
    html = download_file("Thử tải lại", f"bao_cao_kiem_tra_{a}.html")
    md = download_file("Tải báo cáo Markdown", f"bao_cao_kiem_tra_{a}.md")
    detail = download_file("Tải bảng câu CSV", f"chi_tiet_cau_{a}.csv")
    for body in (html, md):
        assert "#" + a in body and sample in body and "75.00%" in body
    parsed = list(csv.DictReader(io.StringIO(detail)))
    assert len(parsed) == 2 and parsed[1]["Nội dung"] == sample and parsed[1]["Cần đối chiếu"] == "Có"

    nav(page, "Lịch sử")
    button("Trang sau").click()
    expect(rows).to_have_count(2)
    rows.last.get_by_text("Báo cáo").click()
    verify_a()
    page.get_by_role("link", name="Mở trang Kết quả").click()
    expect(page).to_have_url(result)
    nav(page, "Lịch sử")
    expect(rows).to_have_count(2)
    page.set_viewport_size({"width": 320, "height": 568})
    page.emulate_media(reduced_motion="reduce")
    page.locator(".theme-toggle").click()
    assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
    calls.clear()
    rows.first.get_by_text("Báo cáo").click()
    button("Xuất báo cáo").press("Enter")
    expect(button("Tải báo cáo HTML")).to_be_visible()
    button("Tải báo cáo HTML").press("Escape")
    expect(button("Xuất báo cáo")).to_be_focused()
    page.go_back()
    expect(rows).to_have_count(2)
    button("Bộ lọc").click()
    expect(source).to_be_visible()
    button("Ẩn bộ lọc").click()
    trigger = rows.first.get_by_role("button")
    trigger.focus()
    page.keyboard.press("Enter")
    dialog = page.get_by_role("dialog")
    expect(button("Hủy")).to_be_focused()
    assert dialog.evaluate("d => d.getAnimations().every(a => a.effect.getTiming().duration <= 1)")
    for key, label in [("Shift+Tab", "Xóa"), ("Tab", "Hủy"), ("Escape", None)]:
        page.keyboard.press(key)
        expect(button(label) if label else trigger).to_be_focused()
    trigger.press("Space")
    button("Hủy").press("Enter")
    expect(trigger).to_be_focused()
    assert not [r for r in calls if r[0] == "DELETE"]
    victim = other[0]["ma_lan_kiem_tra"]
    page.route(f"**/api/checks/{victim}", lambda route: route.abort(), times=1)
    trigger.click()
    expect(dialog).to_contain_text(f"#{victim}")
    button("Xóa").click()
    expect(dialog.get_by_role("alert")).to_be_visible()
    expect(rows).to_have_count(2)
    with page.expect_response(f"**/api/checks/{victim}") as response:
        button("Thử xóa lại").click()
    assert response.value.status == 204
    expect(rows).to_have_count(1)
    trigger.click()
    expect(dialog).to_contain_text(sample)
    with page.expect_response(f"**/api/checks/{a}") as response:
        button("Xóa").evaluate("b => { b.click(); b.click() }")
    assert response.value.status == 204
    expect(rows).to_have_count(12)
    expect(page.locator(".library-stats")).to_contain_text("12 lượt")
    expect(page.get_by_role("navigation", name="Phân trang")).to_have_count(0)
    assert [url for method, url in calls if method == "DELETE"] == [f"checks/{victim}"] * 2 + [f"checks/{a}"]
    nav(page, "Trang chủ")
    expect(page.locator(".resume a")).to_have_attribute("href", "/ket-qua?id=" + b)
    page.set_viewport_size({"width": 1440, "height": 900})
    for path in (report, result, report + "&id=0", BASE + "/bao-cao?id=abc"):
        page.goto(path)
        expect(page.get_by_role("alert")).to_be_visible()
        expect(page).to_have_url(path)
        expect(page.locator(".reader,.academic-report")).to_have_count(0)
    page.goto(BASE + "/bao-cao")
    expect(page).to_have_url(BASE + "/bao-cao?id=" + b)
    expect(paper).to_contain_text("hội họa")
    button("Tài khoản").click()
    button("Đăng xuất").click()
    login(page, "workspace_student")
    expect(page.get_by_label("Văn bản kiểm tra nhanh")).to_be_visible()
    page.goto(BASE + "/bao-cao?id=" + b)
    expect(page.get_by_role("alert")).to_contain_text("Không tìm thấy")
    expect(paper).to_have_count(0)
    nav(page, "Lịch sử")
    expect(search).to_have_value("")
    expect(rows.first).to_be_visible()
    page.context.clear_cookies()
    rows.first.get_by_text("Báo cáo").click()
    expect(page).to_have_url(BASE + "/dang-nhap")
    expect(paper).to_have_count(0)
    page.remove_listener("request", observe)


def check_download(page, name, extension):
    with page.expect_download() as captured:
        page.get_by_role("button", name=name).click()
    assert captured.value.suggested_filename.endswith(extension)
    assert Path(captured.value.path()).read_bytes()


def user_flow(page, sample):
    page.goto(BASE)
    expect(page).to_have_url(BASE + "/dang-nhap")
    page.get_by_label("Tên đăng nhập", exact=True).fill(USERNAME)
    page.get_by_label("Mật khẩu", exact=True).fill("incorrect")
    attempts = []

    def count_logins(request):
        if request.url.endswith("/api/auth/login") and request.method == "POST":
            attempts.append(request.url)

    page.on("request", count_logins)
    page.get_by_role("button", name="Đăng nhập", exact=True).evaluate(
        "button => { button.click(); button.click(); }"
    )
    expect(page.get_by_role("alert")).to_contain_text("Tên đăng nhập hoặc mật khẩu")
    page.remove_listener("request", count_logins)
    assert len(attempts) == 1
    page.get_by_role("link", name="Tạo tài khoản mới").click()
    page.get_by_role("button", name="Đăng ký", exact=True).click()
    expect(page.get_by_label("Tên đăng nhập", exact=True)).to_be_focused()
    expect(page.locator("[aria-invalid=true]")).to_have_count(5)
    for label, value in [("Tên đăng nhập", USERNAME), ("Email", "student@example.org"),
                         ("Tên hiển thị", "Sinh viên thử nghiệm"), ("Mật khẩu", DEFAULT_PASSWORD),
                         ("Xác nhận mật khẩu", DEFAULT_PASSWORD)]:
        page.get_by_label(label, exact=True).fill(value)
    confirmation = page.get_by_label("Xác nhận mật khẩu", exact=True)
    confirmation.fill("khong-khop")
    page.get_by_role("button", name="Đăng ký", exact=True).click()
    expect(confirmation).to_be_focused()
    expect(page.get_by_role("alert")).to_have_text("Mật khẩu xác nhận chưa khớp.")
    confirmation.fill(DEFAULT_PASSWORD)
    page.get_by_role("button", name="Đăng ký", exact=True).click()
    expect(page.get_by_text("Tạo tài khoản thành công", exact=False)).to_be_visible()
    page.get_by_role("link", name="Đăng nhập", exact=True).click()
    login(page, USERNAME)
    expect(page).to_have_url(BASE + "/trang-chu")
    expect(page.get_by_text("Chưa có lượt kiểm tra nào", exact=False)).to_be_visible()
    open_profile(page)
    expect(page.locator(".metric strong").nth(2)).to_have_text("0")
    expect(page.locator(".metric strong").nth(3)).to_have_text("—")
    page.goto(BASE + "/quan-tri")
    expect(page).to_have_url(BASE + "/trang-chu")
    page.context.clear_cookies(name="text_similarity_session")
    with page.expect_response(lambda r: r.url.endswith("/api/auth/refresh") and r.request.method == "POST") as renewal:
        page.reload()
    assert renewal.value.status == 204
    expect(page.get_by_role("heading", name="Kiểm tra nhanh")).to_be_visible()

    nav(page, "Kiểm tra mới")
    page.get_by_role("tab").first.focus()
    for key, index in [("End", 1), ("Home", 0), ("ArrowLeft", 1), ("ArrowRight", 0)]:
        page.keyboard.press(key)
        active = page.get_by_role("tab").nth(index)
        expect(active).to_be_focused()
        expect(active).to_have_attribute("aria-selected", "true")
    page.get_by_role("button", name="Kiểm tra văn bản", exact=True).click()
    expect(page.get_by_role("alert")).to_contain_text("Vui lòng nhập nội dung")
    page.get_by_role("button", name="Nạp văn bản mẫu").click()
    expect(page.get_by_label("Nội dung văn bản cần kiểm tra")).not_to_have_value("")
    page.get_by_role("button", name="Xóa nội dung").click()
    expect(page.get_by_label("Nội dung văn bản cần kiểm tra")).to_have_value("")
    page.get_by_label("Nội dung văn bản cần kiểm tra").fill("🚀. " + sample)
    with page.expect_response(lambda r: r.url.endswith("/api/checks") and r.request.method == "POST", timeout=180_000) as response:
        page.get_by_role("button", name="Kiểm tra văn bản", exact=True).click()
    assert response.value.ok, response.value.text()
    original = response.value.json()
    expect(page).to_have_url(f"{BASE}/ket-qua?id={original['ma_lan_kiem_tra']}")
    page.locator(".theme-toggle").click()
    page.get_by_role("button", name="Tài khoản", exact=True).click()
    page.keyboard.press("Escape")
    expect(page.get_by_role("button", name="Tài khoản", exact=True)).to_be_focused()
    assert page.locator(".product-bar").bounding_box()["height"] == 40
    expect(page.locator(".length-score")).to_have_text("75%")
    expect(page.locator(".reader-stats")).to_contain_text("1/2")
    expect(page.locator(".reader-stats")).to_contain_text("6/8")
    expect(page.locator(".reader-stats")).to_contain_text("77,71%")
    expect(page.locator(".reader-stats")).to_contain_text("100%")
    flagged = [segment for segment in original["input_segments"] if segment["dang_chu_y"]]
    assert flagged
    normalized = original["summary"]["van_ban_chuan_hoa_dau_vao"]
    actual = page.locator("mark").evaluate_all(
        "(nodes) => nodes.map(node => node.firstChild.textContent)"
    )
    expected = [normalized[row["vi_tri_bat_dau"]:row["vi_tri_ket_thuc"]] for row in flagged]
    assert actual == expected, (actual, expected)
    page.locator(".sentence").first.click()
    expect(page.locator(".evidence-heading")).to_contain_text("Câu 1")
    tab(page, "Nguồn tham chiếu")
    expect(page.get_by_role("heading", name="Nguồn có điểm tương đồng cao nhất")).to_be_visible()
    tab(page, "Phân tích nâng cao")
    expect(page.get_by_role("heading", name="Phân bố điểm tương đồng")).to_be_visible()
    expect(page.locator(".heatmap")).to_be_visible()

    page.get_by_role("link", name="Xuất báo cáo").click()
    expect(page.get_by_role("heading", name="Bảng phân tích chi tiết theo câu")).to_be_visible()
    for name, ext in [("Tải báo cáo Markdown", ".md"), ("Tải báo cáo HTML", ".html"), ("Tải bảng câu CSV", ".csv")]:
        check_download(page, name, ext)
    page.get_by_text("Xem trước nội dung báo cáo Markdown", exact=True).click()
    expect(page.locator("pre")).to_contain_text("# BÁO CÁO")
    page.get_by_role("link", name="Mở trang Kết quả").click()
    expect(page.locator(".length-score")).to_have_text("75%")
    expect(page.locator(".reader-stats")).to_contain_text("1/2")
    expect(page.locator(".reader-stats")).to_contain_text("6/8")
    expect(page.locator(".reader-stats")).to_contain_text("77,71%")
    expect(page.locator(".reader-stats")).to_contain_text("100%")

    nav(page, "Kiểm tra mới")
    tab(page, "Tải tài liệu")
    file_input = page.get_by_label("Chọn tệp văn bản", exact=False)
    file_input.set_input_files(dict(name="loi.docx", mimeType="application/octet-stream", buffer=b"invalid"))
    expect(page.get_by_role("alert")).to_contain_text("docx")
    document = Document()
    document.add_paragraph(sample)
    buffer = io.BytesIO()
    document.save(buffer)
    file_input.set_input_files(dict(name="mau.docx", mimeType="application/octet-stream", buffer=buffer.getvalue()))
    expect(page.get_by_text("Đã đọc tệp mau.docx thành công.")).to_be_visible()
    page.get_by_role("button", name="Kiểm tra văn bản", exact=True).click()
    expect(page.locator(".reader-identity h1", has_text="mau.docx")).to_be_visible(timeout=120_000)

    nav(page, "Lịch sử")
    page.get_by_role("button", name="Tỷ lệ trùng lặp theo thời gian").click()
    expect(page.locator(".library-stats meter").first).to_be_visible()
    page.get_by_label("Nguồn đầu vào").select_option("upload")
    expect(page.locator(".library-row")).to_have_count(1)
    check_download(page, "Tải CSV lịch sử", ".csv")
    page.locator(".library-row button").click()
    page.get_by_role("button", name="Xóa", exact=True).click()
    expect(page.get_by_text("Không có kết quả phù hợp", exact=False)).to_be_visible()
    page.get_by_label("Nguồn đầu vào").select_option("all")
    page.locator(".library-row").get_by_text("Báo cáo").click()
    expect(page).to_have_url(f"{BASE}/bao-cao?id={original['ma_lan_kiem_tra']}")

    open_profile(page)
    page.get_by_label("Tên hiển thị").fill("Sinh viên cập nhật")
    page.get_by_role("button", name="Lưu thay đổi").click()
    expect(page.get_by_text("Đã cập nhật hồ sơ.")).to_be_visible()
    page.get_by_role("button", name="Tài khoản", exact=True).click()
    expect(page.locator("#account-links strong")).to_have_text("Sinh viên cập nhật")
    page.keyboard.press("Escape")
    page.get_by_label("Mật khẩu hiện tại").fill(DEFAULT_PASSWORD)
    for label in ["Mật khẩu mới", "Xác nhận mật khẩu mới"]:
        page.get_by_label(label, exact=True).fill("frontend-new-password")
    page.get_by_role("button", name="Đổi mật khẩu").click()
    expect(page.get_by_text("Đã đổi mật khẩu thành công.")).to_be_visible()
    login(page, USERNAME, "frontend-new-password")
    expect(page).to_have_url(BASE + "/trang-chu")
    page.get_by_role("button", name="Tài khoản", exact=True).click()
    page.get_by_role("button", name="Đăng xuất", exact=True).click()
    expect(page).to_have_url(BASE + "/dang-nhap")
    page.go_back()
    expect(page).to_have_url(BASE + "/dang-nhap")
    expect(page.locator(".product-bar")).to_have_count(0)


def admin_flow(page, connect):
    login(page, ADMIN)
    expect(page).to_have_url(BASE + "/quan-tri")
    expect(page.get_by_role("heading", name="Phiên kiểm tra gần đây")).to_be_visible()
    tab(page, "Tài khoản")
    page.get_by_label("Tìm kiếm tài khoản").fill(USERNAME)
    row = page.locator(".ops-accounts tbody tr").filter(has_text=USERNAME)
    expect(row).to_be_visible()
    for label, expected in [("Vô hiệu hóa", "Vô hiệu hóa"), ("Kích hoạt", "Hoạt động"),
                            ("Đổi vai trò", "Quản trị viên"), ("Đổi vai trò", "Người dùng")]:
        row.get_by_role("button", name=label).click()
        page.get_by_role("button", name="Xác nhận", exact=True).click()
        expect(row.get_by_role("cell", name=expected, exact=True)).to_be_visible()
    tab(page, "Giám sát")
    page.get_by_label("Tìm kiếm phiên kiểm tra").fill(USERNAME)
    expect(page.get_by_role("heading", name="Hoạt động theo ngày")).to_be_visible()

    nav(page, "Quản lý kho")
    expect(page.get_by_role("tab", name="Danh mục / Chi tiết")).to_have_attribute("aria-selected", "true")
    tab(page, "Tổng quan")
    expect(page.get_by_role("heading", name="Độ phủ embedding")).to_be_visible()
    page.get_by_label("Thống kê theo thời gian").select_option("daily")
    expect(page.get_by_role("heading", name="Biến động kho theo ngày")).to_be_visible()
    tab(page, "Thêm tài liệu")
    button = lambda name: page.get_by_role("button", name=name, exact=True)
    button("Lưu tài liệu tham chiếu").click()
    expect(page.locator("[name=title]")).to_have_attribute("aria-invalid", "true")
    page.get_by_label("Tiêu đề tài liệu").fill("Tham chiếu kiểm thử")
    page.get_by_label("Nội dung văn bản tham chiếu").fill("Văn bản tham chiếu riêng cho kiểm thử giao diện.")
    posts = []
    page.on("request", lambda r: posts.append(r.url) if r.method in ("POST", "PATCH") and "/admin/" in r.url else None)
    button("Lưu tài liệu tham chiếu").dblclick()
    expect(page.get_by_text("Đã thêm tài liệu tham chiếu", exact=False)).to_be_visible(timeout=90_000)
    assert len(posts) == 1
    tab(page, "Danh mục / Chi tiết")
    button("Trang sau").click()
    expect(page.get_by_text("Trang 2", exact=True)).to_be_visible()
    expect(button("Trang trước")).to_be_enabled()
    page.get_by_label("Tìm kiếm tài liệu").fill("Tham chiếu kiểm thử")
    page.locator(".wh-row").filter(has_text="Tham chiếu kiểm thử").click()
    trigger = button("Ngừng sử dụng tài liệu")
    trigger.click()
    expect(button("Hủy")).to_be_focused()
    page.keyboard.press("Shift+Tab")
    expect(button("Xác nhận")).to_be_focused()
    page.keyboard.press("Escape")
    expect(trigger).to_be_focused()
    assert len(posts) == 1
    trigger.click()
    button("Xác nhận").dblclick()
    button("Kích hoạt tài liệu").click()
    button("Xác nhận").click()
    expect(page.get_by_text("Đã kích hoạt tài liệu", exact=False)).to_be_visible()
    assert len(posts) == 3
    button("Tạo phiên bản mới").click()
    page.locator("form:visible [name=version_note]").fill("Thử nghiệm phiên bản")
    tab(page, "Tải tệp")
    upload = page.locator("form:visible input[type=file]")
    upload.set_input_files(dict(name="bad.pdf", mimeType="application/pdf", buffer=b"invalid"))
    expect(page.get_by_text("Chỉ hỗ trợ tệp TXT hoặc DOCX.")).to_be_visible()
    upload.set_input_files(dict(name="version.txt", mimeType="text/plain", buffer="Nội dung đã cập nhật.".encode()))
    expect(page.get_by_text("Đã đọc tệp version.txt thành công.")).to_be_visible()
    button("Tạo phiên bản mới").click()
    expect(page.get_by_text("Đã tạo phiên bản v2", exact=False)).to_be_visible(timeout=90_000)
    button("Mở trong Danh mục").click()
    selector = page.get_by_label("Phiên bản đang xem")
    for version in ("1", "2", "1"):
        selector.select_option(version)
        expect(page.locator(".wh-text:visible")).to_contain_text("Văn bản tham chiếu" if version == "1" else "đã cập nhật")

    tab(page, "Thêm tài liệu")
    tab(page, "Nhập nhiều tệp")
    page.locator(".wh-drop:visible input").set_input_files([
        dict(name="tai-lieu-lo.txt", mimeType="text/plain", buffer="Tài liệu nhập lô dùng kiểm thử.".encode()),
        dict(name="loi.docx", mimeType="application/octet-stream", buffer=b"invalid"),
    ])
    button("Kiểm tra danh sách tệp").click()
    expect(page.get_by_text("Không hợp lệ", exact=True)).to_be_visible()
    button("Nhập 1 tệp hợp lệ").dblclick()
    expect(page.get_by_text("Đã nhập", exact=True)).to_be_visible(timeout=90_000)
    expect(page.get_by_text("Đã xử lý 2/2")).to_be_visible()
    assert sum("/commit?" in url for url in posts) == 1
    page.locator(".wh-job:visible button").first.click()
    expect(page.locator(".wh-pane h2")).to_have_text("tai-lieu-lo")

    with closing(connect()) as connection, connection:
        segment, content = connection.execute(
            "SELECT ma_doan, noi_dung_chuan_hoa FROM doan_tham_chieu ORDER BY ma_doan DESC LIMIT 1"
        ).fetchone()
        connection.execute("DELETE FROM vector_nhung WHERE ma_doan = %s", (segment,))
        connection.execute("UPDATE doan_tham_chieu SET noi_dung_chuan_hoa = '' WHERE ma_doan = %s", (segment,))
    tab(page, "Đồng bộ embedding")
    page.get_by_role("button", name="Đồng bộ 1 đoạn").click()
    expect(page.get_by_text("Lỗi đồng bộ", exact=True)).to_be_visible(timeout=90_000)
    with closing(connect()) as connection, connection:
        connection.execute("UPDATE doan_tham_chieu SET noi_dung_chuan_hoa = %s WHERE ma_doan = %s", (content, segment))
    page.get_by_role("button", name="Thử lại 1 đoạn bị lỗi").click()
    expect(page.get_by_text("Đã đồng bộ", exact=True)).to_be_visible(timeout=90_000)
    tab(page, "Lịch sử phiên bản")
    page.get_by_label("Loại nguồn phiên bản").select_option("upload")
    expect(page.locator(".wh-history").filter(has_text="version.txt")).to_be_visible()

    nav(page, "Phương pháp và đánh giá")
    expect(page.get_by_role("heading", name="Công thức tính độ tương đồng")).to_be_visible()
    tab(page, "Khảo sát ngưỡng")
    expect(page.get_by_role("heading", name="Kết quả theo ngưỡng")).to_be_visible()
    tab(page, "Kết quả thực nghiệm")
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
        channel = os.getenv("PLAYWRIGHT_CHANNEL", "msedge")
        if channel in {"firefox", "webkit", "chromium"}:
            browser = getattr(playwright, channel).launch()
        else:
            browser = playwright.chromium.launch(channel=channel)
        stack.callback(browser.close)
        context = browser.new_context(accept_downloads=True)
        stack.callback(context.close)
        page = context.new_page()
        errors = []
        page.on("pageerror", lambda err: errors.append(str(err)))
        user_flow(page, sample)
        print("User flow passed", flush=True)
        admin_flow(page, connect)
        print("Admin flow passed", flush=True)
        drawer_flow(page)
        page.get_by_role("button", name="Mở menu").click()
        nav(page, "Phương pháp và đánh giá")
        expect(page.get_by_role("dialog")).not_to_be_visible()
        expect(page.get_by_role("heading", name="Phương pháp & đánh giá")).to_be_visible()
        assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
        print("Mobile navigation and browser error checks passed", flush=True)
        account_flow(page, connect)
        print("Account, theme and expiry checks passed", flush=True)
        workspace_flow(page)
        print("Workspace flow passed", flush=True)
        reader_flow(page, sample)
        print("Reader flow passed", flush=True)
        history_flow(page, sample)
        print("History and reports passed", flush=True)
        admin_workspace_flow(page, connect, BASE, login, ADMIN, "workspace_student", tab)
        print("Admin workspace passed", flush=True)
        warehouse_flow(page, connect, BASE, login, ADMIN, "workspace_student", tab)
        print("Warehouse workspace passed", flush=True)
        methodology_flow(page, BASE, login, ADMIN, "workspace_student", tab)
        print("Methodology and scientific charts passed", flush=True)
        assert not errors, errors


if __name__ == "__main__":
    main()
