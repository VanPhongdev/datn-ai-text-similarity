"""Browser parity smoke/audit for the Streamlit UI, driven by a disposable DB copy."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import socket
import sqlite3
import subprocess
import sys
import time
import traceback
from pathlib import Path

from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
from playwright.sync_api import sync_playwright

from ui_manifest import FORBIDDEN_TEXT, MANIFEST, PAGES, ROOT, source_location


TMP = ROOT / "tmp" / "ui_check"
DB_SOURCE = ROOT / "storage" / "app.db"
DB_PATH = TMP / "ui_parity.db"
BASE = "http://127.0.0.1:8599"
ERRORS: list[dict] = []
COUNTS = {"THIẾU": 0, "THỪA": 0, "RÒ RỈ": 0, "HỎNG": 0, "MẠNG/CONSOLE": 0, "STYLE": 0, "ĐÁNH DẤU": 0, "QUÁ GIỜ": 0}
FIXED = 0


def say(message: str) -> None:
    print(message, flush=True)


def log_error(kind: str, page: str, state: str, size: str, detail: str, source: str = "") -> None:
    COUNTS[kind] = COUNTS.get(kind, 0) + 1
    record = {"kind": kind, "page": page, "state": state, "size": size, "detail": detail, "source": source}
    ERRORS.append(record)
    say(f"[{kind}] {page} | {state} | {size} | {detail} | {source or 'không xác định'}")


def prepare_database() -> None:
    TMP.mkdir(parents=True, exist_ok=True)
    for screenshot in TMP.glob("failure-*.png"):
        screenshot.unlink()
    if not DB_SOURCE.is_file():
        raise RuntimeError(f"Thiếu cơ sở dữ liệu nguồn: {DB_SOURCE}")
    if DB_PATH.exists():
        DB_PATH.unlink()
    source = sqlite3.connect(f"file:{DB_SOURCE.resolve()}?mode=ro", uri=True)
    target = sqlite3.connect(DB_PATH)
    try:
        source.backup(target)
    finally:
        target.close()
        source.close()
    con = sqlite3.connect(DB_PATH)
    try:
        old_ids = [row[0] for row in con.execute("SELECT ma_lan_kiem_tra FROM lan_kiem_tra ORDER BY ma_lan_kiem_tra DESC LIMIT -1 OFFSET 12")]
        con.execute("PRAGMA foreign_keys=ON")
        con.executemany("DELETE FROM lan_kiem_tra WHERE ma_lan_kiem_tra=?", ((value,) for value in old_ids))
        con.commit()
    finally:
        con.close()
    DYNAMIC_TEXT[:] = stored_text_values()


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def launch_app() -> subprocess.Popen:
    port = 8599
    global BASE
    BASE = f"http://127.0.0.1:{port}"
    env = os.environ.copy()
    env.update({
        "UI_DEV": "1",
        "PYTHONIOENCODING": "utf-8",
        "PLAGIARISM_DATABASE_PATH": str(DB_PATH),
        "STREAMLIT_BROWSER_GATHER_USAGE_STATS": "false",
        "PYTHONPATH": str(ROOT / "tests") + os.pathsep + str(ROOT) + os.pathsep + env.get("PYTHONPATH", ""),
    })
    log_path = TMP / "streamlit.log"
    log_file = log_path.open("w", encoding="utf-8")
    process = subprocess.Popen(
        [sys.executable, "-m", "streamlit", "run", str(ROOT / "app.py"), "--server.headless", "true", "--server.port", str(port)],
        cwd=ROOT, env=env, stdout=log_file, stderr=subprocess.STDOUT,
        creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0,
    )
    process._ui_log_file = log_file  # type: ignore[attr-defined]
    deadline = time.monotonic() + 60
    import urllib.request
    while time.monotonic() < deadline:
        if process.poll() is not None:
            log_file.flush()
            raise RuntimeError(f"Streamlit đã thoát; xem {log_path}")
        try:
            with urllib.request.urlopen(BASE, timeout=1) as response:
                if response.status < 500:
                    return process
        except Exception:
            time.sleep(.25)
    raise TimeoutError("Streamlit không sẵn sàng trong 60 giây")


def stop_process(process: subprocess.Popen | None) -> None:
    if process is None:
        return
    try:
        if os.name == "nt" and process.poll() is None:
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(process.pid)], capture_output=True, timeout=15)
        elif process.poll() is None:
            process.terminate()
            process.wait(timeout=10)
    finally:
        stream = getattr(process, "_ui_log_file", None)
        if stream:
            stream.close()


def wait_stable(page) -> None:
    page.locator('[data-testid="stApp"]').wait_for(state="visible", timeout=30000)
    # App content and the custom sidebar are produced by the initial Streamlit script run.
    page.locator('[data-testid="stSidebar"]').wait_for(state="visible", timeout=30000)
    page.wait_for_function("document.querySelectorAll('[data-testid=stSidebar] a').length >= 5", timeout=30000)
    page.wait_for_function("!/(?:^|\\n)(?:Stop|Running)(?:\\n|$)/.test(document.body.innerText)", timeout=30000)
    page.wait_for_timeout(300)
    page.wait_for_function("""() => {
      const spinner = [...document.querySelectorAll('[data-testid="stSpinner"], [role="progressbar"]')].some(e => {
        const r=e.getBoundingClientRect(); return r.width && r.height && getComputedStyle(e).visibility !== 'hidden';
      });
      const running = [...document.querySelectorAll('button,[data-testid="stStatusWidget"],[role="status"]')].some(e => ['Running','Stop'].includes((e.innerText||e.textContent||'').trim()) || /running/i.test(e.getAttribute('aria-label')||''));
      return !spinner && !running;
    }""", timeout=30000)
    page.wait_for_timeout(700)


def wait_page_ready(page, page_name: str) -> None:
    targets = {
        "home": "text=Gần đây",
        "submit": "Bắt đầu kiểm tra",
        "results": ".result-hero, .clean-state, .empty-state",
        "history": "button:has-text('Tải CSV'), .history-empty",
        "report": ".report-sheet",
        "methods": "text=Kết quả thực nghiệm đã lưu",
        "settings": "text=Chưa có nội dung",
    }
    target = targets[page_name]
    page.locator(target).first.wait_for(state="attached", timeout=30000)
    page.wait_for_timeout(300)


def visible_snapshot(page) -> dict:
    return page.evaluate("""() => {
      const visible = (el) => {
        const s=getComputedStyle(el), r=el.getBoundingClientRect();
        if(s.display==='none'||s.visibility==='hidden'||Number(s.opacity)===0||!r.width||!r.height) return false;
        if(r.bottom<0||r.top>innerHeight||r.right<0||r.left>innerWidth) return true; // Scrollable document content remains reachable.
        const x=Math.min(innerWidth-1,Math.max(0,r.left+r.width/2)), y=Math.min(innerHeight-1,Math.max(0,r.top+r.height/2));
        const hit=document.elementFromPoint(x,y);
        return !hit || hit===el || el.contains(hit) || hit.contains(el);
      };
      const walker=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT);
      const texts=[]; let n;
      while(n=walker.nextNode()) {
        const text=n.nodeValue.replace(/\\s+/g,' ').trim(); if(!text) continue;
        const p=n.parentElement; if(!p||['SCRIPT','STYLE','NOSCRIPT'].includes(p.tagName)) continue;
        if(visible(p)) texts.push({text,tag:p.tagName,cls:String(p.className||'').slice(0,100)});
      }
      const controls=[...document.querySelectorAll('button,a,input,textarea,select,[role="tab"],[role="slider"],[role="radio"],[role="checkbox"]')].filter(visible).map(e=>({tag:e.tagName,role:e.getAttribute('role')||'',label:(e.getAttribute('aria-label')||e.getAttribute('title')||e.innerText||e.value||'').trim().replace(/\\s+/g,' ').slice(0,120)}));
      return {texts,controls,sidebar:document.querySelectorAll('[data-testid="stSidebar"]').length,headers:document.querySelectorAll('.page-header h1').length,overflow:document.documentElement.scrollWidth>document.documentElement.clientWidth,
        brokenImages:[...document.images].filter(i=>visible(i)&&(!i.complete||i.naturalWidth===0)).map(i=>i.src),
        brokenSvgs:[...document.querySelectorAll('svg')].filter(visible).filter(s=>!s.getBBox().width||!s.getBBox().height).length,
        icons:[...document.querySelectorAll('[data-testid="stIconMaterial"]')].filter(visible).map(e=>({text:e.innerText.trim(),font:getComputedStyle(e).fontFamily})),
        ellipses:[...document.querySelectorAll('body *')].filter(e=>visible(e)&&getComputedStyle(e).textOverflow==='ellipsis'&&e.scrollWidth>e.clientWidth+2&&!e.title).map(e=>({text:(e.innerText||'').slice(0,60),tag:e.tagName,cls:String(e.className||'').slice(0,90),scroll:e.scrollWidth,client:e.clientWidth})),
        overlap:[]};
    }""")


def source_strings() -> list[str]:
    result = []
    for path in [ROOT / "app.py", *sorted((ROOT / "views").glob("*.py"))]:
        try:
            import ast
            tree = ast.parse(path.read_text(encoding="utf-8"))
        except (SyntaxError, OSError):
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                text = " ".join(node.value.split())
                if len(text) >= 3:
                    result.append(text)
    return result


SOURCE_TEXT = source_strings()
DYNAMIC_TEXT: list[str] = []


def stored_text_values() -> list[str]:
    values = []
    con = sqlite3.connect(f"file:{DB_PATH.resolve()}?mode=ro", uri=True)
    try:
        tables = [row[0] for row in con.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")]
        for table in tables:
            columns = [row[1] for row in con.execute(f'PRAGMA table_info("{table}")')]
            if not columns:
                continue
            quoted = ",".join('"' + column.replace('"', '""') + '"' for column in columns)
            for row in con.execute(f'SELECT {quoted} FROM "{table}"'):
                values.extend(value for value in row if isinstance(value, str) and len(value) > 2)
    finally:
        con.close()
    for path in (ROOT / "data").rglob("*"):
        if not path.is_file() or path.suffix.lower() not in {".csv", ".txt", ".json", ".md"}:
            continue
        try:
            content = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        values.extend(line.strip().strip('"') for line in content.splitlines() if len(line.strip()) > 2)
    return values


def check_snapshot(page, page_name: str, state: str, size: str, manifest: dict, check_id: int | None = None) -> None:
    snap = visible_snapshot(page)
    for frame in page.frames:
        if frame == page.main_frame:
            continue
        try:
            frame_text = frame.locator("body").inner_text(timeout=1000).strip()
            if frame_text and frame.frame_element().is_visible():
                snap["texts"].append({"text": frame_text, "tag": "IFRAME", "cls": "component-frame"})
                for control in frame.locator("button,a,input,textarea,select,[role='tab'],[role='slider']").all():
                    if control.is_visible():
                        label = (control.get_attribute("aria-label") or control.get_attribute("title") or control.inner_text()).strip()
                        snap["controls"].append({"tag": "IFRAME", "role": "", "label": label})
        except Exception:
            continue
    visible = " ".join(item["text"] for item in snap["texts"])
    page_manifest = next(item for item in manifest["scenarios"] if item["page"] == page_name)
    result_state = "pending" if "pending" in state else "failed" if "failed" in state else "clean" if "sạch" in state else "success"
    for item in page_manifest["required"]:
        if item.get("condition") and item["condition"] != result_state:
            continue
        if item["text"] not in visible:
            log_error("THIẾU", page_name, state, size, f"Không thấy REQUIRED: {item['text']}", item["source"])
    for text in FORBIDDEN_TEXT:
        if text.casefold() in visible.casefold():
            log_error("RÒ RỈ", page_name, state, size, f"Nội dung cấm hiển thị: {text}", "tests/ui_manifest.py")
    if any(token in visible for token in ("<div", "&lt;div", "&amp;", "unsafe_allow_html", "```", "{...}", "[object Object]")):
        log_error("RÒ RỈ", page_name, state, size, "Phát hiện HTML/markdown/object chưa render", "views/*.py")
    if snap["sidebar"] != 1:
        log_error("THỪA" if snap["sidebar"] > 1 else "THIẾU", page_name, state, size, f"Số sidebar={snap['sidebar']} (mong đợi 1)", "views/ui_shared.py:198")
    if snap["headers"] > 1:
        log_error("THỪA", page_name, state, size, f"Có {snap['headers']} tiêu đề trang", "views/ui_shared.py:223")
    for selector, name in (("[data-testid='stAppDeployButton']", "Deploy"), ("[data-testid='stMainMenu']", "menu mặc định"), ("[data-testid='stDecoration']", "thanh trang trí"), ("footer", "chân trang Streamlit")):
        visible_count = page.locator(selector).evaluate_all("els=>els.filter(e=>{const r=e.getBoundingClientRect(),s=getComputedStyle(e);return r.width>0&&r.height>0&&s.visibility!=='hidden'&&s.display!=='none'}).length")
        if visible_count:
            log_error("THỪA", page_name, state, size, f"Giao diện Streamlit thừa: {name} ({visible_count})", "views/ui_shared.py:136")
    if snap["overflow"]:
        log_error("HỎNG", page_name, state, size, "Trang tràn ngang ở viewport hiện tại", "views/*.py")
    intentional_ellipsis = {"history-doc-excerpt": "Trích đoạn lịch sử được rút gọn có chủ ý để bảng quét nhanh; toàn văn mở ở trang kết quả."}
    unexplained = [value for value in snap["ellipses"] if not any(token in value["cls"] for token in intentional_ellipsis)]
    if unexplained:
        log_error("HỎNG", page_name, state, size, f"Nội dung ellipsis chưa có tooltip: {unexplained[:3]}", "views/*.py")
    if snap["brokenImages"] or snap["brokenSvgs"]:
        log_error("HỎNG", page_name, state, size, f"Ảnh/SVG hỏng: {snap['brokenImages'][:2]}, SVG rỗng={snap['brokenSvgs']}", "views/*.py")
    raw_icons = [icon for icon in snap["icons"] if icon["text"] in {"home", "add_circle", "fact_check", "history", "science", "settings", "keyboard_double_arrow_left"} and "Material" not in icon["font"]]
    if raw_icons:
        log_error("HỎNG", page_name, state, size, f"Ligature icon hiện thành chữ: {raw_icons[:3]}", "views/ui_shared.py:210")
    for item in snap["texts"]:
        text = item["text"]
        if text in FORBIDDEN_TEXT or len(text) < 2:
            continue
        if not any(text in literal or literal in text for literal in SOURCE_TEXT) and not any(text in value or value in text for value in DYNAMIC_TEXT):
            # Dynamic values are limited to data-backed labels/numbers and are cross-checked against the disposable DB.
            if not any(ch.isdigit() for ch in text) and text not in {"⋯", "‹", "›", "→", "·", "×"}:
                log_error("THỪA", page_name, state, size, f"Text không truy được về literal trong nguồn: {text[:100]}", page_manifest["required"][0]["source"])
    for control in snap["controls"]:
        label = control["label"]
        if label and not any(label in literal or literal in label for literal in SOURCE_TEXT) and not any(label in value or value in label for value in DYNAMIC_TEXT):
            # Retain Streamlit's labeled sidebar-collapse control so users can reopen the custom sidebar.
            if label not in {"×", "‹", "›", "⋯", "Skip to main content", "keyboard_double_arrow_left", "Collapse sidebar", "Expand sidebar"}:
                log_error("THỪA", page_name, state, size, f"Điều khiển không có nhãn trong code: {label[:100]}", page_manifest["required"][0]["source"])
    if state.startswith("kết quả"):
        marks = page.locator(".analysis-paper .sentence-mark").count()
        dots = page.locator(".analysis-paper .paper-source-dot").count()
        if marks != dots:
            log_error("ĐÁNH DẤU", page_name, state, size, f"{marks} câu tô nhưng {dots} chấm nguồn", "views/results_page.py:108")
        if check_id is not None and marks:
            con = sqlite3.connect(f"file:{DB_PATH.resolve()}?mode=ro", uri=True)
            try:
                expected = con.execute("SELECT thu_tu_doan,noi_dung_goc,vi_tri_bat_dau,vi_tri_ket_thuc FROM doan_dau_vao WHERE ma_lan_kiem_tra=? AND dang_chu_y=1 ORDER BY thu_tu_doan", (check_id,)).fetchall()
                original = con.execute("SELECT van_ban_chuan_hoa_dau_vao FROM lan_kiem_tra WHERE ma_lan_kiem_tra=?", (check_id,)).fetchone()
            finally:
                con.close()
            rendered = page.locator(".analysis-paper .sentence-mark").evaluate_all("nodes => nodes.map(node => ({text:node.innerText.replace(/\\s+/g,' ').trim(), sentence:node.closest('[id^=sentence-]')?.id}))")
            if len(rendered) != len(expected):
                log_error("ĐÁNH DẤU", page_name, state, size, f"Số câu được tô {len(rendered)} khác dữ liệu {len(expected)}", "views/results_page.py:104")
            for (order, sentence, start, end), node in zip(expected, rendered):
                stored_text = " ".join(str(sentence).split())
                shown_text = " ".join(str(node["text"]).split())
                span_text = str(original[0] or "")[int(start):int(end)] if original else ""
                if shown_text != stored_text or node["sentence"] != f"sentence-{order}" or span_text != sentence:
                    log_error("ĐÁNH DẤU", page_name, state, size, f"Câu {order+1} lệch văn bản/vị trí nguồn", "views/results_page.py:88")

    # Project token checks are performed only when a corresponding element exists.
    styles = page.evaluate("""() => {
      const body=getComputedStyle(document.body), title=document.querySelector('.page-header h1'), side=document.querySelector('[data-testid="stSidebar"]');
      const primary=document.querySelector('[data-testid="stBaseButton-primary"]');
      const serif=document.querySelector('.analysis-paper .paper-text,.compare-paper');
      const mono=document.querySelector('.mono,.hero-config-values b,.segment-score');
      return {body:body.fontFamily,title:title&&getComputedStyle(title).fontSize,sidebar:side&&getComputedStyle(side).backgroundColor,button:primary&&getComputedStyle(primary).backgroundImage,serif:serif&&getComputedStyle(serif).fontFamily,mono:mono&&getComputedStyle(mono).fontFamily}
    }""")
    font_checks = page.evaluate("""async () => {
      await Promise.all([document.fonts.load('12px Inter'),document.fonts.load('12px "Source Serif 4"'),document.fonts.load('12px "JetBrains Mono"')]);
      return {inter:document.fonts.check('12px Inter'),serif:document.fonts.check('12px "Source Serif 4"'),mono:document.fonts.check('12px "JetBrains Mono"')};
    }""")
    if "Inter" not in styles["body"]:
        log_error("STYLE", page_name, state, size, f"Font body không theo token Inter: {styles['body']}", "views/ui_shared.py:152")
    if styles["title"] and styles["title"] not in {"20px", "29px"}:
        log_error("STYLE", page_name, state, size, f"Cỡ tiêu đề bất thường: {styles['title']}", "views/ui_shared.py:145")
    if styles["sidebar"] and styles["sidebar"] not in {"rgb(11, 31, 63)", "rgba(0, 0, 0, 0)"}:
        log_error("STYLE", page_name, state, size, f"Màu sidebar sai token: {styles['sidebar']}", "views/ui_shared.py:145")
    if styles["button"] and "linear-gradient" not in styles["button"]:
        log_error("STYLE", page_name, state, size, f"Nút chính thiếu gradient: {styles['button']}", "views/ui_shared.py:159")
    if styles["serif"] and "Source Serif 4" not in styles["serif"]:
        log_error("STYLE", page_name, state, size, f"Khối văn bản không dùng Source Serif 4: {styles['serif']}", "views/results_page.py:239")
    if styles["mono"] and "JetBrains Mono" not in styles["mono"]:
        log_error("STYLE", page_name, state, size, f"Khối số/mã không dùng JetBrains Mono: {styles['mono']}", "views/report_page.py:256")
    fonts_dir = ROOT / "static" / "fonts"
    if not list(fonts_dir.glob("*.woff2")):
        say("FONT CHƯA CÓ | static/fonts/ không có WOFF2; bỏ qua kiểm tải font")
    else:
        for name, loaded in font_checks.items():
            if not loaded:
                log_error("STYLE", page_name, state, size, f"Font {name} chưa được nạp cục bộ", "views/ui_shared.py:110")


def navigate(page, page_name: str) -> None:
    # Streamlit initializes its websocket/base path at /. Page links then use its own router.
    page.goto(BASE + "/", wait_until="domcontentloaded", timeout=30000)
    wait_stable(page)
    if page_name == "report":
        page.locator('[data-testid="stSidebar"] a').filter(has_text="Kết quả").first.click(timeout=10000)
        wait_stable(page)
        wait_page_ready(page, "results")
        if page.get_by_role("button", name="Xem báo cáo").count():
            page.get_by_role("button", name="Xem báo cáo").click(timeout=10000)
            wait_stable(page)
        wait_page_ready(page, "report")
        return
    link_name = {"home": "Trang chủ", "submit": "Kiểm tra mới", "results": "Kết quả", "history": "Lịch sử", "methods": "Phương pháp & đánh giá", "settings": "Cài đặt"}[page_name]
    page.locator('[data-testid="stSidebar"] a').filter(has_text=link_name).first.click(timeout=10000)
    wait_stable(page)
    wait_page_ready(page, page_name)
    required_title = next(item["text"] for item in MANIFEST["scenarios"] if item["page"] == page_name for item in item["required"][:1])
    if page_name != "settings":
        page.get_by_text(required_title, exact=False).first.wait_for(state="visible", timeout=30000)


def choose_history_result(page, check_id: int) -> None:
    navigate(page, "history")
    row = page.locator(f'[class*="st-key-history_row_{check_id}"]')
    row.wait_for(state="visible", timeout=15000)
    row.locator("button").first.click(timeout=10000)
    wait_stable(page)
    wait_page_ready(page, "results")


def result_ids() -> tuple[int | None, int | None]:
    con = sqlite3.connect(f"file:{DB_PATH.resolve()}?mode=ro", uri=True)
    try:
        records = con.execute("SELECT ma_lan_kiem_tra, COALESCE(diem_tong_the,0) FROM lan_kiem_tra WHERE trang_thai='success' ORDER BY ma_lan_kiem_tra DESC").fetchall()
        flagged = next((int(i) for i, score in records if float(score) >= 20), None)
        clean = next((int(i) for i, score in records if float(score) == 0), None)
        return flagged, clean
    finally:
        con.close()


def set_status(check_id: int, status: str) -> None:
    con = sqlite3.connect(DB_PATH)
    try:
        con.execute("UPDATE lan_kiem_tra SET trang_thai=?, thong_bao_loi=? WHERE ma_lan_kiem_tra=?", (status, "Lỗi kiểm tra trong fixture UI cô lập" if status == "failed" else None, check_id))
        con.commit()
    finally:
        con.close()


def run_case(browser, page_name: str, state: str, size: tuple[int, int], *, check_id: int | None = None, expected_status: str | None = None, interactions: bool = False) -> None:
    viewport = f"{size[0]}x{size[1]}"
    context = browser.new_context(viewport={"width": size[0], "height": size[1]})
    page = context.new_page()
    page.set_default_timeout(30000)
    console: list[str] = []
    failures: list[str] = []
    page.on("console", lambda msg: console.append(f"{msg.type}: {msg.text}") if msg.type in {"error", "warning"} else None)
    page.on("pageerror", lambda error: console.append(f"pageerror: {error}"))
    page.on("requestfailed", lambda request: failures.append(f"{request.url}: {request.failure}"))
    page.on("response", lambda response: failures.append(f"HTTP {response.status}: {response.url}") if response.status >= 400 else None)
    page.route("**/*", lambda route: route.continue_() if route.request.url.startswith(("http://127.0.0.1", "http://localhost", "ws://127.0.0.1", "ws://localhost")) else route.abort())
    started = time.monotonic()
    case_error_start = len(ERRORS)
    case_state = state
    try:
        if page_name == "results" and check_id is not None:
            choose_history_result(page, check_id)
        else:
            navigate(page, page_name)
        if page_name == "home":
            say(f"DEBUG home url={page.url} body={(page.locator('body').inner_text(timeout=3000) or '')[:450]!r}")
        if expected_status:
            needle = {"pending": "Đang xử lý văn bản", "failed": "Lỗi kiểm tra trong fixture UI cô lập"}.get(expected_status)
            if needle and not page.get_by_text(needle, exact=False).count():
                log_error("THIẾU", page_name, state, viewport, f"Không thấy trạng thái {expected_status}", "views/results_page.py:279")
        check_snapshot(page, page_name, case_state, viewport, MANIFEST, check_id)
        if interactions:
            if page_name == "submit":
                page.get_by_text("Dán văn bản", exact=True).click()
                wait_stable(page)
                check_snapshot(page, page_name, "dán văn bản", viewport, MANIFEST)
                area = page.locator("textarea").first
                special = "Ký tự < > & \" ' cần hiển thị nguyên vẹn."
                area.fill(special)
                if area.input_value() != special:
                    log_error("RÒ RỈ", page_name, "ký tự đặc biệt", viewport, "Nội dung input bị thay đổi", "views/submit_page.py:113")
                if page.get_by_role("button", name="Dùng văn bản mẫu").count():
                    page.get_by_role("button", name="Dùng văn bản mẫu").click()
                    wait_stable(page)
                    page.get_by_role("button", name="Xóa nội dung").click()
                    wait_stable(page)
            elif page_name == "results":
                for tab_name in ("Nguồn trùng khớp", "Đoạn nghi ngờ", "Phân tích điểm"):
                    tab = page.get_by_role("tab", name=tab_name)
                    if tab.count():
                        tab.click(); wait_stable(page)
                        check_snapshot(page, page_name, f"tab {tab_name}", viewport, MANIFEST, check_id)
                if page.get_by_role("button", name="Đối chiếu song song").count():
                    page.get_by_role("button", name="Đối chiếu song song").click(); wait_stable(page)
                    check_snapshot(page, page_name, "đối chiếu song song", viewport, MANIFEST, check_id)
            elif page_name == "history":
                trend = page.get_by_role("button", name="Xu hướng tỷ lệ trùng lặp")
                if trend.count():
                    trend.click(); wait_stable(page)
                if page.get_by_label("Tìm kiếm").count():
                    page.get_by_label("Tìm kiếm").fill("ui-parity-no-match"); wait_stable(page)
                    check_snapshot(page, page_name, "không có kết quả lọc", viewport, MANIFEST)
                    if page.get_by_role("button", name="Xóa lọc").count():
                        page.get_by_role("button", name="Xóa lọc").first.click(); wait_stable(page)
                check = page.get_by_role("checkbox", name="Chọn trang này")
                if check.count():
                    check.check(); wait_stable(page)
                    if page.get_by_role("button", name="Xóa đã chọn").count():
                        page.get_by_role("button", name="Xóa đã chọn").click(); wait_stable(page)
                        check_snapshot(page, page_name, "xác nhận xóa hàng loạt", viewport, MANIFEST)
                        if page.get_by_role("button", name="Hủy").count():
                            page.get_by_role("button", name="Hủy").click(); wait_stable(page)
            elif page_name == "report":
                table = page.get_by_role("button", name="Xem dạng bảng")
                if table.count():
                    table.click(); wait_stable(page)
                    check_snapshot(page, page_name, "xem dạng bảng", viewport, MANIFEST)
            if page_name == "history" and page.get_by_role("button", name="Mở").count():
                page.get_by_role("button", name="Mở").first.hover(); wait_stable(page)

        for failure in failures:
            log_error("MẠNG/CONSOLE", page_name, case_state, viewport, f"Request lỗi: {failure}", "views/ui_shared.py:110")
        for message in console:
            log_error("MẠNG/CONSOLE", page_name, case_state, viewport, message[:200], "app.py")
        if time.monotonic() - started > 30:
            log_error("QUÁ GIỜ", page_name, case_state, viewport, "Kịch bản vượt quá 30 giây", "tests/ui_parity.py")
    except PlaywrightTimeoutError as error:
        log_error("QUÁ GIỜ", page_name, state, viewport, str(error).splitlines()[0][:180], "tests/ui_parity.py")
    except Exception as error:
        log_error("THIẾU", page_name, state, viewport, f"Kịch bản lỗi: {type(error).__name__}: {error}", "tests/ui_parity.py")
    finally:
        if len(ERRORS) > case_error_start:
            try:
                page.screenshot(path=str(TMP / f"failure-{page_name}-{state.replace(' ', '-')}-{viewport}.png"), full_page=True, timeout=10000)
            except Exception:
                pass
        context.close()


def run(quick: bool) -> int:
    process = None
    scenarios_run = 0
    try:
        prepare_database()
        process = launch_app()
        flagged_id, clean_id = result_ids()
        if not flagged_id:
            say("[THIẾU] results | dữ liệu mẫu | — | Không có kết quả đã lưu có điểm từ 20% trở lên để kiểm trạng thái có đánh dấu | storage/app.db (fixture được thiếu)")
        if not clean_id:
            say("[THIẾU] results | dữ liệu sạch | — | Không có kết quả điểm 0% để kiểm trạng thái sạch | storage/app.db (fixture được thiếu)")

        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(channel="msedge", headless=True)
            sizes = [(1440, 900)] if quick else [(1440, 900), (1024, 768)]
            base_pages = list(PAGES)
            for size in sizes:
                for page_name in base_pages:
                    run_case(browser, page_name, "mặc định", size, interactions=not quick)
                    scenarios_run += 1
                if flagged_id:
                    run_case(browser, "results", "kết quả có đánh dấu", size, check_id=flagged_id, interactions=not quick)
                    scenarios_run += 1
                if clean_id:
                    run_case(browser, "results", "kết quả sạch", size, check_id=clean_id)
                    scenarios_run += 1
                    if quick:
                        set_status(clean_id, "failed")
                        run_case(browser, "results", "kết quả failed", size, check_id=clean_id, expected_status="failed")
                        scenarios_run += 1
                        set_status(clean_id, "success")
                if not quick and clean_id:
                    for status in ("pending", "failed"):
                        set_status(clean_id, status)
                        run_case(browser, "results", f"kết quả {status}", size, check_id=clean_id, expected_status=status)
                        scenarios_run += 1
                        set_status(clean_id, "success")
                # The copied DB has real stored history; empty-history case comes last because it clears only the copy.
                if not quick:
                    pass
            if not quick:
                con = sqlite3.connect(DB_PATH)
                try:
                    con.execute("DELETE FROM lan_kiem_tra")
                    con.commit()
                finally:
                    con.close()
                for size in sizes:
                    run_case(browser, "history", "lịch sử rỗng", size)
                    scenarios_run += 1
            browser.close()
        log_file = TMP / "streamlit.log"
        if log_file.exists():
            content = log_file.read_text(encoding="utf-8", errors="replace")
            for line in content.splitlines():
                if "Warning:" in line or "Error:" in line or "Traceback" in line:
                    log_error("MẠNG/CONSOLE", "ứng dụng", "server", "—", line.strip()[:200], "app.py")
    except Exception as error:
        log_error("MẠNG/CONSOLE", "khởi chạy", "chuẩn bị", "—", f"{type(error).__name__}: {error}", "tests/ui_parity.py")
        traceback.print_exc()
    finally:
        stop_process(process)
    say(f"TỔNG KẾT | kịch bản={scenarios_run} | " + " | ".join(f"{name}={count}" for name, count in COUNTS.items()) + f" | đã sửa={FIXED} | còn lại={len(ERRORS)}")
    say("Chạy lại: python tests/ui_parity.py --quick | python tests/ui_parity.py")
    # Keep only failure screenshots; remove temporary database/log files after process shutdown.
    for item in list(TMP.iterdir()) if TMP.exists() else []:
        if item.suffix != ".png":
            try:
                item.unlink() if item.is_file() else shutil.rmtree(item)
            except OSError:
                pass
    return 1 if ERRORS else 0


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser()
    parser.add_argument("--quick", action="store_true", help="Một viewport, các kịch bản trang và kết quả chính")
    args = parser.parse_args()
    if args.quick:
        return run(True)
    quick_result = run(True)
    if quick_result:
        say("Bỏ qua chế độ đủ vì chế độ --quick chưa sạch.")
        return quick_result
    ERRORS.clear()
    for key in COUNTS:
        COUNTS[key] = 0
    return run(False)


if __name__ == "__main__":
    raise SystemExit(main())

