from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=("../.env", ".env"), extra="ignore")

    database_url: SecretStr = SecretStr(
        "postgresql+psycopg://gpu_assistant:local-development-only@localhost:5432/gpu_assistant"
    )
    cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:5173"])
    ollama_base_url: str = "http://localhost:11434"
    llm_model: str = "qwen3:4b-instruct-2507-q4_K_M"
    embedding_model: str = "bge-m3"
    rag_enabled: bool = False
    rag_top_k: int = Field(default=5, ge=1, le=20)
    max_tool_calls: int = Field(default=6, ge=1, le=20)
    chat_timeout_seconds: int = Field(default=120, ge=1, le=600)
    chat_max_message_chars: int = Field(default=2000, ge=1, le=2000)
    chat_history_max_turns: int = Field(default=10, ge=1, le=100)
    chat_history_max_chars: int = Field(default=8000, ge=256, le=16000)
    chat_session_ttl_seconds: int = Field(default=1800, gt=0)
    chat_max_sessions: int = Field(default=100, ge=1, le=10000)
    chat_max_model_calls: int = Field(default=3, ge=2, le=3)
    llm_keep_alive: str = "2m"
