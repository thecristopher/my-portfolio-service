import os
import time

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from data import (
    case_studies_data,
    projects_data,
    navbar_data,
    about_me_data,
    contact_info_data,
)

import github
from models import Project, CaseStudy, NavBarItem, AboutMe, ContactInfo, GitHubRepo


# Railway sets these on every deploy, so the interactive docs only show up locally
IS_PRODUCTION = any(name in os.environ for name in ("RAILWAY_ENVIRONMENT_ID", "RAILWAY_ENVIRONMENT"))

app = FastAPI(
    title="Cristopher's portfolio API",
    description="Everything cristophercervantes.com says about me, served as JSON.",
    version="1.0.0",
    docs_url=None if IS_PRODUCTION else "/docs",
    redoc_url=None if IS_PRODUCTION else "/redoc",
    openapi_url=None if IS_PRODUCTION else "/openapi.json",
)

origins = [
    "http://localhost:5173",  # Local development
    "https://cristophercervantes.com",  # Production URL
    "https://www.cristophercervantes.com",
]

# the site only ever reads from the API and never sends cookies across origins
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_methods=["GET"],
    expose_headers=["Retry-After"],
)

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Strict-Transport-Security": "max-age=31536000; includeSubDomains",
    # nothing here is a page, so a response should never load or run anything
    "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
}

RATE_LIMIT_REQUESTS = 60
RATE_LIMIT_WINDOW_SECONDS = 60
MAX_TRACKED_CLIENTS = 10_000
PUBLIC_METADATA = {"/navbar", "/about", "/contact", "/projects", "/case-studies"}
_hits = {}


def client_ip(request):
    # Railway's proxy appends the real address last, anything before it came from the client and can be forged
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[-1].strip()
    return request.client.host if request.client else "unknown"


def is_rate_limited(ip, now):
    if ip not in _hits and len(_hits) >= MAX_TRACKED_CLIENTS:
        for stale_ip in [key for key, (start, _) in _hits.items() if now - start >= RATE_LIMIT_WINDOW_SECONDS]:
            del _hits[stale_ip]
        # Bound memory without letting spoofed/new addresses evict active rate limits.
        if len(_hits) >= MAX_TRACKED_CLIENTS:
            return True

    window_start, count = _hits.get(ip, (now, 0))
    if now - window_start >= RATE_LIMIT_WINDOW_SECONDS:
        window_start, count = now, 0
    _hits[ip] = (window_start, count + 1)
    return count + 1 > RATE_LIMIT_REQUESTS


@app.middleware("http")
async def harden_responses(request: Request, call_next):
    if is_rate_limited(client_ip(request), time.monotonic()):
        response = JSONResponse(
            {"detail": "Too many requests, take a breather."},
            status_code=429,
            headers={"Retry-After": str(RATE_LIMIT_WINDOW_SECONDS)},
        )
        # This middleware short-circuits before the inner CORS middleware.
        origin = request.headers.get("origin")
        response.headers["Vary"] = "Origin"
        if origin in origins:
            response.headers["Access-Control-Allow-Origin"] = origin
            response.headers["Access-Control-Expose-Headers"] = "Retry-After"
    else:
        response = await call_next(request)

    if request.method == "GET" and response.status_code == 200:
        if request.url.path in PUBLIC_METADATA:
            response.headers["Cache-Control"] = "public, max-age=300, stale-while-revalidate=60"
            response.headers.add_vary_header("Origin")
        elif request.url.path == "/github/repos":
            response.headers["Cache-Control"] = "public, max-age=60, stale-while-revalidate=60"
            response.headers.add_vary_header("Origin")
    elif response.status_code >= 400:
        response.headers["Cache-Control"] = "no-store"

    for header, value in SECURITY_HEADERS.items():
        # the local docs pages pull Swagger and ReDoc from a CDN, which this policy would block
        if header == "Content-Security-Policy" and request.url.path in ("/docs", "/redoc"):
            continue
        response.headers.setdefault(header, value)
    return response


@app.get("/")
def read_root():
    return {"message": "It's alive. The good stuff starts at /about."}


@app.get("/navbar", response_model=list[NavBarItem])
def get_navbar():
    """
    The sections, in the order the page shows them.
    """
    return navbar_data


@app.get("/about", response_model=AboutMe)
def get_about():
    """
    Who I am, where I am and what I'm good at.
    """
    return about_me_data


@app.get("/contact", response_model=ContactInfo)
def get_contact():
    """
    Where to reach me.
    """
    return contact_info_data


@app.get("/projects", response_model=list[Project])
def get_projects():
    """
    Every place I've worked, newest first.
    """
    return projects_data


@app.get("/case-studies", response_model=list[CaseStudy])
def get_case_studies():
    """
    The work I'd walk you through, newest first.
    """
    return case_studies_data



@app.get("/github/repos", response_model=list[GitHubRepo])
def get_github_repos():
    """
    My public repos, each one pitched by its own README.
    """
    try:
        return github.get_repos()
    except OSError:
        raise HTTPException(status_code=502, detail="GitHub isn't answering right now.")

