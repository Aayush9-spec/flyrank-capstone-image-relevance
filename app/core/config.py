from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Image Relevance and Auto-Tagging Engine"
    app_env: str = "development"
    debug: bool = True

    database_url: str = (
        "postgresql+psycopg://image_app:CHANGE_ME@localhost:5434/image_relevance"
    )

    ollama_host: str = "127.0.0.1:11434"
    ollama_vision_model: str = "moondream"
    ollama_embedding_model: str = "all-minilm"

    image_storage_path: str = "data/images"
    max_image_size_mb: int = 10

    vision_confidence_threshold: float = 0.60
    match_similarity_threshold: float = 0.45

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
