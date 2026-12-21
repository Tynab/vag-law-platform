import ssl
from datetime import timedelta
from functools import lru_cache
from typing import Any, Literal

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = "VAG Knowledge Platform"
    # "production" disables the interactive API docs (/docs, /redoc, /openapi.json).
    environment: str = "development"
    # Echoes every SQL statement with its parameters; keep off outside local debugging.
    debug: bool = False
    log_level: str = "INFO"
    api_v1_prefix: str = "/api/v1"
    cors_origins: str = ""

    secret_key: str = Field(min_length=32)
    access_token_expire_minutes: int = 1440
    # Failed logins allowed per e-mail within the window before answering 429.
    login_max_failed_attempts: int = Field(default=10, ge=1)
    login_lockout_window_seconds: int = Field(default=900, ge=1)
    db_user: str
    db_pass: str
    postgres_database: str
    db_host: str
    db_port: int
    db_ssl_mode: Literal["disable", "prefer", "require", "verify-ca", "verify-full"] = "prefer"
    db_ssl_root_cert: str | None = None
    db_pool_size: int = Field(default=5, ge=1)
    db_max_overflow: int = Field(default=10, ge=0)
    db_pool_timeout_seconds: int = Field(default=30, ge=1)
    db_pool_recycle_seconds: int = Field(default=1800, ge=1)

    openai_api_key: str
    openai_vision_model: str = "gpt-5.6-terra"
    openai_embedding_model: str = "text-embedding-3-small"
    openai_embedding_dimension: int = 1536

    pinecone_api_key: str
    pinecone_index_host: str

    # Leave both credentials unset on ECS so boto3 uses the task IAM role.
    aws_access_key_id: str | None = None
    aws_secret_access_key: str | None = None
    aws_region: str
    s3_bucket_name: str
    s3_endpoint_url: str | None = None
    s3_public_endpoint_url: str | None = None
    s3_server_side_encryption: str | None = "AES256"
    s3_presigned_url_expire_seconds: int = 3600

    max_upload_size_mb: int = 50
    # Limits per upload, so one file cannot trigger unbounded model calls or memory use.
    max_document_pages: int = Field(default=300, ge=1)
    max_pending_documents_per_user: int = Field(default=10, ge=1)
    vag_render_dpi: int = 160
    # Longest side of a rendered page image; huge pages are scaled down to this.
    vag_max_page_pixels: int = Field(default=3000, ge=500)
    # Pages processed in parallel per document, and documents processed in parallel per worker.
    vag_page_concurrency: int = Field(default=4, ge=1)
    vag_max_concurrent_documents: int = Field(default=2, ge=1)
    # A pending document with no progress for this long can be reprocessed or deleted.
    vag_stale_after_minutes: int = Field(default=15, ge=1)
    vag_top_k: int = 8
    vag_max_source_images: int = 4
    vag_chunk_size_chars: int = 5000
    vag_chunk_overlap_chars: int = 500
    vag_embedding_batch_size: int = 64

    @model_validator(mode="after")
    def validate_aws_credentials(self) -> "Settings":
        if bool(self.aws_access_key_id) != bool(self.aws_secret_access_key):
            raise ValueError(
                "AWS_ACCESS_KEY_ID and AWS_SECRET_ACCESS_KEY must either both be set "
                "or both be unset"
            )
        return self

    @property
    def max_upload_size_bytes(self) -> int:
        return self.max_upload_size_mb * 1024 * 1024

    @property
    def stale_after(self) -> timedelta:
        return timedelta(minutes=self.vag_stale_after_minutes)

    @property
    def allowed_cors_origins(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def database_dsn(self) -> str:
        """Connection URL without TLS options; those go through ``database_connect_args``."""
        return URL.create(
            drivername="postgresql+asyncpg",
            username=self.db_user,
            password=self.db_pass,
            host=self.db_host,
            port=self.db_port,
            database=self.postgres_database,
        ).render_as_string(hide_password=False)

    @property
    def database_connect_args(self) -> dict[str, Any]:
        """asyncpg ``connect()`` keyword arguments for TLS.

        asyncpg has no ``sslrootcert`` keyword, so a custom CA bundle is loaded into an
        ``SSLContext``. Without a CA bundle the libpq-style mode string is passed through.
        """
        if not self.db_ssl_root_cert or self.db_ssl_mode in {"disable", "prefer"}:
            return {"ssl": self.db_ssl_mode}
        context = ssl.create_default_context(cafile=self.db_ssl_root_cert)
        # libpq semantics: "require" with a root certificate behaves like "verify-ca".
        context.check_hostname = self.db_ssl_mode == "verify-full"
        return {"ssl": context}


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
