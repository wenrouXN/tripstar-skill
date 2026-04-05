"""Backend configuration management"""

import os
from pathlib import Path
from typing import List, Optional
from pydantic_settings import BaseSettings
from dotenv import load_dotenv

# Load environment variables from parent directory
env_path = Path(__file__).parent.parent.parent.parent / ".env"
load_dotenv(env_path)


class Settings(BaseSettings):
    """Backend application configuration"""

    # Application
    app_name: str = "TripStar Backend"
    app_version: str = "1.0.0"
    debug: bool = False

    # Server
    host: str = "0.0.0.0"
    port: int = 8000

    # Database
    database_url: str = "sqlite:///app/data/tripstar.db"
    database_echo: bool = False

    # CORS
    cors_origins: List[str] = ["*"]

    # API Keys (from parent .env)
    vite_amap_web_key: str = os.getenv("VITE_AMAP_WEB_KEY", "")
    unsplash_access_key: str = os.getenv("UNSPLASH_ACCESS_KEY", "")
    unsplash_secret_key: str = os.getenv("UNSPLASH_SECRET_KEY", "")

    # LLM Configuration
    llm_api_key: str = os.getenv("LLM_API_KEY", os.getenv("OPENAI_API_KEY", ""))
    llm_base_url: str = os.getenv("LLM_BASE_URL", "https://api.openai.com/v1")
    llm_model_id: str = os.getenv("LLM_MODEL_ID", "gpt-4")
    llm_timeout: int = int(os.getenv("LLM_TIMEOUT", "120"))

    # MCP Server
    mcp_server_name: str = "tripstar"
    mcp_server_version: str = "1.0.0"

    # Logging
    log_level: str = "INFO"

    class Config:
        env_file = str(env_path)
        case_sensitive = False
        extra = "ignore"


# Global settings instance
_settings: Optional[Settings] = None


def get_settings() -> Settings:
    """Get settings singleton"""
    global _settings
    if _settings is None:
        _settings = Settings()
    return _settings
