"""HTTP integration with PostgreSQL and the pinned model."""

import csv
import json
from io import StringIO

import pytest
from fastapi.testclient import TestClient

from plagiarism_checker.db import database
from plagiarism_checker.services import dataset_loader, history_service, reporting, resources, user_service
from plagiarism_checker.api.main import app
from plagiarism_checker.api.auth import COOKIE, REFRESH_COOKIE
from plagiarism_checker.api import schemas, uploads
from plagiarism_checker.core import browser_sessions
from plagiarism_checker.services.check_service import run_plagiarism_check


@pytest.fixture
def clients(monkeypatch, backend_database):
    dataset = dataset_loader.load_dataset()[:2]
    monkeypatch.setattr(resources, "load_dataset", lambda: dataset)
    with TestClient(app, base_url="https://testserver") as user:
        admin = TestClient(app, base_url="https://testserver")
        user_service.create_initial_admin_account("admin", "admin@example.org", "Admin",
                                                  "admin-pass", "admin-pass")
        try:
            yield user, admin, dataset
        finally:
            admin.close()


def register(client, username="student"):
    response = client.post("/api/auth/register", json={
        "username": username, "email": username + "@example.org", "display_name": username,
        "password": "test-pass", "confirmation": "test-pass",
    })
    assert response.status_code == 201, response.text
    return response.json()["ma_nguoi_dung"]


def login(client, username="student", password="test-pass"):
    response = client.post("/api/auth/login", json={"username": username, "password": password})
    assert response.status_code == 200, response.text
    assert "mat_khau_bam" not in response.json()
    return response.json()["ma_nguoi_dung"]


def test_startup_requires_postgresql_dsn(monkeypatch):
    monkeypatch.delenv("PLAGIARISM_POSTGRES_DSN", raising=False)
    with pytest.raises(RuntimeError, match="PLAGIARISM_POSTGRES_DSN"):
        with TestClient(app):
            pass


def test_refresh_follows_env_and_logout_revokes_it(clients, monkeypatch):
    user, _, _ = clients
    monkeypatch.setenv("PLAGIARISM_ACCESS_TOKEN_EXPIRE_MINUTES", "1")
    monkeypatch.setenv("PLAGIARISM_REFRESH_TOKEN_EXPIRE_DAYS", "2")
    monkeypatch.setenv("PLAGIARISM_COOKIE_SAMESITE", "strict")
    now = 100.0
    monkeypatch.setattr(browser_sessions, "monotonic", lambda: now)
    register(user)
    response = user.post("/api/auth/login", json={"username": "student", "password": "test-pass"})
    assert response.status_code == 200
    access_header, refresh_header = response.headers.get_list("set-cookie")
    assert "Max-Age=60" in access_header and "SameSite=strict" in access_header
    assert "Max-Age=172800" in refresh_header and "Path=/api/auth" in refresh_header
    assert "HttpOnly" in refresh_header and "Secure" in refresh_header
    previous_access = user.cookies[COOKIE]
    refresh = user.cookies[REFRESH_COOKIE]
    now += 60
    assert user.get("/api/me").status_code == 401
    assert user.post("/api/auth/refresh").status_code == 204
    assert user.cookies[COOKIE] != previous_access
    assert user.get("/api/me").status_code == 200
    now += 60
    assert user.post("/api/auth/logout").status_code == 204
    user.cookies.set(REFRESH_COOKIE, refresh)
    assert user.post("/api/auth/refresh").status_code == 401


def test_accounts_admin_and_contract(clients):
    user, admin, _ = clients
    assert user.get("/docs").status_code == 200
    paths = user.get("/openapi.json").json()["paths"]
    assert paths["/api/checks"]["post"]["requestBody"]
    for route in ("login", "logout", "register"):
        assert not paths[f"/api/auth/{route}"]["post"].get("security")
    assert paths["/api/auth/refresh"]["post"]["security"] == [{"RefreshCookie": []}]
    assert "401" in paths["/api/auth/refresh"]["post"]["responses"]
    preflight = user.options("/api/me", headers={"Origin": "http://localhost:5173",
                                                "Access-Control-Request-Method": "PATCH"})
    assert preflight.headers["access-control-allow-credentials"] == "true"
    assert user.post("/api/auth/logout", headers={"Origin": "https://other.example"}).status_code == 403
    assert user.get("/api/me").status_code == 401
    assert user.post("/api/auth/login", json={"username": "missing", "password": "bad"}).status_code == 401
    uid = register(user)
    assert login(user) == uid
    assert user.get("/api/me").json()["ma_nguoi_dung"] == uid
    assert user.get("/api/admin/users").status_code == 403
    assert user.patch("/api/me", json={"display_name": "Sinh viên", "email": ""}).json()["email"] is None
    invalid = user.patch("/api/me", json={"display_name": "An\x00Binh", "email": ""})
    assert invalid.status_code == 422
    assert invalid.json()["detail"][0]["loc"] == ["body", "display_name"]
    aid = login(admin, "admin", "admin-pass")
    assert admin.get("/api/checks").status_code == 403
    assert admin.get("/api/admin/overview").json()["total_users"] == 2
    assert admin.get("/api/admin/users", params={"search": "student"}).json()[0]["ma_nguoi_dung"] == uid
    assert admin.get("/api/admin/checks").json() == []
    assert len(admin.get("/api/admin/evaluation-results").json()["viepaws_results"]) == 4
    assert admin.patch(f"/api/admin/users/{aid}/status", json={"status": "disabled"}).status_code == 409
    assert admin.patch(f"/api/admin/users/{uid}/role", json={"role": "admin"}).status_code == 204
    assert user.get("/api/checks").status_code == 403
    assert admin.patch(f"/api/admin/users/{uid}/role", json={"role": "user"}).status_code == 204
    assert admin.patch(f"/api/admin/users/{uid}/status", json={"status": "disabled"}).status_code == 204
    assert user.get("/api/me").status_code == 401
    assert admin.patch(f"/api/admin/users/{uid}/status", json={"status": "active"}).status_code == 204
    login(user)
    assert user.post("/api/me/password", json={"old_password": "test-pass", "new_password": "new-password",
                                               "confirmation": "new-password"}).status_code == 204
    assert user.get("/api/me").status_code == 401
    login(user, password="new-password")
    assert user.post("/api/auth/logout").status_code == 204
    assert user.get("/api/me").status_code == 401


