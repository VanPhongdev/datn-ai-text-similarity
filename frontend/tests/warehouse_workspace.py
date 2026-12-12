"""Warehouse regression. Only run through e2e.py against the disposable test database."""
import re
from contextlib import closing

from playwright.sync_api import expect


def file_limits(page, check):
    mib = 1024 * 1024
    for sizes, allowed in [
        ([1] * 20, True), ([1] * 21, False), ([10 * mib], True), ([10 * mib + 1], False),
        ([10 * mib, 10 * mib, 5 * mib], True), ([10 * mib, 10 * mib, 5 * mib + 1], False),
    ]:
        page.locator(".wh-drop:visible input").evaluate("""(input,sizes)=>{
            const data=new DataTransfer();
            sizes.forEach((n,i)=>data.items.add(new File([new Uint8Array(n)], i+'-giáo trình.txt')));
            input.files=data.files;
            input.dispatchEvent(new Event('change',{bubbles:true}));
        }""", sizes)
        if allowed:
            expect(check).to_be_enabled()
        else:
            expect(check).to_be_disabled()


# Test-only fetch replacement for byte fragmentation, disconnections and invalid final events.
# Actual writes and model errors are exercised separately over HTTP.
CONTROL = r"""() => {
  const real=window.fetch;
  window.sent=[];
  window.fetch=async (url,opts)=>{
    if(!url.includes('stream=true')) return real(url,opts);
    const sync=url.includes('embeddings');
    const ids=sync?JSON.parse(opts.body).segment_ids:[];
    window.sent.push(ids);
    const encoder=new TextEncoder();
    const fault=window.fault;
    return new Response(new ReadableStream({async start(c){
      const send=s=>c.enqueue(encoder.encode(s));
      send(' \n{"do');send('ne":1,"total":'+(ids.length||2)+'}\n');
      await new Promise(r=>setTimeout(r,700));
      if(fault==='disconnect'){ c.error(new TypeError('test'));return }
      if(fault==='error'){send('{"error":"Lỗi máy chủ thử nghiệm"}\n');c.close();return}
      send(JSON.stringify({done:ids.length||2,total:ids.length||2})+'\n\n');
      if(fault!=='missing'){
        const rows=ids.map(id=>({ma_doan:id,ma_tai_lieu:1,status:'Đã đồng bộ',message:'Đối chiếu'}));
        const bytes=encoder.encode(JSON.stringify({results:rows}));
        const n=bytes.findIndex(b=>b>127)+1;
        c.enqueue(bytes.slice(0,n));c.enqueue(bytes.slice(n));
      }
      c.close();
    }}),{headers:{'Content-Type':'application/x-ndjson'}});
  };
}"""


