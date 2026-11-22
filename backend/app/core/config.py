from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=(".env", "../.env"), extra="ignore")

    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    embedding_model: str = "text-embedding-3-small"
    embedding_backend: str = "openai"  # openai | hash

    chroma_persist_directory: str = "./data/chroma"
    database_url: str = "sqlite:///./data/campus.db"
    upload_directory: str = "./data/uploads"

    admin_username: str = "admin"
    admin_password: str = ""

    chunk_size: int = 1000
    chunk_overlap: int = 150
    top_k: int = 6
    # Cosine similarity floor. Needs calibration per embedding model (see evaluation/).
    relevance_threshold: float = 0.35
    # Extra similarity required when the question has no university signal (stops filler-word matches).
    offtopic_margin: float = 0.15
    prompt_version: str = "v2"

    # Offline demo (no OpenAI key): stand-in answer picker + labelled sample corpus. Opt-in only.
    demo_mode: str = "off"
    demo_corpus_dir: str = "../evaluation/corpus"
    # Directory of the exported frontend; when set, the API also serves the web app (single-container deploy).
    static_dir: str = ""

    allowed_ingest_hosts: str = "bennett.edu.in,www.bennett.edu.in,d2xwywryb7yxbo.cloudfront.net"
    max_upload_mb: int = 15
    cors_origins: str = "http://localhost:3000"

    @property
    def allowed_hosts(self) -> set[str]:
        return {h.strip().lower() for h in self.allowed_ingest_hosts.split(",") if h.strip()}

    @property
    def cors_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
