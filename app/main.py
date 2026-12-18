from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from app.core.config import settings
from app.api.routes import auth, games, family, profiles, scores, health, care, plans
from fastapi.staticfiles import StaticFiles
import os

os.makedirs("/app/uploads", exist_ok=True)

app = FastAPI(
    title=settings.APP_NAME,
    description="API de jogos cognitivos para idosos",
    version="1.0.0",
    # A documentação mostra todas as rotas da API: só fica aberta em desenvolvimento.
    docs_url="/docs" if settings.is_development else None,
    redoc_url="/redoc" if settings.is_development else None,
    openapi_url="/openapi.json" if settings.is_development else None,
)

app.mount("/uploads", StaticFiles(directory="/app/uploads"), name="uploads")

@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    # O navegador não "adivinha" o tipo dos arquivos, e a API não abre dentro de outros sites.
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    if not settings.is_development:
        response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
    return response


app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Rotas
app.include_router(auth.router, prefix="/api")
app.include_router(games.router, prefix="/api")
app.include_router(family.router, prefix="/api")
app.include_router(profiles.router, prefix="/api")
app.include_router(scores.router, prefix="/api")
app.include_router(health.router, prefix="/api")
app.include_router(care.router, prefix="/api")
app.include_router(plans.router, prefix="/api")


@app.get("/")
def root():
    # Quem abre o endereço da API no navegador vê que ela está no ar (as rotas ficam em /api).
    info = {"app": settings.APP_NAME, "status": "ok", "api": "/api"}
    if settings.is_development:
        info["docs"] = "/docs"
    return info


@app.get("/healthcheck")
def healthcheck():
    return {"status": "ok", "app": settings.APP_NAME}