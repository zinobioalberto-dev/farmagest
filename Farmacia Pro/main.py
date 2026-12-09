import logging
import time
from collections import defaultdict
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.config import settings
from app.database import async_session_maker, init_db
from app.routers import (
    audit,
    auth,
    categorias,
    clientes,
    encomendas,
    exames,
    fornecedores,
    health,
    inventarios,
    lotes,
    notificacoes,
    produtos,
    reports,
    users,
)
from app.services import seed_default_users

logging.basicConfig(
    level=logging.DEBUG if settings.DEBUG else logging.INFO,
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)
logger = logging.getLogger("farmacia")

if settings.SENTRY_DSN:
    try:
        import sentry_sdk  # type: ignore[import-not-found]
        sentry_sdk.init(dsn=settings.SENTRY_DSN, traces_sample_rate=0.1)
        logger.info("Sentry inicializado")
    except ImportError:
        logger.warning("sentry-sdk não instalado; Sentry desativado")

BASE_DIR = Path(__file__).resolve().parent
templates = Jinja2Templates(directory=str(BASE_DIR / "app" / "templates"))

# Simple in-memory per-IP rate limiter (requests per minute)
_RATE: dict[str, list[float]] = defaultdict(list)
_RATE_LIMIT = 120  # req/min per IP


def _rate_ok(ip: str) -> bool:
    now = time.time()
    window = [t for t in _RATE[ip] if now - t < 60]
    _RATE[ip] = window
    if len(window) >= _RATE_LIMIT:
        return False
    window.append(now)
    return True


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    async with async_session_maker() as session:
        await seed_default_users(session)
    logger.info("Farmacia Pro iniciada (debug=%s)", settings.DEBUG)
    yield


app = FastAPI(title=settings.APP_NAME, debug=settings.DEBUG, lifespan=lifespan)


@app.middleware("http")
async def _security_and_rate(request: Request, call_next):
    ip = request.client.host if request.client else "unknown"
    if not _rate_ok(ip):
        return JSONResponse({"detail": "Demasiadas requisições. Tente novamente."}, status_code=429)
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("Permissions-Policy", "camera=(self)")
    response.headers.setdefault("X-RateLimit-Limit", str(_RATE_LIMIT))
    return response


app.include_router(health.router)
app.include_router(auth.router)
app.include_router(users.router)
app.include_router(reports.router)
app.include_router(categorias.router)
app.include_router(produtos.router)
app.include_router(encomendas.router)
app.include_router(lotes.router)
app.include_router(inventarios.router)
app.include_router(notificacoes.router)
app.include_router(audit.router)
app.include_router(clientes.router)
app.include_router(fornecedores.router)
app.include_router(exames.router)

app.mount("/static", StaticFiles(directory=str(BASE_DIR / "app" / "static")), name="static")
app.mount("/uploads", StaticFiles(directory=str(BASE_DIR / "uploads")), name="uploads")


@app.get("/", response_class=HTMLResponse, include_in_schema=False)
async def index(request: Request):
    return templates.TemplateResponse(request, "simple_index.html", {"app_name": settings.APP_NAME})


@app.get("/manifest.json", include_in_schema=False)
async def manifest():
    return FileResponse("manifest.json")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("main:app", host="0.0.0.0", port=8001, reload=True)