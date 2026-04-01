from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import inspect, text

from app.api.routes import router
from app.core import config
from app.core.db import Base, engine
from app.models import db_models  # noqa: F401


app = FastAPI(
    title="Module 1 Patentability API",
    version="0.1.0",
    description="无 RAG MVP: 专利检索与可专利性分析模块",
)

allow_origins = [
    origin.strip()
    for origin in config.CORS_ALLOW_ORIGINS.split(",")
    if origin.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allow_origins if config.BACKEND_ENV != "development" else allow_origins,
    allow_origin_regex=r"https?://(localhost|127\.0\.0\.1|\d+\.\d+\.\d+\.\d+)(:\d+)?",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router, prefix="/api")


@app.on_event("startup")
def on_startup() -> None:
    Base.metadata.create_all(bind=engine)
    with engine.begin() as connection:
        inspector = inspect(connection)
        columns = {column["name"] for column in inspector.get_columns("source_documents")}
        if "document_role" not in columns:
            connection.execute(
                text("ALTER TABLE source_documents ADD COLUMN document_role VARCHAR(32) DEFAULT 'source'")
            )


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
