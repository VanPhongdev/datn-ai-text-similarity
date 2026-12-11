from typing import Literal

from fastapi import APIRouter, Query

from plagiarism_checker.core.browser_sessions import revoke_user_sessions
from plagiarism_checker.core.config import EXPERIMENT_RESULTS_DIR
from plagiarism_checker.repositories import user_repository as users
from plagiarism_checker.services.reporting import load_evaluation_table
from . import schemas as s
from .auth import AdminId

router = APIRouter(prefix="/admin", tags=["Quản trị"])


@router.get("/overview", response_model=s.AdminOverview)
def overview(uid: AdminId):
    return users.get_admin_system_stats()


@router.get("/users", response_model=list[s.AdminAccount])
def accounts(uid: AdminId, search: str = "", role_filter: Literal["all", "admin", "user"] = "all",
             status_filter: Literal["all", "active", "disabled"] = "all"):
    return users.list_users_with_stats(search, role_filter, status_filter)


@router.patch("/users/{user_id}/status", status_code=204)
def status(user_id: int, body: s.StatusChange, uid: AdminId):
    users.set_user_status(user_id, body.status, uid)
    if body.status == "disabled":
        revoke_user_sessions(user_id)


@router.patch("/users/{user_id}/role", status_code=204)
def role(user_id: int, body: s.RoleChange, uid: AdminId):
    users.set_user_role(user_id, body.role, uid)


@router.get("/checks", response_model=list[s.AdminCheck])
def recent(uid: AdminId, search_query: str = "", status_filter: s.CheckStatus = "all",
           source_filter: s.SourceFilter = "all", limit: int = Query(200, ge=1, le=200)):
    return users.list_recent_checks_admin(limit, search_query, status_filter, source_filter)


@router.get("/evaluation-results", response_model=s.EvaluationResults)
def evaluation(uid: AdminId):
    results = {}
    for name in s.EvaluationResults.model_fields:
        path = EXPERIMENT_RESULTS_DIR / (name + ".csv")
        frame = load_evaluation_table(path)
        results[name] = None if frame is None else frame.astype(object).where(frame.notna(), None).to_dict("records")
    return results
