from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from config import settings
from routers import health, meta, relatorios

app = FastAPI(title="Observatório do Turismo de SRS")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router)
app.include_router(meta.router, prefix="/api/v1")
app.include_router(relatorios.router, prefix="/api/v1")
