from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_env: str = "demo"
    database_url: str = "sqlite:///./data/dentalguard.db"
    vision_provider: str = "mock"
    vision_base_url: str = ""
    vision_api_key: str = ""
    vision_model: str = ""
    agent_provider: str = "offline"
    agent_base_url: str = "https://api.openai.com/v1"
    agent_api_key: str = ""
    agent_model: str = ""
    max_upload_mb: int = 10
    store_original_images: bool = True
    demo_seed: bool = True
    model_config = SettingsConfigDict(env_file="../.env", extra="ignore")


settings = Settings()
BASE_DIR = Path('/app') if Path('/.dockerenv').exists() else Path(__file__).resolve().parents[2]
DATA_DIR = BASE_DIR / "data"
RUNTIME_DIR = BASE_DIR / "runtime"
UPLOAD_DIR = RUNTIME_DIR / "uploads"
THUMB_DIR = RUNTIME_DIR / "thumbnails"
for directory in (DATA_DIR, Path.cwd() / "data", UPLOAD_DIR, THUMB_DIR):
    directory.mkdir(parents=True, exist_ok=True)

