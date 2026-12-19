from contextlib import asynccontextmanager

from fastapi import APIRouter, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.v1 import (
    analytics,
    auth,
    collections,
    conversations,
    documents,
    evaluations,
    knowledge_graph,
    notifications,
    search,
    users,
    workspaces,
)
from app.core.config import settings
from app.db.session import close_db, init_db


@asynccontextmanager
async def lifespan(_app: FastAPI):
    await init_db()
    yield
    await close_db()


app = FastAPI(
    title="EvidenceOS API",
    description="AI-powered research and knowledge intelligence platform — Turn documents into connected knowledge.",
    version=settings.APP_VERSION,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return response


api_v1 = APIRouter(prefix=settings.API_PREFIX)
api_v1.include_router(auth.router)
api_v1.include_router(users.router)
api_v1.include_router(workspaces.router)
api_v1.include_router(documents.router)
api_v1.include_router(collections.router)
api_v1.include_router(search.router)
api_v1.include_router(conversations.router)
api_v1.include_router(knowledge_graph.router)
api_v1.include_router(analytics.router)
api_v1.include_router(evaluations.router)
api_v1.include_router(notifications.router)

app.include_router(api_v1)


@app.get("/health", tags=["System"])
async def health_check():
    return {
        "status": "healthy",
        "service": "evidenceos-api",
        "version": settings.APP_VERSION,
        "embedding_provider": settings.EMBEDDING_PROVIDER,
        "llm_provider": settings.LLM_PROVIDER,
    }


@app.exception_handler(Exception)
async def unhandled_exception_handler(_request: Request, exc: Exception):
    if settings.DEBUG:
        return JSONResponse(status_code=500, content={"detail": str(exc)})
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})
