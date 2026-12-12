"""Admin workspace tests. Only used with the disposable E2E database."""
from collections import Counter
from playwright.sync_api import expect


def seed_activity(connect, uid):
    """211 synthetic checks in ascending insertion order, including unfinished runs."""
    with connect() as db:
        for day, count in enumerate([23, 25, 34, 19, 56, 24, 30], 1):
            with db.cursor() as cursor:
                cursor.executemany("""
                    INSERT INTO lan_kiem_tra
                    (ma_nguoi_dung, ngay_tao, trang_thai, loai_nguon_dau_vao, ten_tap_tin_dau_vao,
                     van_ban_goc_dau_vao, hash_kho_tham_chieu, so_phien_ban_kho, diem_tong_the, thoi_gian_xu_ly_ms)
                    VALUES (%s,%s,%s,%s,%s,'Dữ liệu thử','test',1,%s,%s)
                """, [
                    (uid, f"2026-12-{day:02} 10:{i:02}:15",
                     "failed" if i % 11 == 0 else "pending" if i % 13 == 0 else "success",
                     "upload" if i % 2 else "paste", f"Nghiên cứu {day}-{i}.txt" if i % 2 else None,
                     None if i % 11 == 0 or i % 13 == 0 else (i * 7) % 49,
                     None if i % 13 == 0 else 136 + 3 * i)
                    for i in range(count)
                ])


def day_counts(rows):
    result = {}
    for row in rows:
        day = row["thoi_gian"][:10]
        result.setdefault(day, Counter())[row["trang_thai"]] += 1
    return dict(sorted(result.items()))


def assert_chart(page, rows):
    days = day_counts(rows)
    bars = page.locator(".daily-bars button")
    expect(bars).to_have_count(len(days))
    page.get_by_role("button", name="Bảng số liệu").click()
    table = page.locator(".daily-table tbody tr")
    expect(table).to_have_count(len(days))
    for i, (date, counts) in enumerate(days.items()):
        label = "/".join(reversed(date.split("-")))
        values = [str(sum(counts.values())), *(str(counts[k]) for k in ("success", "pending", "failed"))]
        assert table.nth(i).locator("th,td").all_text_contents() == [label, *values]
        bar = bars.nth(i)
        expect(bar.locator("b")).to_have_text(values[0])
        detail = (f"{label} · {values[0]} lượt · {values[1]} hoàn thành · "
                  f"{values[2]} đang xử lý · {values[3]} thất bại")
        expect(bar).to_have_accessible_description(detail)
        bar.focus()
        expect(page.get_by_role("tooltip")).to_have_text(detail)
        page.keyboard.press("Enter")
        expect(page.locator(".day-selection")).to_have_text(detail)
        page.keyboard.press("Escape")
        expect(page.get_by_role("tooltip")).to_have_count(0)
    page.get_by_role("button", name="Ẩn bảng số liệu").click()


