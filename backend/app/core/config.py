from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai/"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=(".env", "../.env"), extra="ignore")

    llm_provider: str = "openai"  # openai | gemini (Gemini via its OpenAI-compatible endpoint, free tier available)
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    embedding_model: str = "text-embedding-3-small"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.1-flash-lite"
    gemini_embedding_model: str = "gemini-embedding-001"
    gemini_fallback_model: str = "gemini-3.5-flash-lite"  # used only if the main model returns a 5xx / is unavailable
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
    def api_key(self) -> str:
        return self.gemini_api_key if self.llm_provider == "gemini" else self.openai_api_key

    @property
    def chat_model(self) -> str:
        return self.gemini_model if self.llm_provider == "gemini" else self.openai_model

    @property
    def fallback_model(self) -> str | None:
        return self.gemini_fallback_model or None if self.llm_provider == "gemini" else None

    @property
    def embed_model(self) -> str:
        return self.gemini_embedding_model if self.llm_provider == "gemini" else self.embedding_model

    @property
    def base_url(self) -> str | None:
        return GEMINI_BASE_URL if self.llm_provider == "gemini" else None

    @property
    def key_env_name(self) -> str:
        return "GEMINI_API_KEY" if self.llm_provider == "gemini" else "OPENAI_API_KEY"

    @property
    def allowed_hosts(self) -> set[str]:
        return {h.strip().lower() for h in self.allowed_ingest_hosts.split(",") if h.strip()}

    @property
    def cors_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
