from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from config import settings
from body_limits import BodyLimits
from routers import admin, auth, dashboard, health, indicadores, meta, relatorios, series

app = FastAPI(title="Observatório do Turismo de SRS")

app.add_middleware(BodyLimits)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_origin_regex=settings.cors_origin_regex,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["Retry-After"],
)

app.include_router(health.router)
app.include_router(indicadores.router, prefix="/api/v1")
app.include_router(series.router, prefix="/api/v1")
app.include_router(dashboard.router, prefix="/api/v1")
app.include_router(meta.router, prefix="/api/v1")
app.include_router(relatorios.router, prefix="/api/v1")
app.include_router(auth.router, prefix="/api/v1/admin")
app.include_router(admin.router, prefix="/api/v1/admin")