def admin_workspace_flow(page, connect, base, login, admin, username, tab):
    def button(name):
        return page.get_by_role("button", name=name, exact=True)

    def select(name):
        tab(page, name)

    def get(path):
        return page.request.get(base + "/api/admin/" + path)

    def patch(uid, field, value):
        return page.request.patch(f"{base}/api/admin/users/{uid}/{field}", data={field: value})

    page.set_viewport_size({"width": 1440, "height": 900})
    page.emulate_media(reduced_motion="reduce", color_scheme="dark")
    login(page, username)
    expect(page.get_by_label("Văn bản kiểm tra nhanh")).to_be_visible()
    uid = page.request.get(base + "/api/me").json()["ma_nguoi_dung"]
    for path in ("checks", "overview", "users", "references/overview"):
        assert get(path).status == 403
    assert patch(uid, "role", "admin").status == 403
    page.goto(base + "/quan-tri")
    expect(page).to_have_url(base + "/trang-chu")
    button("Tài khoản").click()
    button("Đăng xuất").click()
    seed_activity(connect, uid)
    login(page, admin)
    bars = page.locator(".daily-bars button")
    expect(bars).to_have_count(7)
    me = page.request.get(base + "/api/me").json()["ma_nguoi_dung"]
    assert patch(me, "role", "user").status == patch(me, "status", "disabled").status == 409
    assert get("overview").json()["total_checks"] > 200
    sample = get("checks?limit=200").json()
    assert len(sample) == 200
    expect(page.locator(".sample-note")).to_contain_text("200")
    assert_chart(page, sample)
    button("Theo trạng thái").press("Enter")
    for i, counts in enumerate(day_counts(sample).values()):
        fill = bars.nth(i).locator(".daily-fill")
        parts = fill.locator("[data-part]").evaluate_all("""els=>Object.fromEntries(els.map(el=>
            [el.dataset.part,el.getBoundingClientRect().height/el.parentNode.getBoundingClientRect().height]))""")
        assert set(parts) == set(counts)
        for status, count in counts.items():
            assert abs(parts[status] - count / sum(counts.values())) < .002
    assert_chart(page, sample)
    button("Tổng lượt").click()
    bars.first.focus()
    page.keyboard.press("ArrowRight")
    expect(bars.nth(1)).to_be_focused()
    page.keyboard.press("Space")
    expect(bars.nth(1)).to_have_attribute("aria-pressed", "true")
    assert page.locator(".daily-tip").evaluate("n=>!n.getAnimations().length")
    before = page.locator("html").get_attribute("data-theme")
    page.locator(".theme-toggle").click()
    expect(page.locator("html")).not_to_have_attribute("data-theme", before)
    button("Thu gọn điều hướng").click()
    button("Mở rộng điều hướng").click()
    page.route("**/admin/references/overview", lambda route: route.abort(), times=1)
    page.reload()
    expect(bars).to_have_count(7)
    expect(page.locator(".work-queue [role=alert]")).to_be_visible()
    button("Thử lại tình trạng kho").click()
    expect(page.locator(".work-queue a")).to_be_visible()
    page.get_by_role("tab", name="Tổng quan").press("ArrowRight")
    expect(page.get_by_role("tab", name="Tài khoản")).to_be_focused()
    search = page.get_by_label("Tìm kiếm tài khoản")
    own = page.locator(".ops-list tbody tr").filter(has_text=admin)
    expect(own).to_contain_text("Được bảo vệ")
    expect(own.get_by_role("button")).to_have_count(0)
    held = []
    page.route("**/admin/users?search=absent*", lambda route: held.append(route), times=1)
    with page.expect_request("**/admin/users?search=absent*"):
        search.fill("absent")
    search.fill(username)
    row = page.locator(".ops-list tbody tr").filter(has_text=username)
    expect(row).to_be_visible()
    held.pop().fulfill(json=[])
    expect(row).to_be_visible()
    page.locator(".ops-filters").get_by_label("Vai trò").select_option("user")
    expect(row).to_be_visible()
    page.set_viewport_size({"width": 320, "height": 568})
    calls = []

    def observe(request):
        if request.method == "PATCH":
            calls.append(request.url)

    page.on("request", observe)
    trigger = row.get_by_role("button", name="Đổi vai trò")
    trigger.press("Enter")
    dialog = page.get_by_role("dialog")
    expect(dialog).to_contain_text(f"#{uid}")
    expect(button("Hủy")).to_be_focused()
    page.keyboard.press("Shift+Tab")
    expect(button("Xác nhận")).to_be_focused()
    page.keyboard.press("Tab")
    expect(button("Hủy")).to_be_focused()
    page.keyboard.press("Escape")
    expect(trigger).to_be_focused()
    trigger.press("Space")
    button("Hủy").press("Enter")
    expect(trigger).to_be_focused()
    assert not calls
    target = f"{base}/api/admin/users/{uid}/status"
    page.route(target, lambda route: route.abort(), times=1)
    row.get_by_role("button", name="Vô hiệu hóa").click()
    button("Xác nhận").click()
    expect(dialog.get_by_role("alert")).to_be_visible()
    expect(row.locator(".ops-badge")).to_have_text("Hoạt động")
    assert calls == [target]
    with page.expect_response(target) as changed:
        button("Thử lại").evaluate("b=>{b.click(); b.click()}")
    assert changed.value.status == 204
    expect(row.locator(".ops-badge")).to_have_text("Vô hiệu hóa")
    assert calls == [target, target]
    row.get_by_role("button", name="Kích hoạt").click()
    button("Xác nhận").click()
    expect(row.locator(".ops-badge")).to_have_text("Hoạt động")
    assert len(calls) == 3
    page.remove_listener("request", observe)
    select("Giám sát")
    journal = page.get_by_label("Tìm kiếm phiên kiểm tra")
    page.route("**/admin/checks?*search_query=absent*", lambda route: held.append(route), times=1)
    with page.expect_request("**/admin/checks?*search_query=absent*"):
        journal.fill("absent")
    journal.fill(username)
    expect(page.locator(".ops-list tbody tr").first).to_contain_text(username)
    held.pop().fulfill(json=[])
    page.get_by_label("Nguồn đầu vào").select_option("upload")
    page.get_by_label("Trạng thái xử lý").select_option("failed")
    expect(page.locator(".ops-list tbody tr").first).to_contain_text("Thất bại")
    expect(page.locator(".ops-list tbody tr").first).to_contain_text("Tải tệp lên")
    assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
    select("Tài khoản")
    expect(search).to_have_value(username)
    select("Giám sát")
    expect(journal).to_have_value(username)
    expect(page.get_by_label("Trạng thái xử lý")).to_have_value("failed")
    page.context.clear_cookies()
    button("Làm mới").click()
    expect(page).to_have_url(base + "/dang-nhap")
    expect(page.locator(".admin-console")).to_have_count(0)
