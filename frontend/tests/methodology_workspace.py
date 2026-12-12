"""Cross-check React against the original experiment tables. Never write to the CSVs."""
import csv
from math import isclose
from pathlib import Path

from playwright.sync_api import expect

METRICS = ("accuracy", "precision", "recall", "f1_score")
NAMES = ("Accuracy", "Precision", "Recall", "F1-score")
TABS = ("Quy trình & công thức", "Khảo sát ngưỡng", "Kết quả thực nghiệm")
URL = "/api/admin/evaluation-results"


def read_source():
    data = {}
    root = Path(__file__).resolve().parents[2] / "experiments/results"
    for name in ("threshold_results", "independent_test_results", "viepaws_results"):
        with (root / (name + ".csv")).open(encoding="utf-8-sig") as f:
            data[name] = [
                {k: v if k in ("dataset", "model") else float(v) if v else None for k, v in row.items()}
                for row in csv.DictReader(f)
            ]
    return data


def percent(x):
    return "—" if x is None else f"{x*100:.2f}%".replace(".", ",")


def dec(x, digits=4):
    return "—" if x is None else f"{x:.{digits}f}".replace(".", ",")


def verify_table(locator, rows):
    cells = locator.locator("tbody tr").evaluate_all("""trs=>trs.map(tr=>Object.fromEntries(
        [...tr.cells].map(c=>[c.dataset.field,c.innerText])))""")
    assert len(cells) == len(rows)
    for actual, row in zip(cells, rows):
        assert set(actual) == set(row) - {"dataset"}
        for field, text in actual.items():
            value = row[field]
            if field in METRICS or field == "dev_f1_at_selected_threshold":
                expected = percent(value)
            elif field in ("threshold", "lexical_weight"):
                expected = dec(value, 2 if field == "lexical_weight" else 4)
            elif field == "model":
                expected = value
            else:
                expected = f"{int(value):,}".replace(",", ".")
            assert text == expected, (field, text, expected)
    return cells


def verify_chart(page, data, tab):
    """Return numeric and rendered evidence only. No session identifiers or page text."""
    survey = data["threshold_results"]
    chart = page.locator(".sci-plot")
    tab(page, TABS[1])
    expect(chart.locator("svg")).to_be_visible()
    geometry = chart.evaluate("""el=>{
        const svg=el.querySelector('svg'), box=svg.getBoundingClientRect();
        return {width:box.width,height:box.height,points:[...svg.querySelectorAll('[data-index]')].map(g=>{
            const r=g.firstElementChild.getBoundingClientRect();
            return {metric:g.parentNode.dataset.series,index:+g.dataset.index,
                x:r.x+r.width/2-box.x,y:r.y+r.height/2-box.y}
        })};
    }""")
    assert len(geometry["points"]) == 4 * len(survey)
    lo, hi = survey[0]["threshold"], survey[-1]["threshold"]
    for point in geometry["points"]:
        r = survey[point["index"]]
        x = 44 + (geometry["width"] - 68) * (r["threshold"] - lo) / (hi - lo)
        y = 14 + (geometry["height"] - 48) * (1 - r[point["metric"]])
        assert abs(point["x"] - x) < .1 and abs(point["y"] - y) < .1, point
    tips = []
    page.mouse.move(0, 0)
    chart.focus()
    for i, row in enumerate(survey):
        chart.press("ArrowRight" if i else "Home")
        tip = chart.get_by_role("tooltip")
        expect(tip).to_contain_text(dec(row["threshold"]))
        values = [percent(row[key]) for key in METRICS]
        expect(tip.locator("[data-metric]")).to_have_text(values)
        expect(page.locator(".sci-values [data-metric]")).to_have_text(values)
        tips.append(tip.inner_text())
    chart.press("Escape")
    expect(page.get_by_role("tooltip")).to_have_count(0)
    evidence = {"survey": geometry, "thresholdTooltips": tips,
                "thresholdTable": verify_table(page.locator(".sci-data"), survey)}
    tab(page, TABS[2])
    vie = data["viepaws_results"]
    vie_section = page.locator(".sci-vie")
    metadata = {"test_pairs", "dev_f1_at_selected_threshold", "tn", "fp", "fn", "tp"}
    main = verify_table(vie_section.locator(".sci-data").first,
                        [{k: v for k, v in r.items() if k not in metadata} for r in vie])
    vie_section.locator("summary").press("Enter")
    details = verify_table(vie_section.locator("details .sci-data"),
                           [{k: v for k, v in r.items() if k in metadata or k == "model"} for r in vie])
    evidence["vieTable"] = [{**left, **right} for left, right in zip(main, details)]
    for i, row in enumerate(vie):
        page.get_by_label("Phương pháp đối chiếu").select_option(str(i))
        expect(page.locator(".sci-matrix b")).to_have_text([str(row[k]) for k in ("tn", "fp", "fn", "tp")])
        expect(page.locator(".sci-matrix [role=status]")).to_contain_text("Khớp số cặp")
    vie_section.locator("summary").press("Space")
    evidence["independentTable"] = verify_table(page.locator(".sci-independent"), data["independent_test_results"])
    assert len(vie) == 4 and vie[0]["test_pairs"] == 1096
    assert dec(vie[0]["recall"]) == "0,9487" and dec(vie[0]["f1_score"]) == "0,6706"
    assert vie[-1]["lexical_weight"] == 0
    bars = page.locator(".sci-bar button")
    evidence["bars"] = {}
    for i, metric in enumerate(METRICS):
        page.locator(".sci-controls button").nth(i).click()
        page.wait_for_timeout(400)
        expect(bars.locator("b")).to_have_text([percent(row[metric]) for row in vie])
        records = []
        for j, row in enumerate(vie):
            button = bars.nth(j)
            button.focus()
            tip = page.get_by_role("tooltip")
            expect(tip).to_contain_text(row["model"])
            expect(tip).to_contain_text(NAMES[i] + " " + percent(row[metric]))
            expect(tip).to_contain_text(dec(row["threshold"]))
            if row["lexical_weight"] is not None:
                expect(tip).to_contain_text("α " + dec(row["lexical_weight"], 2))
            ratio = button.locator(".sci-track").evaluate(
                "t=>t.firstElementChild.getBoundingClientRect().width/t.getBoundingClientRect().width")
            assert isclose(ratio, row[metric], abs_tol=.0002)
            records.append(dict(model=row["model"], ratio=ratio, label=button.locator("b").inner_text(), tooltip=tip.inner_text()))
        evidence["bars"][metric] = records
    expect(page.get_by_text("Đồng hạng cao nhất", exact=True)).to_have_count(2)
    return evidence


