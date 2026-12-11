from typing import Annotated

from fastapi import APIRouter, Cookie, Depends, HTTPException, Response
from fastapi.security import APIKeyCookie

from plagiarism_checker.core import browser_sessions
from plagiarism_checker.core.config import auth_settings
from plagiarism_checker.repositories import user_repository
from plagiarism_checker.services import user_service
from . import schemas as s

router = APIRouter(tags=["Tài khoản"])
COOKIE = "text_similarity_session"
REFRESH_COOKIE = "text_similarity_refresh"
REFRESH_PATH = "/api/auth"
session_cookie = APIKeyCookie(name=COOKIE, auto_error=False)
refresh_cookie = APIKeyCookie(name=REFRESH_COOKIE, scheme_name="RefreshCookie", auto_error=False)
Token = Annotated[str | None, Depends(session_cookie)]
RefreshToken = Annotated[str | None, Depends(refresh_cookie)]
OptionalSessionCookie = Annotated[str | None, Cookie(alias=COOKIE)]
OptionalRefreshCookie = Annotated[str | None, Cookie(alias=REFRESH_COOKIE)]
UNAUTHENTICATED = {401: {"description": "Thông tin đăng nhập hoặc phiên không hợp lệ."}}


def account_or_none(token: str | None):
    user_id = browser_sessions.get_session_user(token) if token else None
    user = user_repository.get_user_by_id(user_id) if user_id is not None else None
    if user and user["trang_thai"] == "active":
        return s.PublicAccount.model_validate(user)
    if user_id is not None:
        browser_sessions.revoke_session(token)
    return None


def require_account(token: Token):
    account = account_or_none(token)
    if account is None:
        raise HTTPException(401, "Cần đăng nhập.")
    return account


Account = Annotated[s.PublicAccount, Depends(require_account)]


def standard_user(account: Account):
    if account.vai_tro != "user":
        raise HTTPException(403, "Tài khoản quản trị không được sử dụng chức năng kiểm tra cá nhân.")
    return account.ma_nguoi_dung


def administrator(account: Account):
    if account.vai_tro != "admin":
        raise HTTPException(403, "Cần tài khoản quản trị viên.")
    return account.ma_nguoi_dung


UserId = Annotated[int, Depends(standard_user)]
AdminId = Annotated[int, Depends(administrator)]


def clear_cookies(response: Response):
    options = auth_settings().cookie_options()
    response.delete_cookie(COOKIE, path="/", **options)
    response.delete_cookie(REFRESH_COOKIE, path=REFRESH_PATH, **options)


@router.post("/auth/register", status_code=201, response_model=s.AccountId,
             responses={403: {"description": "Cần đăng xuất trước khi đăng ký."}})
def register(body: s.Registration, token: OptionalSessionCookie = None):
    if account_or_none(token) is not None:
        raise HTTPException(403, "Đăng xuất trước khi đăng ký tài khoản.")
    uid = user_service.register(**body.model_dump(), acting_user_id=None)
    return {"ma_nguoi_dung": uid}


@router.post("/auth/login", response_model=s.PublicAccount, responses=UNAUTHENTICATED)
def login(body: s.Login, response: Response, token: OptionalSessionCookie = None,
          refresh: OptionalRefreshCookie = None):
    user, error = user_service.login(body.username, body.password)
    if user is None:
        raise HTTPException(401, error)
    settings = auth_settings()
    browser_sessions.revoke_session(token, refresh)
    access_token, refresh_token = browser_sessions.issue_session(user["ma_nguoi_dung"], settings)
    options = settings.cookie_options()
    response.set_cookie(COOKIE, access_token, max_age=settings.access_seconds, path="/", **options)
    response.set_cookie(REFRESH_COOKIE, refresh_token, max_age=settings.refresh_seconds, path=REFRESH_PATH, **options)
    return user


@router.post("/auth/refresh", status_code=204, responses=UNAUTHENTICATED)
def renew_session(response: Response, refresh: RefreshToken):
    user_id = browser_sessions.get_refresh_user(refresh) if refresh else None
    user = user_repository.get_user_by_id(user_id) if user_id is not None else None
    if not user or user["trang_thai"] != "active":
        browser_sessions.revoke_session(None, refresh)
        raise HTTPException(401, "Phiên đăng nhập đã hết hạn.")
    settings = auth_settings()
    access = browser_sessions.refresh_access(refresh, settings)
    if access is None:
        raise HTTPException(401, "Phiên đăng nhập đã hết hạn.")
    token, max_age = access
    response.set_cookie(COOKIE, token, max_age=max_age, path="/", **settings.cookie_options())


@router.post("/auth/logout", status_code=204)
def logout(response: Response, token: OptionalSessionCookie = None, refresh: OptionalRefreshCookie = None):
    browser_sessions.revoke_session(token, refresh)
    clear_cookies(response)


@router.get("/me", response_model=s.PublicAccount, responses=UNAUTHENTICATED)
def me(account: Account):
    return account


@router.patch("/me", response_model=s.PublicAccount)
def profile(body: s.Profile, account: Account):
    return user_service.update_profile(account.ma_nguoi_dung, **body.model_dump())


@router.post("/me/password", status_code=204)
def password(body: s.Password, account: Account, response: Response):
    user_service.change_password(account.ma_nguoi_dung, **body.model_dump())
    clear_cookies(response)
