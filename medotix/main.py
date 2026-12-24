"""The HTML shell is public. All operational fragments require a verified bearer token."""

import json
from collections import deque
from os import environ
from pathlib import Path
from threading import Lock
from time import monotonic

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from firebase_admin.exceptions import FirebaseError
from google.api_core.exceptions import GoogleAPIError
from jinja2 import Environment, FileSystemLoader, select_autoescape
from starlette.middleware.trustedhost import TrustedHostMiddleware

from medotix.components import queue, supplies
from medotix.domain import Member, Role
from medotix.firebase import LOCAL, WEB, identify
from medotix.locations import FACILITIES, routes
from medotix.network import diagram
from medotix.operations import operations
from medotix.presentation import readable, workspace
from medotix.repository import Network
from medotix.simulation import export_csv
from medotix.workflow import Command, Conflict, Forbidden, require

BASE = Path(__file__).parent
templates = Environment(
    loader=FileSystemLoader(BASE / "templates"), autoescape=select_autoescape()
)
templates.filters["when"] = readable
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
hosts = ["127.0.0.1", "localhost", "testserver"] if LOCAL else [environ["PUBLIC_HOST"]]
app.add_middleware(TrustedHostMiddleware, allowed_hosts=hosts)
app.mount("/static", StaticFiles(directory=BASE / "static"), name="static")
recent: deque[float] = deque()
guard = Lock()


@app.middleware("http")
async def protect(request: Request, call_next):
    if request.method == "POST":
        length = request.headers.get("content-length", "")
        if (
            not length.isdecimal()
            or len(length) > 5
            or int(length) > 8192
            or "transfer-encoding" in request.headers
        ):
            return PlainTextResponse("Request too large.", 413)
        with guard:
            while recent and monotonic() - recent[0] > 60:
                recent.popleft()
            if len(recent) >= 90:
                return PlainTextResponse("Please try again in one minute.", 429)
            recent.append(monotonic())
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = (
        "origin" if request.url.path == "/" else "no-referrer"
    )
    response.headers["Cache-Control"] = (
        "private, no-store"
        if not request.url.path.startswith("/static")
        else "public, max-age=3600"
    )
    connect = (
        "http://127.0.0.1:9099"
        if LOCAL
        else "https://identitytoolkit.googleapis.com https://securetoken.googleapis.com"
    )
    response.headers["Content-Security-Policy"] = (
        f"default-src 'self'; img-src 'self' https://tile.openstreetmap.org; connect-src 'self' {connect}; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
    )
    if not LOCAL:
        response.headers["Strict-Transport-Security"] = "max-age=31536000"
    return response


@app.exception_handler(Conflict)
def conflict(req, exc):
    return PlainTextResponse(str(exc), 409)


@app.exception_handler(Forbidden)
def denied(req, exc):
    return PlainTextResponse("Permission denied for this workspace.", 403)


@app.exception_handler(RequestValidationError)
def invalid(req, exc):
    return PlainTextResponse("Check all fields, dates and limits.", 422)


@app.exception_handler(GoogleAPIError)
@app.exception_handler(FirebaseError)
def disconnected(req, exc):
    return PlainTextResponse("Firebase is unavailable. Please retry.", 503)


def current(request: Request) -> Member:
    bearer = request.headers.get("authorization", "")
    if not bearer.startswith("Bearer "):
        raise HTTPException(401, "Sign in to continue.")
    try:
        uid = identify(bearer[7:])
    except (FirebaseError, ValueError, KeyError):
        raise HTTPException(401, "Session expired. Sign in again.") from None
    return Network().profile(uid)


@app.get("/", response_class=HTMLResponse)
def landing():
    results = BASE.parent / "docs/results/standard.json"
    report = json.loads(results.read_text()) if results.exists() else {}
    return templates.get_template("home.html").render(
        local=LOCAL, benchmark=report, diagram=diagram(), facilities=FACILITIES
    )


@app.get("/config")
def config():
    return {"web": WEB, "local": LOCAL}


@app.get("/roads/{origin}/{destination}")
def road(origin: str, destination: str):
    data = routes()
    line = data["lines"].get(origin, {}).get(destination)
    if not line:
        raise HTTPException(404)
    return {"km": data["km"][origin][destination], "line": line}


@app.get("/health")
def health():
    return {"service": "MedotiX", "mode": "emulator" if LOCAL else "hosted"}


@app.get("/workspace", response_class=HTMLResponse)
def view(
    section: str = "overview",
    query: str = Query("", max_length=50),
    status: str = Query("", max_length=20),
    page: int = Query(1, ge=1, le=20),
    days: int = Query(7, ge=1, le=7),
    member: Member = Depends(current),
):
    net = Network()
    data = workspace(net.read(), member, section, query, status, page, days)
    if section == "activity":
        data["history"] = net.history(member)
    if section == "orders":
        data["supply_panel"] = supplies(data)
    if section in ("overview", "requests"):
        data["request_panel"] = queue(data)
    if member.role != Role.patient and section in (
        "overview",
        "requests",
        "forecast",
        "capacity",
        "inventory",
    ):
        data["operations_panel"] = operations(data)
    return templates.get_template("workspace.html").render(**data)


@app.post("/command")
def command(cmd: Command, member: Member = Depends(current)):
    Network().commit(member, cmd)
    return {"saved": True}


@app.get("/results/{format}")
def download(format: str, member: Member = Depends(current)):
    require(member.role == Role.admin)
    run = Network().read().experiment
    if not run or format not in ("csv", "json"):
        raise HTTPException(404)
    headers = {"Content-Disposition": f"attachment; filename=medotix.{format}"}
    if format == "csv":
        return PlainTextResponse(
            export_csv(run), media_type="text/csv", headers=headers
        )
    return JSONResponse(run, headers=headers)