def warehouse_flow(page, connect, base, login, admin, student, tab):
    def button(name):
        return page.get_by_role("button", name=name, exact=True)

    def choose(name):
        tab(page, name)

    def get(path):
        return page.request.get(base + "/api/admin/" + path)

    def missing(fault, start):
        before = page.evaluate("window.sent.length")
        page.evaluate("s=>window.fault=s", fault)
        start.dblclick()
        job = page.locator(".wh-job:visible")
        expect(job.locator("progress")).to_have_attribute("value", "1")
        expect(job.get_by_role("alert")).to_contain_text("Chưa xác định")
        if fault == "error":
            expect(job.get_by_role("alert")).to_contain_text("Lỗi máy chủ")
        expect(job.locator(".success")).to_have_count(0)
        expect(job).to_have_attribute("data-state", "unknown")
        expect(job.get_by_role("progressbar")).to_have_attribute("max", "2")
        expect(job.get_by_role("progressbar")).to_have_accessible_name(re.compile("Tiến độ"))
        expect(job.locator(".button.primary")).to_have_text("Cập nhật trạng thái")
        assert page.evaluate("window.sent.length") == before + 1

    page.set_viewport_size({"width": 1440, "height": 900})
    page.emulate_media(reduced_motion="reduce", color_scheme="light")
    login(page, admin)
    expect(page.locator(".admin-console")).to_be_visible()
    page.evaluate("localStorage.setItem('similarity.theme','system')")
    page.goto(base + "/quan-ly-kho")
    rows = page.locator(".wh-list .wh-row")
    expect(rows.first).to_be_visible()
    page.emulate_media(color_scheme="dark")
    expect(page.locator("html")).to_have_attribute("data-theme", "dark")
    assert page.locator(".warehouse").evaluate("e=>e.getAnimations({subtree:true}).every(a=>a.effect.getTiming().duration<=1)")
    active = page.get_by_role("tab", name="Danh mục / Chi tiết")
    active.focus()
    page.keyboard.press("ArrowLeft")
    expect(page.get_by_role("tab", name="Tổng quan")).to_be_focused()
    page.keyboard.press("ArrowRight")
    expect(active).to_be_focused()
    held = []
    docs = get("references?limit=10").json()
    one, two = [r["ma_tai_lieu"] for r in docs[:2]]
    page.route(f"**/admin/references/{one}", lambda r: held.append(r), times=1)
    with page.expect_request(f"**/admin/references/{one}"):
        rows.first.click()
    rows.nth(1).click()
    title = page.locator(".wh-pane h2")
    expect(title).to_have_text(docs[1]["tieu_de"])
    held.pop().fulfill(json=get(f"references/{one}").json())
    expect(title).to_have_text(docs[1]["tieu_de"])
    page.route(f"**/admin/references/{one}", lambda r: r.abort(), times=1)
    rows.first.click()
    button("Thử lại").click()
    expect(title).to_have_text(docs[0]["tieu_de"])
    page.locator(".wh-back").click()
    page.get_by_label("Tìm kiếm tài liệu").fill("không-có-mã-này")
    expect(page.get_by_text("Không tìm thấy tài liệu phù hợp.")).to_be_visible()
    button("Xóa bộ lọc").click()
    page.set_viewport_size({"width": 320, "height": 568})
    rows.nth(3).click()
    expect(title).to_be_visible()
    assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
    page.locator(".wh-back").click()
    expect(rows.nth(3)).to_be_focused()
    page.set_viewport_size({"width": 1440, "height": 900})
    choose("Lịch sử phiên bản")
    page.get_by_label("Từ ngày").fill("2026-05-20")
    page.get_by_label("Đến ngày").fill("2026-05-19")
    expect(page.get_by_role("alert")).to_contain_text("Ngày kết thúc")
    page.get_by_label("Đến ngày").fill("2026-05-20")
    expect(page.get_by_role("alert")).to_have_count(0)
    button("Xóa bộ lọc").click()
    choose("Thêm tài liệu")
    page.locator("[name=title]").fill("Bản nháp riêng")
    page.locator(".theme-toggle").click()
    choose("Nhập nhiều tệp")
    check = button("Kiểm tra danh sách tệp")
    file_limits(page, check)
    upload = page.locator(".wh-drop:visible input")
    files = [dict(name=f"file{i}.txt", mimeType="text/plain", buffer=f"Thử lỗi riêng {i}".encode()) for i in range(2)]
    upload.set_input_files(files)
    check.click()
    commit = button("Nhập 2 tệp hợp lệ")
    expect(commit).to_be_enabled()
    expect(page.locator('.wh-steps [aria-current=step]')).to_contain_text("Kiểm tra")
    expect(page.locator('.wh-steps li').last).to_have_attribute('data-complete', 'false')
    page.locator(".check-field:visible input").check()
    page.locator(".check-field:visible input").uncheck()
    expect(commit).to_have_count(0)
    check.click()
    expect(commit).to_be_enabled()
    upload.set_input_files(files[:1])
    expect(commit).to_have_count(0)
    page.route("**/admin/reference-import/preview", lambda route: route.fulfill(json=[]), times=1)
    check.click()
    expect(page.get_by_role("alert")).to_contain_text("không khớp")
    expect(commit).to_have_count(0)
    expect(upload).to_be_enabled()
    upload.focus()
    expect(upload).to_be_focused()
    with page.expect_file_chooser() as chooser:
        upload.press("Enter")
    chooser.value.set_files(files)
    page.evaluate(CONTROL)
    for fault in ("error", "disconnect", "missing"):
        upload.set_input_files(files)
        check.click()
        missing(fault, commit)
        button("Chọn lô mới").click()
    choose("Thêm một tài liệu")
    expect(page.locator("[name=title]")).to_have_value("Bản nháp riêng")
    choose("Đồng bộ embedding")
    expect(page.get_by_text("Không có đoạn chờ đồng bộ.")).to_be_visible()
    pending = [dict(ma_doan=i, ma_tai_lieu=1, tieu_de="Ví dụ", thu_tu_doan=i, noi_dung_chuan_hoa="thử") for i in (15, 23)]
    page.route("**/admin/embeddings/pending", lambda r: r.fulfill(json=pending))
    button("Làm mới kho").click()
    start = button("Đồng bộ 2 đoạn")
    expect(start).to_be_visible()
    for fault in ("error", "disconnect", "missing"):
        missing(fault, start)
    # A different worker resolves #15 after the interruption, before the next click.
    pending.pop(0)
    page.evaluate("window.fault=null")
    start.click()
    choose("Tổng quan")
    choose("Đồng bộ embedding")
    expect(page.locator(".wh-job:visible .success")).to_contain_text("1 thành công")
    assert page.evaluate("window.sent") == [[], [], [], [15, 23], [15, 23], [15, 23], [23]]
    page.unroute("**/admin/embeddings/pending")
    page.goto(base + "/quan-tri")  # discard the isolated stream double
    with closing(connect()) as connection, connection:
        ids = [row[0] for row in connection.execute(
            """SELECT d.ma_doan FROM doan_tham_chieu d JOIN phien_ban_tai_lieu v USING(ma_phien_ban_tai_lieu)
               JOIN tai_lieu_tham_chieu t USING(ma_tai_lieu) WHERE t.dang_hoat_dong=1
               AND v.so_phien_ban=(SELECT MAX(so_phien_ban) FROM phien_ban_tai_lieu WHERE ma_tai_lieu=t.ma_tai_lieu)
               ORDER BY d.ma_doan DESC LIMIT 3""").fetchall()]
        connection.execute("DELETE FROM vector_nhung WHERE ma_doan=ANY(%s)", (ids,))
    page.reload()
    actual = []
    page.on("request", lambda r: actual.append(r.post_data_json["segment_ids"]) if "/embeddings/sync?" in r.url else None)
    page.get_by_role("link", name="Mở đồng bộ").click()
    expect(button("Đồng bộ 3 đoạn")).to_be_visible()
    assert not actual
    button("Đồng bộ 3 đoạn").dblclick()
    expect(page.locator(".wh-job .success")).to_contain_text("3 thành công", timeout=90_000)
    assert actual == [sorted(ids)]
    expect(page.get_by_text("Không có đoạn chờ đồng bộ.")).to_be_visible()
    # Two real model errors. A concurrent operator resolves one after the report.
    bad = sorted(ids)[:2]
    with closing(connect()) as connection, connection:
        original = connection.execute(
            "SELECT ma_doan,noi_dung_chuan_hoa FROM doan_tham_chieu WHERE ma_doan=ANY(%s)", (bad,)
        ).fetchall()
        connection.execute("DELETE FROM vector_nhung WHERE ma_doan=ANY(%s)", (ids,))
        connection.execute("UPDATE doan_tham_chieu SET noi_dung_chuan_hoa='' WHERE ma_doan=ANY(%s)", (bad,))
    button("Làm mới kho").click()
    button("Đồng bộ 3 đoạn").click()
    expect(button("Thử lại 2 đoạn bị lỗi")).to_be_visible(timeout=90_000)
    expect(page.locator(".wh-job:visible")).to_have_attribute("data-state", "partial")
    with closing(connect()) as connection, connection:
        for sid, text in original:
            connection.execute("UPDATE doan_tham_chieu SET noi_dung_chuan_hoa=%s WHERE ma_doan=%s", (text, sid))
    worker = page.request.post(base + "/api/admin/embeddings/sync", data={"segment_ids": bad[1:]})
    assert worker.json()[0]["status"] == "Đã đồng bộ"
    button("Thử lại 2 đoạn bị lỗi").dblclick()
    expect(page.locator(".wh-job .success")).to_contain_text("1 thành công", timeout=90_000)
    expect(page.get_by_text("Không có đoạn chờ đồng bộ.")).to_be_visible()
    assert actual == [sorted(ids), sorted(ids), bad[:1]], actual
    print("Warehouse sync requests", actual, flush=True)
    page.get_by_role("link", name="Tổng quan quản trị").click()
    expect(page.locator(".work-queue")).to_contain_text("Đã đủ embedding")
    page.get_by_role("link", name="Quản lý kho").click()
    expect(active).to_have_attribute("aria-selected", "true")
    choose("Thêm tài liệu")
    page.locator("[name=title]").fill("Không lưu qua phiên")
    button("Đăng xuất").click()
    login(page, student)
    expect(page.get_by_label("Văn bản kiểm tra nhanh")).to_be_visible()
    for path in ("references", "reference-versions", "embeddings/pending"):
        assert get(path).status == 403
    page.goto(base + "/quan-ly-kho")
    expect(page).to_have_url(base + "/trang-chu")
    button("Tài khoản").click()
    button("Đăng xuất").click()
    login(page, admin)
    page.get_by_role("link", name="Quản lý kho").click()
    choose("Thêm tài liệu")
    expect(page.locator("[name=title]")).to_have_value("")
    page.context.clear_cookies()
    button("Làm mới kho").click()
    expect(page).to_have_url(base + "/dang-nhap")
    expect(page.locator(".warehouse")).to_have_count(0)
