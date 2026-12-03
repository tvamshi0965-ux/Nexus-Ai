from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from .config import settings
from .database.connection import init_db
from .routes.auth import router as auth_router
from .routes.chat import router
from .routes.conversations import router as conversations_router
from .routes.dashboard import router as dashboard_router
from .routes.document_chat import router as document_chat_router
from .routes.documents import router as documents_router
from .routes.notifications import router as notifications_router
from .routes.research import router as research_router
from .routes.search import router as search_router
from .routes.settings import router as settings_router
from .routes.users import router as users_router
from .services import research_agent
from .utils.error_handler import register_exception_handlers
from .utils.rate_limit import limiter


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    research_agent.resume_pending()
    yield


app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    debug=settings.debug,
    lifespan=lifespan,
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
register_exception_handlers(app)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_origin_regex=settings.cors_origin_regex or None,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router)
app.include_router(router)
app.include_router(conversations_router)
app.include_router(users_router)
app.include_router(documents_router)
app.include_router(document_chat_router)
app.include_router(settings_router)
app.include_router(notifications_router)
app.include_router(dashboard_router)
app.include_router(search_router)
app.include_router(research_router)


@app.get("/")
def root() -> dict:
    return {
        "service": settings.app_name,
        "status": "running",
        "docs": "/docs",
        "health": "/api/health",
    }
