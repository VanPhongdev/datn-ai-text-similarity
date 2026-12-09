"""Run a real authenticated Streamlit check against an isolated SQLite fixture."""

import json
import os
import re
import sqlite3
import subprocess
import sys
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from playwright.sync_api import expect, sync_playwright
from streamlit import config

import e2e_4b_playwright as browser_support

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "docs/week13"
sys.path.insert(0, str(ROOT / "src"))

from plagiarism_checker import database
from plagiarism_checker.semantic_matching import MODEL_REVISION
from plagiarism_checker.user_service import register


def run():
    with TemporaryDirectory() as temp:
        database.DATABASE_PATH = Path(temp) / "test.db"
        browser_support.TEST_DB = database.DATABASE_PATH
        database.initialize_schema()
        register("week13", "week13@example.org", "Kiểm thử tuần 13",
                 "week13-test-pass", "week13-test-pass", acting_user_id=None)
        port = browser_support.free_port()
        url = f"http://127.0.0.1:{port}"
        process = browser_support.launch_app(port, Path(temp) / "streamlit.log")
        try:
            browser_support.wait_ready(process, url)
            with sync_playwright() as pw:
                edge = Path(os.environ["ProgramFiles(x86)"]) / "Microsoft/Edge/Application/msedge.exe"
                browser = pw.chromium.launch(executable_path=str(edge), headless=True)
                page = browser.new_page(viewport={"width": 1440, "height": 1000})
                page.set_default_timeout(120000)
                page.goto(url)
                page.get_by_label("Tên đăng nhập").fill("week13")
                page.get_by_label("Mật khẩu", exact=True).fill("week13-test-pass")
                page.get_by_role("button", name="Đăng nhập", exact=True).click()
                page.wait_for_function("document.cookie.includes('text_similarity_session=')", timeout=20000)
                page.get_by_role("link", name="Tài khoản").click()
                expect(page.get_by_text("Hồ sơ tài khoản", exact=True)).to_be_visible()
                page.reload()
                expect(page.get_by_text("Hồ sơ tài khoản", exact=True)).to_be_visible()
                page.get_by_role("link", name="Trang chủ").click()
                page.get_by_role("button", name="Kiểm tra mới", exact=True).click()
                page.get_by_text("Tải tệp (.txt, .docx)", exact=True).click()
                oversized = Path(temp) / "qua-gioi-han.txt"
                limit = config.get_option("server.maxUploadSize")
                with oversized.open("wb") as handle:
                    handle.truncate(limit * 1024**2 + 1)
                page.locator('input[type=file]').set_input_files(oversized)
                expect(page.get_by_text(re.compile("File must be .* or smaller"))).to_be_visible()
                page.get_by_text("Nhập / dán văn bản", exact=True).click()
                page.get_by_role("button", name="Nạp văn bản mẫu").click()
                entry = page.get_by_label("Nội dung văn bản cần kiểm tra")
                expect(entry).to_have_value(re.compile("Trí tuệ nhân tạo.*"))
                submitted = entry.input_value()
                shots = OUTPUT / "screenshots"
                shots.mkdir(exist_ok=True, parents=True)
                page.screenshot(path=shots / "01-nop.png")
                page.get_by_role("button", name="Kiểm tra trùng lặp", exact=True).click()
                overall_score = page.locator(".overall-banner .overall-score")
                metric = overall_score.inner_text()
                with closing(sqlite3.connect(database.DATABASE_PATH)) as conn:
                    summary = conn.execute("SELECT ma_lan_kiem_tra, van_ban_goc_dau_vao, diem_tong_the FROM lan_kiem_tra").fetchall()
                    assert len(summary) == 1
                    check_id, original, overall = summary[0]
                    assert original == submitted and metric == f"{overall:.2f}%"
                    revision, alpha, threshold = conn.execute("SELECT phien_ban_mo_hinh_ngu_nghia, alpha, nguong_danh_dau FROM cau_hinh_lan_kiem_tra").fetchone()
                    assert revision == MODEL_REVISION
                    segments = conn.execute("SELECT noi_dung_goc, do_dai_tinh_overall, diem_tu_vung_tot_nhat, diem_ngu_nghia_cosine_tot_nhat, diem_tong_hop_tot_nhat, dang_chu_y FROM doan_dau_vao ORDER BY thu_tu_doan").fetchall()
                    assert len(segments) == 3
                    for _, _, lex, sem, score, flag in segments:
                        assert abs(score - (alpha * lex + (1-alpha) * max(0, sem))) < 1e-6
                        assert flag == (score >= threshold)
                    assert overall == round(100 * sum(s[1]*s[5] for s in segments)/sum(s[1] for s in segments), 2)
                expect(page.get_by_text("Lần kiểm tra:", exact=True)).to_be_visible()
                chart_marks = page.get_by_test_id("stPlotlyChart").locator(".js-plotly-plot")
                expect(chart_marks.first).to_be_visible()
                page.screenshot(path=shots / "02-ket-qua.png")
                page.get_by_role("tab", name="Tài liệu tham chiếu khớp nhất").click()
                expect(page.get_by_text("Nguồn có điểm tương đồng cao nhất", exact=True)).to_be_visible()
                expect(chart_marks.last).to_be_visible()
                page.get_by_role("tab", name="Phân tích điểm").click()
                expect(page.get_by_text("Phân bố điểm tương đồng", exact=True)).to_be_visible()
                heatmap = page.get_by_test_id("stPlotlyChart").filter(has=page.locator(".heatmaplayer"))
                expect(heatmap).to_be_visible()
                page.set_viewport_size({"width": 390, "height": 844})
                page.wait_for_function(
                    """() => {
                        const chart = document.querySelector('.heatmaplayer')?.closest('.js-plotly-plot');
                        return chart && chart.getBoundingClientRect().right <= innerWidth + 1;
                    }"""
                )
                page.set_viewport_size({"width": 1440, "height": 1000})
                page.get_by_role("button", name="Tra cứu lịch sử").click()
                page.get_by_role("button", name="Xem kết quả").wait_for()
                page.screenshot(path=shots / "03-lich-su.png")
                page.get_by_role("button", name="Báo cáo", exact=True).click()
                expect(page.get_by_role("heading", name="Báo cáo kiểm tra", exact=True)).to_be_visible()
                expect(page.get_by_text(f"Tóm tắt báo cáo #{check_id}", exact=True)).to_be_visible()
                with page.expect_download() as download:
                    page.get_by_role("button", name="Tải báo cáo HTML (.html)").click()
                assert "Sentence-BERT" not in download.value.path().read_text(encoding="utf-8")
                for name in ("Tải báo cáo Markdown", "Tải bảng câu CSV"):
                    with page.expect_download() as download:
                        page.get_by_role("button", name=name).click()
                    assert download.value.path().stat().st_size > 0
                page.screenshot(path=shots / "04-bao-cao.png")
                page.get_by_role("button", name="Mở trang Kết quả").click()
                expect(overall_score).to_have_text(metric)
                expect(page.locator(".legend-row")).to_contain_text("Không được đánh dấu")
                with closing(sqlite3.connect(database.DATABASE_PATH)) as conn:
                    assert conn.execute("SELECT count(*) FROM lan_kiem_tra").fetchone()[0] == 1
                    assert not conn.execute("PRAGMA foreign_key_check").fetchall()
                page.get_by_role("link", name="Lịch sử", exact=True).click()
                page.get_by_role("button", name="Xóa", exact=True).click()
                expect(page.get_by_role("button", name="Xem kết quả")).to_have_count(0)
                with closing(sqlite3.connect(database.DATABASE_PATH)) as conn:
                    assert conn.execute("SELECT count(*) FROM lan_kiem_tra").fetchone()[0] == 0
                page.get_by_role("button", name="Đăng xuất").click()
                expect(page.get_by_text("Đăng nhập hệ thống", exact=True)).to_be_visible()
                page.wait_for_function("!document.cookie.includes('text_similarity_session=')", timeout=20000)
                page.reload()
                expect(page.get_by_text("Đăng nhập hệ thống", exact=True)).to_be_visible()
                browser.close()
                print(json.dumps(dict(upload_limit_mb=limit, check_id=check_id, revision=revision, alpha=alpha,
                                      threshold=threshold, overall=overall, segments=segments),
                                 ensure_ascii=False, indent=2))
        except Exception:
            print((Path(temp) / "streamlit.log").read_text(encoding="utf8", errors="replace"), file=sys.stderr)
            raise
        finally:
            if os.name == "nt" and process.poll() is None:
                # The Windows venv launcher starts a second interpreter.
                subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"],
                               check=True, stdout=subprocess.DEVNULL)
            browser_support.stop_app(process)


if __name__ == "__main__":
    run()
