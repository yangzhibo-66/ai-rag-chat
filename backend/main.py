import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import inspect, text

import database
import models
from routers import chat, documents, user, admin

models.Base.metadata.create_all(bind=database.engine)


def _ensure_documents_schema() -> None:
    inspector = inspect(database.engine)
    tables = set(inspector.get_table_names())
    if "documents" not in tables:
        return

    columns = {column["name"] for column in inspector.get_columns("documents")}
    with database.engine.begin() as conn:
        if "content_type" not in columns:
            conn.execute(text("ALTER TABLE documents ADD COLUMN content_type VARCHAR(20) DEFAULT 'text'"))
        if "extra_metadata" not in columns:
            conn.execute(text("ALTER TABLE documents ADD COLUMN extra_metadata TEXT"))
        if "category_id" not in columns:
            conn.execute(text("ALTER TABLE documents ADD COLUMN category_id INTEGER"))
        if "file_hash" not in columns:
            conn.execute(text("ALTER TABLE documents ADD COLUMN file_hash VARCHAR(64)"))
        conn.execute(text("CREATE INDEX IF NOT EXISTS ix_documents_category_id ON documents (category_id)"))
        conn.execute(text("CREATE INDEX IF NOT EXISTS ix_documents_file_hash ON documents (file_hash)"))


def _ensure_categories_schema() -> None:
    models.DocumentCategory.__table__.create(bind=database.engine, checkfirst=True)


def _ensure_ai_config_schema() -> None:
    columns = {column["name"] for column in inspect(database.engine).get_columns("user_ai_configs")}
    with database.engine.begin() as conn:
        for name, kind in (
            ("embedding_model", "VARCHAR(200)"),
            ("embedding_base_url", "VARCHAR(500)"),
            ("embedding_api_key", "VARCHAR(500)"),
            ("embedding_dimension", "INTEGER"),
        ):
            if name not in columns:
                conn.execute(text(f"ALTER TABLE user_ai_configs ADD COLUMN {name} {kind}"))


_ensure_documents_schema()
_ensure_categories_schema()
_ensure_ai_config_schema()

app = FastAPI(title="AI Knowledge Base API", version="1.0.0")

app_env = os.getenv("APP_ENV", "dev").strip().lower()

if app_env in ("prod", "production"):
    raw_origins = os.getenv("CORS_ALLOW_ORIGINS", "")
    allowed_origins = [origin.strip() for origin in raw_origins.split(",") if origin.strip()]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=allowed_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "Accept", "X-Requested-With"],
        expose_headers=["*"],
        max_age=3600,
    )
else:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "http://localhost:4173",
            "http://127.0.0.1:4173",
        ],
        allow_origin_regex=r"https?://(localhost|127\.0\.0\.1)(:\d+)?",
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["*"],
        max_age=3600,
    )

app.include_router(user.router, prefix="/api")
app.include_router(documents.router, prefix="/api")
app.include_router(chat.router, prefix="/api")
app.include_router(admin.router, prefix="/api")


@app.get("/health")
def health():
    return {"status": "ok"}