def methodology_flow(page, base, login, admin, student, tab):
    path = base + "/phuong-phap-danh-gia"
    endpoint = "**" + URL

    def choose(i):
        tab(page, TABS[i])

    def button(name):
        return page.get_by_role("button", name=name, exact=True)

    def controlled(response):
        page.route(endpoint, lambda route: route.fulfill(json=response), times=1)
        with page.expect_response(endpoint):
            page.goto(path)

    page.set_viewport_size({"width": 1440, "height": 900})
    login(page, student)
    expect(page.get_by_label("Văn bản kiểm tra nhanh")).to_be_visible()
    assert page.request.get(base + URL).status == 403
    page.goto(path)
    expect(page).to_have_url(base + "/trang-chu")
    button("Tài khoản").click()
    button("Đăng xuất").click()
    login(page, admin)
    expect(page.locator(".admin-console")).to_be_visible()
    page.emulate_media(reduced_motion="reduce", color_scheme="light")
    page.get_by_role("link", name="Hồ sơ quản trị", exact=True).first.click()
    page.get_by_role("radio", name="Theo hệ thống").press("Space")
    expect(page.locator("html")).to_have_attribute("data-preference", "system")
    requests = []
    page.on("request", lambda r: requests.append(r.url) if "/api/admin/" in r.url else None)
    with page.expect_response(endpoint) as loaded:
        page.get_by_role("link", name="Phương pháp và đánh giá").click()
    data = loaded.value.json()
    assert data == read_source()
    page.get_by_role("tab", name=TABS[0]).press("ArrowRight")
    expect(page.get_by_role("tab", name=TABS[1])).to_be_focused()
    chart = page.locator(".sci-plot")
    expect(chart.locator("svg")).to_be_visible()
    for key in ("End", "Home", "ArrowRight", "End"):
        chart.press(key)
    expect(chart).to_have_attribute("aria-valuenow", "0.5")
    chart.press("ArrowLeft")
    expect(chart).to_have_attribute("aria-valuenow", "0.45")
    chart.press("Escape")
    legend = page.locator(".sci-legend button")
    for i in range(3):
        legend.nth(i).press("Space")
    legend.nth(3).press("Enter")
    expect(chart.locator("[data-series]")).to_have_count(1)
    button("Hiện tất cả").click()
    before = chart.bounding_box()["width"]
    button("Thu gọn điều hướng").click()
    page.wait_for_timeout(500)
    assert chart.bounding_box()["width"] > before
    page.locator("button[title*='rộng điều hướng']").first.click()
    page.wait_for_timeout(400)
    verify_chart(page, data, tab)
    for i in [0, 2, 3, 0, 1]:
        page.locator(".sci-controls button").nth(i).click()
    expect(page.locator(".sci-bar b").first).to_have_text("51,85%")
    assert page.locator(".science").evaluate("e=>e.getAnimations({subtree:true}).every(a=>a.effect.getTiming().duration<=1)")
    page.emulate_media(color_scheme="dark")
    expect(page.locator("html")).to_have_attribute("data-theme", "dark")
    page.locator(".theme-toggle").click()
    expect(page.locator(".sci-bar b").first).to_have_text("51,85%")
    for width, height in ((1440, 900), (1024, 768), (768, 1024), (390, 844), (320, 568)):
        page.set_viewport_size(dict(width=width, height=height))
        for _ in range(2):
            page.locator(".theme-toggle").click()
            for i in range(3):
                choose(i)
                page.wait_for_timeout(90)
                assert page.evaluate("""()=>document.documentElement.scrollWidth===innerWidth &&
                  [...document.querySelectorAll('.science .sci-equation,.science button,.sci-values b')].every(e=>
                    e.getBoundingClientRect().right<=innerWidth+1 && e.scrollWidth<=e.clientWidth+1)"""), (width, i)
                if i == 1:
                    assert chart.evaluate("""e=>[...e.querySelectorAll('.sci-tick')].map(n=>n.getBoundingClientRect())
                        .every((box,i,a)=>box.right<=innerWidth && (!i||box.left>a[i-1].right))""")
                    chart.click(position=dict(x=44, y=90))
                    expect(chart).to_have_attribute("aria-valuenow", "0.1")
    assert requests == [base + URL], requests
    page.set_viewport_size(dict(width=1440, height=900))
    for absent in (("threshold_results",), ("viepaws_results",), ("independent_test_results",),
                   ("threshold_results", "viepaws_results"), tuple(data)):
        controlled({**data, **{key: None for key in absent}})
        choose(1)
        expect(chart).to_have_count(int("threshold_results" not in absent))
        choose(2)
        for name, selector in (("viepaws_results", ".sci-vie"), ("independent_test_results", ".sci-independent")):
            expect(page.locator(selector + " > .sci-data table")).to_have_count(int(name not in absent))
    controlled({key: [] for key in data})
    choose(2)
    expect(page.locator("table")).to_have_count(0)
    raw = data["viepaws_results"][0]
    special = {**raw, "model": "Tên dài " + "x"*160, "lexical_weight": "0", "f1_score": "0", "threshold": 0,
               "accuracy": None, "precision": " ", "recall": "bad"}
    threshold = data["threshold_results"][0]
    controlled({"threshold_results": [{**threshold, "threshold": "0.9"}, {**threshold, "threshold": 0},
                                      {**threshold, "threshold": .2, "f1_score": None}, {"threshold": "abc"},
                                      {**threshold, "model": "Nhóm phụ", "threshold": 0}],
                "viepaws_results": [special, None]})
    choose(1)
    expect(chart.locator("[data-index]")).to_have_count(11)
    assert chart.locator('[data-series=f1_score] path').get_attribute("d").count("M") == 2
    chart.press("Home")
    chart.press("ArrowRight")
    expect(chart).to_have_attribute("aria-valuenow", "0.2")
    expect(page.locator(".sci-values [data-metric=f1_score]")).to_have_text("—")
    assert chart.evaluate("""e=>{const svg=e.querySelector("svg");
        return Math.abs(+svg.querySelectorAll("[data-series=recall] polygon")[1].points[0].x -
        (44+(svg.clientWidth-68)*2/9))<.1}""")
    page.locator(".science select").select_option(index=1)
    expect(chart.locator("[data-index]")).to_have_count(4)
    choose(2)
    expect(page.locator(".sci-bar button")).to_have_count(1)
    expect(page.locator(".sci-bar b")).to_have_text("0,00%")
    assert page.locator(".sci-track span").bounding_box()["width"] == 0
    expect(page.locator(".sci-vie td[data-field=lexical_weight]")).to_have_text("0,00")
    expect(page.locator(".sci-vie td[data-field=threshold]")).to_have_text("0,0000")
    for key in METRICS[:3]:
        expect(page.locator(f".sci-vie td[data-field={key}]")).to_have_text("—")
        expect(page.locator(f".sci-vie td[data-field={key}]")).to_have_accessible_name("Không có dữ liệu")
    assert not any(bad in page.locator(".science").inner_text() for bad in ("Infinity", "undefined", "NaN"))
    page.set_viewport_size(dict(width=320, height=568))
    assert page.evaluate("document.documentElement.scrollWidth===innerWidth")
    controlled({**data, "viepaws_results": [{**raw, "f1_score": .75001}, {**raw, "f1_score": .75002}]})
    choose(2)
    expect(page.get_by_text("Cao nhất", exact=True)).to_have_count(1)
    expect(page.get_by_text("Đồng hạng cao nhất", exact=True)).to_have_count(0)
    for override, notice in (({"tn": None}, "Chưa đủ"), ({"tp": 0}, "khác số cặp")):
        controlled({**data, "viepaws_results": [{**raw, **override}]})
        choose(2)
        page.locator(".sci-extra summary").click()
        expect(page.locator(".sci-matrix")).to_have_count(0)
        expect(page.locator(".sci-extra")).to_contain_text(notice)
    held = []
    page.route(endpoint, lambda route: held.append(route), times=1)
    with page.expect_request(endpoint):
        page.goto(path)
    expect(page.locator(".sci-flow")).to_be_visible()
    choose(2)
    expect(page.locator(".loading")).to_be_visible()
    held.pop().abort()
    expect(page.get_by_role("alert")).to_be_visible()
    choose(0)
    expect(page.locator(".sci-equation").first).to_be_visible()
    choose(2)
    count = len(requests)
    button("Thử lại").click()
    expect(page.locator(".sci-bar")).to_have_count(4)
    assert len(requests) == count + 1
    page.context.clear_cookies()
    page.goto(path)
    expect(page).to_have_url(base + "/dang-nhap")
    expect(page.locator(".science")).to_have_count(0)
