"""FastAPI app: registers every router. Owner: Person 1 (shared — add your router here, nothing else)."""

import mimetypes

from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.utils import get_openapi
from fastapi.responses import Response

import app.models  # noqa: F401  (loads every table so foreign keys resolve)
from app.ai import chat_agent, nl2sql, place_qa, planner, recognizer, sentiment
from app.ai.rag import router as knowledge_admin
from app.core import cache as public_cache
from app.core.audit import AuditWrites
from app.core.config import settings
from app.core.deps import require_role
from app.core.errors import CatchErrors
from app.core.health import router as health
from app.core.logs import RequestContext, setup_logging
from app.core.monitoring import setup_sentry
from app.core.storage import URL_PREFIX, public_file
from app.modules.accounts import router as accounts
from app.modules.admin_stats import router as admin_stats
from app.modules.ai_quality import router_admin as ai_quality_admin
from app.modules.audit_admin import router as audit_admin
from app.modules.bookings import router as bookings
from app.modules.bookings import router_admin as bookings_admin
from app.modules.bookings import router_portal as bookings_portal
from app.modules.catalog import router_admin as catalog_admin
from app.modules.chat import router as chat
from app.modules.companies import router_admin as companies_admin
from app.modules.companies import router_portal as companies_portal
from app.modules.companies import router_public as companies_public
from app.modules.files import router as files
from app.modules.hotels import router as hotels
from app.modules.hotels import router_admin as hotels_admin
from app.modules.jobs_admin import router as jobs_admin
from app.modules.landing import router_admin as landing_admin
from app.modules.landing import router_public as landing_public
from app.modules.offers import router_admin as offers_admin
from app.modules.offers import router_portal as offers_portal
from app.modules.offers import router_public as offers_public
from app.modules.payments import router as payments
from app.modules.payments import router_admin as payments_admin
from app.modules.places import router as places
from app.modules.places import router_admin as places_admin
from app.modules.sharing import router as sharing
from app.modules.trips import router as trips
from app.modules.trips import router_lookups as trips_lookups

API_PREFIX = "/api/v1"

# SEC-017: production doesn't hand out the route map (Swagger, ReDoc, the OpenAPI schema). The frontend's types
# are generated from a development server, so nothing else needs them there.
HIDE_DOCS = {"docs_url": None, "redoc_url": None, "openapi_url": None} if settings.deployed else {}

setup_logging()
setup_sentry()  # OBS-002: only with SENTRY_DSN

app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    description="Egyptora backend. Each endpoint's description says why it exists and what it unlocks next.",
    **HIDE_DOCS,
)

# Middleware order: the last one added runs first. From the outside in: RequestContext (request id, one log
# line), the public-cache clearing, CORS, AuditWrites (SEC-014), then CatchErrors right around the routes, so
# even a 500 carries the CORS headers and the request id (REL-002).
app.add_middleware(CatchErrors)
app.add_middleware(AuditWrites)  # SEC-014: a row for every admin/company write
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Request-ID"],
)

ROUTERS = [
    # Person 1
    accounts.router,
    companies_portal.router,
    companies_public.router,
    companies_admin.router,
    # Person 2
    trips_lookups.router,
    trips.router,
    # Person 3
    chat.router,
    sharing.router,
    admin_stats.router,
    catalog_admin.router,
    # Person 4
    places.router,
    places_admin.router,
    # Person 5 (hotels_admin and ai_quality before hotels, so /admin/... paths never clash)
    hotels_admin.router,
    ai_quality_admin.router,
    hotels.router,
    # Person 6
    offers_portal.router,
    offers_admin.router,
    offers_public.router,
    # Landing page (ready-made trips, offer of the week)
    landing_public.router,
    landing_admin.router,
    # Bookings and payments
    bookings.router,
    bookings_portal.router,
    bookings_admin.router,
    payments.router,
    payments_admin.router,
    # AI knowledge (retrieval index)
    knowledge_admin.router,
    # background jobs that failed for good (REL-004)
    jobs_admin.router,
    # who did what (SEC-014)
    audit_admin.router,
    # private files through signed links
    files.router,
]
for r in ROUTERS:
    app.include_router(r, prefix=API_PREFIX)
app.include_router(health)  # /health and /health/ready, outside /api/v1 for the load balancer (REL-001)


# Public uploads only (place photos), from the store (disk or S3, AWS-003). A folder that isn't public (company
# licences, scan photos) answers 404 here; private files go through /api/v1/files with a signed link (SEC-006).
@app.get(URL_PREFIX + "/{folder}/{rest:path}", include_in_schema=False)
def public_upload(folder: str, rest: str) -> Response:
    data = public_file(folder, rest)
    return Response(
        data,
        media_type=mimetypes.guess_type(rest)[0] or "application/octet-stream",
        headers={"Cache-Control": "public, max-age=86400", "X-Content-Type-Options": "nosniff"},
    )


# The AI pieces' own test routes, for the AI owners in Swagger. Admin-only: each call can spend model quota,
# and the NL-to-SQL one shows generated SQL. The app's features reach the AI through their own routes.
AI_TEST_ROUTERS = (sentiment, planner, chat_agent, recognizer, place_qa, nl2sql)
if settings.expose_ai_routes:
    for ai in AI_TEST_ROUTERS:
        app.include_router(ai.router, prefix=API_PREFIX, dependencies=[Depends(require_role("admin"))])


@app.middleware("http")
async def clear_public_cache_after_changes(request: Request, call_next):
    """PERF-001: an admin or company change (a new place, offer, ready-made trip...) shows on the public pages at
    once in this process; other workers catch up within PUBLIC_CACHE_SECONDS."""
    response = await call_next(request)
    if request.method not in ("GET", "HEAD", "OPTIONS") and response.status_code < 400:
        path = request.url.path
        if path.startswith((f"{API_PREFIX}/admin", f"{API_PREFIX}/company")):
            public_cache.clear()
    return response


# added last, so it runs first: the request id covers CORS answers and errors too (OBS-001)
app.add_middleware(RequestContext)


def _mark_files_as_binary(node) -> None:
    """FastAPI describes uploads as `contentMediaType: application/octet-stream` (OpenAPI 3.1), which Swagger UI
    shows as a text box. `format: binary` makes Swagger show a real "Choose file" button, including for lists."""
    if isinstance(node, dict):
        if node.get("type") == "string" and node.get("contentMediaType") == "application/octet-stream":
            node.pop("contentMediaType")
            node["format"] = "binary"
        for value in node.values():
            _mark_files_as_binary(value)
    elif isinstance(node, list):
        for value in node:
            _mark_files_as_binary(value)


def custom_openapi() -> dict:
    if app.openapi_schema is None:
        schema = get_openapi(title=app.title, version=app.version, description=app.description, routes=app.routes)
        _mark_files_as_binary(schema)
        app.openapi_schema = schema
    return app.openapi_schema


app.openapi = custom_openapi
