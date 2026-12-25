"""Backend account endpoints. Browser sessions and MCP use the same token table."""

from fastapi import APIRouter, HTTPException, Request, Response
from sqlalchemy.exc import IntegrityError

from twiggy_genie.accounts import (
    create_account,
    login,
    read_profile,
    resolve_session,
    token_digest,
)
from twiggy_genie.config import Settings
from twiggy_genie.database import Database
from twiggy_genie.models import AccessSession, Profile
from twiggy_genie.schemas import LoginInput, ProfileInput, ProfileOutput, SignupInput

COOKIE = "twiggy_session"


def account_router(settings: Settings, database: Database | None) -> APIRouter:
    router = APIRouter(prefix="/api")

    def db() -> Database:
        if database is None:
            raise HTTPException(503, detail="Database is not configured")
        return database

    def check_origin(request: Request, *, required: bool = False) -> None:
        origin = request.headers.get("origin")
        if (required or origin is not None) and origin != settings.public_base_url:
            raise HTTPException(403, detail="Request origin refused")

    def current(request: Request) -> tuple[str, str]:
        header = request.headers.get("authorization")
        cookie = False
        if header is not None:
            if not header.lower().startswith("bearer "):
                raise HTTPException(401, detail="Authentication required")
            token = header[7:]
        else:
            token = request.cookies.get(COOKIE, "")
            cookie = bool(token)
        record = resolve_session(db(), token)
        if record is None:
            raise HTTPException(401, detail="Authentication required")
        if cookie and request.method not in {"GET", "HEAD", "OPTIONS"}:
            check_origin(request, required=True)
        return record.user_id, token

    def set_cookie(response: Response, token: str) -> None:
        response.set_cookie(
            COOKIE, token, max_age=settings.session_ttl_seconds, httponly=True,
            secure=settings.public_base_url.startswith("https://"), samesite="lax", path="/",
        )
        response.headers["Cache-Control"] = "no-store"
        response.headers["CDN-Cache-Control"] = "no-store"

    @router.post("/eval/token", response_model=dict[str, str])
    def eval_token(profile: ProfileInput, request: Request, response: Response):
        check_origin(request)
        _, token = create_account(db(), profile, ttl=settings.session_ttl_seconds)
        response.headers["Cache-Control"] = "no-store"
        response.headers["CDN-Cache-Control"] = "no-store"
        return {"token": token}

    @router.post("/auth/signup", status_code=201)
    def signup(body: SignupInput, request: Request, response: Response) -> dict[str, str]:
        check_origin(request)
        try:
            user_id, token = create_account(
                db(), body.profile, email=body.email, password=body.password.get_secret_value(),
                ttl=settings.session_ttl_seconds,
            )
        except IntegrityError:
            raise HTTPException(409, detail="Account could not be created") from None
        set_cookie(response, token)
        return {"user_id": user_id}

    @router.post("/auth/login")
    def sign_in(body: LoginInput, request: Request, response: Response) -> dict[str, str]:
        check_origin(request)
        token = login(
            db(), body.email, body.password.get_secret_value(), settings.session_ttl_seconds,
        )
        if token is None:
            raise HTTPException(401, detail="Invalid email or password")
        set_cookie(response, token)
        record = resolve_session(db(), token)
        return {"user_id": record.user_id}

    @router.post("/auth/logout", status_code=204, response_class=Response)
    def logout(request: Request, response: Response) -> None:
        _, token = current(request)
        with db().transaction() as session:
            record = session.get(AccessSession, token_digest(token))
            record.revoked = True
        response.delete_cookie(
            COOKIE, path="/", secure=settings.public_base_url.startswith("https://"),
            httponly=True, samesite="lax",
        )
        response.headers["Cache-Control"] = "no-store"

    @router.get("/profile", response_model=ProfileOutput)
    def profile(request: Request, response: Response):
        user_id, _ = current(request)
        response.headers["Cache-Control"] = "no-store"
        response.headers["CDN-Cache-Control"] = "no-store"
        return read_profile(db(), user_id)

    @router.put("/profile", response_model=ProfileOutput)
    def update_profile(body: ProfileInput, request: Request, response: Response):
        user_id, _ = current(request)
        with db().transaction() as session:
            row = session.get(Profile, user_id, with_for_update=True)
            for key, value in body.database_values().items():
                setattr(row, key, value)
            row.version += 1
        response.headers["Cache-Control"] = "no-store"
        return read_profile(db(), user_id)

    return router
