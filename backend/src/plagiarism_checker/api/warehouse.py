import json
from datetime import date
from typing import Literal

import anyio
from fastapi import APIRouter, Form, HTTPException, Query, UploadFile
from fastapi.responses import StreamingResponse

from plagiarism_checker.services import reference_service as refs
from plagiarism_checker.services.resources import invalidate_resources
from . import schemas as s
from .auth import AdminId
from .uploads import BATCH_TOO_LARGE, read_batch

router = APIRouter(prefix="/admin", tags=["Kho tham chiếu"])


@router.get("/references/overview", response_model=s.WarehouseOverview)
def overview(uid: AdminId):
    return refs.get_warehouse_overview(uid)


@router.get("/references", response_model=list[s.DocumentRow])
def documents(uid: AdminId, search: str = "", status: Literal["all", "active", "inactive"] = "all",
              source_filter: s.ReferenceSource = "all", limit: int = Query(100, ge=1, le=500),
              offset: int = Query(0, ge=0)):
    return refs.list_reference_documents(uid, status, search, limit, offset, source_filter)


@router.get("/references/{document_id}", response_model=s.DocumentDetail)
def document(document_id: int, uid: AdminId):
    result = refs.get_reference_document_detail(document_id, uid)
    if result is None:
        raise HTTPException(404, "Không tìm thấy tài liệu.")
    return result


@router.post("/references", status_code=201, response_model=s.CreatedDocument)
def create(body: s.NewDocument, uid: AdminId):
    result = refs.add_reference_document(acting_user_id=uid, **body.model_dump())
    invalidate_resources()
    return result


@router.post("/references/{document_id}/versions", status_code=201, response_model=s.VersionId)
def version(document_id: int, body: s.DocumentVersion, uid: AdminId):
    result = refs.create_reference_version(document_id, acting_user_id=uid, **body.model_dump())
    invalidate_resources()
    return result


@router.patch("/references/{document_id}/status", status_code=204)
def activation(document_id: int, body: s.Activation, uid: AdminId):
    refs.set_document_active_status(document_id, int(body.active), uid)
    invalidate_resources()


@router.get("/reference-versions", response_model=list[s.VersionRow])
def versions(uid: AdminId, source: s.ReferenceSource = "all", creator: str = "",
             start_date: date | None = None, end_date: date | None = None,
             limit: int = Query(100, ge=1, le=500), offset: int = Query(0, ge=0)):
    return refs.list_warehouse_versions(uid, source, creator, start_date, end_date, limit=limit, offset=offset)


def prepare(files, uid):
    for index, file in enumerate(files):
        try:
            s.validate_stored_text(file.filename)
        except ValueError as error:
            raise HTTPException(422, [{"loc": ["body", "files", index, "filename"],
                                       "msg": str(error)}]) from error
    return refs.prepare_reference_import(read_batch(files), uid)


@router.post("/reference-import/preview", response_model=list[s.ImportPreview], responses=BATCH_TOO_LARGE)
def preview(files: list[UploadFile], uid: AdminId):
    return prepare(files, uid)


def run_batch(operation, stream):
    """Forward existing service callbacks as optional newline-delimited JSON."""
    def run(progress=None):
        try:
            return operation(progress)
        finally:
            invalidate_resources()

    if not stream:
        return run()

    async def events():
        send, receive = anyio.create_memory_object_stream(1)

        def publish(event):
            anyio.from_thread.run(send.send, event)

        def worker():
            try:
                rows = run(lambda done, total: publish({"done": done, "total": total}))
                publish({"results": rows})
            except (anyio.BrokenResourceError, anyio.ClosedResourceError):
                pass
            except Exception:
                publish({"error": "Không thể hoàn tất thao tác."})
            finally:
                anyio.from_thread.run(send.aclose)

        async with anyio.create_task_group() as group:
            group.start_soon(anyio.to_thread.run_sync, worker)
            async with receive:
                async for event in receive:
                    yield json.dumps(event, ensure_ascii=False) + "\n"

    return StreamingResponse(events(), media_type="application/x-ndjson")


STREAM_RESPONSE = {200: {"content": {"application/x-ndjson": {}}}}


@router.post("/reference-import/commit", response_model=list[s.ImportRow],
             responses={**STREAM_RESPONSE, **BATCH_TOO_LARGE})
def commit(files: list[UploadFile], uid: AdminId, active: bool = Form(True), stream: bool = False):
    entries = prepare(files, uid)
    return run_batch(lambda progress: refs.import_reference_batch(entries, uid, active=active,
                                                                   progress=progress), stream)


@router.get("/embeddings/pending", response_model=list[s.PendingSegment])
def pending(uid: AdminId):
    return refs.list_pending_embeddings(uid)


@router.post("/embeddings/sync", response_model=list[s.SyncRow], responses=STREAM_RESPONSE)
def sync(body: s.SyncSelection, uid: AdminId, stream: bool = False):
    return run_batch(lambda progress: refs.sync_pending_embeddings(uid, body.segment_ids,
                                                                   progress=progress), stream)