def test_history_pagination_overview_and_unpaginated_export(clients):
    user, other, _ = clients
    uid = register(user)
    other_id = register(other, "other")
    login(user)
    with database.managed_connection() as connection:
        connection.execute(
            """INSERT INTO lan_kiem_tra (ma_nguoi_dung, loai_nguon_dau_vao, van_ban_goc_dau_vao,
                    hash_kho_tham_chieu, so_phien_ban_kho, trang_thai, diem_tong_the)
               SELECT %s, 'paste', 'paginate', 'hash', 1, 'success', (n %% 3) * 30
               FROM generate_series(1, 203) AS n""", (uid,),
        )
        connection.execute(
            """INSERT INTO lan_kiem_tra (ma_nguoi_dung, loai_nguon_dau_vao, van_ban_goc_dau_vao,
                    hash_kho_tham_chieu, so_phien_ban_kho)
               VALUES (%s, 'paste', 'paginate', 'hash', 1)""", (other_id,),
        )

    first = user.get("/api/checks", params={"limit": 2}).json()
    last = user.get("/api/checks", params={"limit": 12, "offset": 200}).json()
    assert len(first) == 2 and len(last) == 3
    assert first[0]["ma_lan_kiem_tra"] > last[0]["ma_lan_kiem_tra"]
    assert first[0]["overall_level"] == "high"
    overview = user.get("/api/checks/overview", params={"include_trend": True}).json()
    assert overview["count"] == len(overview["trend"]) == 203
    assert overview["average"] == pytest.approx(sum(n % 3 * 30 for n in range(1, 204)) / 203)
    assert user.get("/api/checks/overview", params={"search_query": "absent"}).json()["count"] == 0
    export = user.get("/api/checks/export.csv", params={"search_query": "paginate", "limit": 1, "offset": 200})
    assert len(list(csv.DictReader(StringIO(export.content.decode("utf-8-sig"))))) == 203


def test_upload_limits_precede_document_processing(clients, monkeypatch):
    user, admin, _ = clients
    register(user)
    login(user)
    login(admin, "admin", "admin-pass")
    monkeypatch.setattr(uploads, "MAX_FILE_BYTES", 8)
    monkeypatch.setattr(uploads, "MAX_BATCH_BYTES", 10)
    monkeypatch.setattr(uploads, "MAX_BATCH_FILES", 2)
    oversized = {"file": ("input.txt", b"123456789")}
    assert user.post("/api/files/preview", files=oversized).status_code == 413
    assert user.post("/api/checks", files=oversized).status_code == 413
    files = [("files", ("a.txt", b"123456")), ("files", ("b.txt", b"654321"))]
    assert admin.post("/api/admin/reference-import/preview", files=files).status_code == 413
    assert admin.post("/api/admin/reference-import/commit", files=files, params={"stream": True}).status_code == 413
    assert admin.post("/api/admin/reference-import/preview",
                      files=files + [("files", ("c.txt", b"c"))]).status_code == 413


