from typing import Annotated, Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Response, UploadFile

from plagiarism_checker.services import history_service, reporting, resources
from plagiarism_checker.services.check_service import DEFAULT_TOP_K, run_plagiarism_check
from plagiarism_checker.nlp.file_parser import extract_text_from_uploaded_file
from . import schemas as s
from .auth import Account, UserId
from .uploads import FILE_TOO_LARGE, read_file

router = APIRouter(tags=["Kiểm tra và báo cáo"])


def extract(file: UploadFile):
    try:
        s.validate_stored_text(file.filename)
        return s.validate_stored_text(extract_text_from_uploaded_file(file.filename, read_file(file)))
    except ValueError as error:
        raise HTTPException(422, [{"loc": ["body", "file"], "msg": str(error)}]) from error


@router.post("/files/preview", response_model=s.FilePreview, responses=FILE_TOO_LARGE)
def preview(file: UploadFile, account: Account):
    return {"filename": file.filename, "text": extract(file)}


@router.post("/checks", response_model=s.CheckResult, response_model_exclude_unset=True, status_code=201,
             responses=FILE_TOO_LARGE)
def submit(uid: UserId, text: Annotated[str | None, Form()] = None,
           file: Annotated[UploadFile | None, File()] = None):
    if (text is None) == (file is None):
        raise HTTPException(422, "Chọn một văn bản hoặc một tệp.")
    content = extract(file) if file else text
    try:
        s.validate_stored_text(content)
    except ValueError as error:
        raise HTTPException(422, [{"loc": ["body", "text"], "msg": str(error)}]) from error
    if not content.strip():
        raise HTTPException(422, "Văn bản đầu vào đang trống.")
    index = resources.get_resources()
    catalog = index["reference_catalog"]
    if not catalog:
        raise HTTPException(409, "Kho văn bản tham chiếu hiện đang trống.")
    return run_plagiarism_check(
        content, index["lexical_matcher"], index["semantic_matcher"], catalog,
        source_type="upload" if file else "paste", file_name=file.filename if file else None,
        top_k=min(DEFAULT_TOP_K, len(catalog)), user_id=uid,
    )


def history_filters(search_query: str = "", source_type: s.SourceFilter = "all",
                    min_score: float = Query(0, ge=0, le=100), max_score: float = Query(100, ge=0, le=100)):
    if min_score > max_score:
        raise HTTPException(422, "Khoảng điểm không hợp lệ.")
    return dict(search_query=search_query, source_type=source_type,
                min_score=min_score, max_score=max_score)


HistoryFilters = Annotated[dict, Depends(history_filters)]


@router.get("/checks", response_model=list[s.HistoryRow])
def list_checks(uid: UserId, filters: HistoryFilters, limit: int = Query(200, ge=1, le=500),
                offset: int = Query(0, ge=0)):
    return history_service.list_personal_check_history(uid, limit=limit, offset=offset, **filters)


@router.get("/checks/overview", response_model=s.HistoryOverview)
def history_overview(uid: UserId, filters: HistoryFilters, include_trend: bool = False):
    return history_service.get_personal_check_overview(uid, include_trend=include_trend, **filters)


def attachment(data, name, mime):
    return Response(data, media_type=mime, headers={"Content-Disposition": f'attachment; filename="{name}"'})


@router.get("/checks/export.csv", response_class=Response, responses={200: {"content": {"text/csv": {}}}})
def export_history(uid: UserId, filters: HistoryFilters):
    records = history_service.list_personal_check_history(uid, limit=None, **filters)
    return attachment(reporting.history_csv(records), "lich_su_kiem_tra.csv", "text/csv")


def detail(check_id: int, uid: UserId):
    result = history_service.get_personal_check_detail(check_id, uid, resources.get_history_metadata())
    if result is None:
        raise HTTPException(404, "Không tìm thấy lượt kiểm tra.")
    return result


@router.get("/checks/{check_id}", response_model=s.CheckResult, response_model_exclude_unset=True)
def check_detail(result=Depends(detail)):
    return result


@router.delete("/checks/{check_id}", status_code=204)
def delete(check_id: int, uid: UserId):
    if not history_service.delete_personal_check_record(check_id, uid):
        raise HTTPException(404, "Không tìm thấy lượt kiểm tra.")


@router.get("/checks/{check_id}/report", response_class=Response,
            responses={200: {"content": {"text/csv": {}, "text/html": {}, "text/markdown": {}}}})
def report(check_id: int, format: Literal["md", "html", "csv"], result=Depends(detail)):
    if format == "csv":
        data = reporting.segment_table(result["input_segments"]).to_csv(index=False).encode("utf-8-sig")
        return attachment(data, f"chi_tiet_cau_{check_id}.csv", "text/csv")
    if format == "html":
        data = reporting._build_html_report(result)
        return attachment(data, f"bao_cao_kiem_tra_{check_id}.html", "text/html")
    return attachment(reporting._build_markdown_report(result), f"bao_cao_kiem_tra_{check_id}.md", "text/markdown")