def test_checks_match_pipeline_and_exports(clients):
    user, other, dataset = clients
    uid = register(user)
    login(user)
    register(other, "other")
    login(other, "other")
    sample = dataset[0]["input_text"] + " Mẹ tôi đang nấu ăn."
    uploaded = {"file": ("input.txt", sample.encode(), "text/plain")}
    assert user.post("/api/files/preview", files=uploaded).json()["text"] == sample
    assert user.post("/api/files/preview", files={"file": ("bad.docx", b"bad")}).status_code == 422
    assert user.post("/api/checks", data={"text": "   "}).status_code == 422
    invalid = user.post("/api/checks", files={"text": (None, sample + "\x00")})
    assert invalid.status_code == 422
    assert invalid.json()["detail"][0]["loc"] == ["body", "text"]
    for mode in ("paste", "upload"):
        args = {"data": {"text": sample}} if mode == "paste" else {"files": uploaded}
        resp = user.post("/api/checks", **args)
        assert resp.status_code == 201, resp.text
        actual = resp.json()
        cid = actual["ma_lan_kiem_tra"]
        original = resources.build_resources(dataset)
        catalog = original["reference_catalog"]
        expected = run_plagiarism_check(sample, original["lexical_matcher"], original["semantic_matcher"],
                                        catalog, source_type=mode, file_name="input.txt" if mode == "upload" else None,
                                        top_k=min(5, len(catalog)), user_id=uid, persist=False)
        for key in ("config", "preprocessing", "input_segments", "top_references"):
            assert actual[key] == expected[key]
        assert actual["summary"]["overall_level"] == reporting.overall_level(expected["summary"]["diem_tong_the"])
        variable = {"ma_lan_kiem_tra", "ngay_tao", "ngay_hoan_thanh", "thoi_gian_xu_ly_ms", "overall_level"}
        assert {k: v for k, v in actual["summary"].items() if k not in variable} == {
            k: v for k, v in expected["summary"].items() if k not in variable}
        path = f"/api/checks/{cid}"
        saved = history_service.get_personal_check_detail(cid, uid, resources.get_history_metadata())
        assert user.get(path).json() == schemas.CheckResult.model_validate(saved).model_dump(exclude_unset=True)
        assert other.get(path).status_code == other.delete(path).status_code == 404
        assert user.get(path + "/report?format=html").text == reporting._build_html_report(saved)
        assert user.get(path + "/report?format=md").text == reporting._build_markdown_report(saved)
        csv_bytes = reporting.segment_table(saved["input_segments"]).to_csv(index=False).encode("utf-8-sig")
        assert user.get(path + "/report?format=csv").content == csv_bytes
        records = history_service.list_personal_check_history(uid)
        assert user.get("/api/checks").json() == [schemas.HistoryRow.model_validate(row).model_dump() for row in records]
        assert user.get("/api/checks/export.csv").content == reporting.history_csv(records)
        assert user.delete(path).status_code == 204
        assert user.get(path).status_code == 404


def test_warehouse_and_cache(clients):
    user, admin, dataset = clients
    login(admin, "admin", "admin-pass")
    base = "/api/admin"
    index = resources.get_resources()
    assert resources.get_resources() is index
    content = {"title": "Tài liệu", "content": "Một văn bản của kho."}
    response = admin.post(base + "/references", json=content)
    assert response.status_code == 201, response.text
    did = response.json()["ma_tai_lieu"]
    path = base + f"/references/{did}"
    assert len(resources.get_resources()["reference_catalog"]) == len(dataset) + 1
    assert admin.get(base + "/references/overview").json()["required"] == len(dataset) + 1
    assert admin.get(base + "/references", params={"search": "Tài liệu"}).json()[0]["ma_tai_lieu"] == did
    assert admin.post(path + "/versions", json={"content": "Phiên bản thứ hai."}).json()["so_phien_ban"] == 2
    assert len(admin.get(path).json()["versions"]) == 2
    assert admin.patch(path + "/status", json={"active": False}).status_code == 204
    assert len(resources.get_resources()["reference_catalog"]) == len(dataset)
    assert admin.patch(path + "/status", json={"active": True}).status_code == 204
    first_version_page = admin.get(base + "/reference-versions?source=manual&limit=1").json()
    second_version_page = admin.get(base + "/reference-versions?source=manual&limit=1&offset=1").json()
    assert [row["ma_tai_lieu"] for row in first_version_page + second_version_page] == [did, did]
    assert [row["so_phien_ban"] for row in first_version_page + second_version_page] == [2, 1]
    files = [("files", ("bulk.txt", "Nhập tài liệu mới.".encode())), ("files", ("bad.docx", b"bad"))]
    assert admin.post(base + "/reference-import/preview", files=files).json()[1]["content"] is None
    commit = admin.post(base + "/reference-import/commit?stream=true", files=files)
    events = [json.loads(line) for line in commit.text.splitlines()]
    assert events[0] == {"done": 1, "total": 2}
    assert events[-1]["results"][0]["status"] == "Đã nhập"
    assert admin.post(base + "/reference-import/commit", files=files).json()[0]["status"] == "Trùng nội dung"
    segment = admin.get(path).json()["current_segments"][0]["ma_doan"]
    with database.managed_connection() as conn:
        conn.execute("DELETE FROM vector_nhung WHERE ma_doan = %s", (segment,))
    assert admin.get(base + "/embeddings/pending").json()[0]["ma_doan"] == segment
    synced = admin.post(base + "/embeddings/sync", json={"segment_ids": [segment]})
    assert synced.json()[0]["status"] == "Đã đồng bộ"
    assert admin.get(base + "/embeddings/pending").json() == []
