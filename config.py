import os
from pathlib import Path
from dataclasses import dataclass
from dotenv import load_dotenv

load_dotenv()

@dataclass(frozen=True)
class Settings:
    base_url: str = os.getenv("BASE_URL", "https://oddlysane.org").rstrip("/")
    database_path: str = os.getenv("DATABASE_PATH", "data/oddlysane.db")
    user_agent: str = os.getenv("USER_AGENT", "OddlySaneProductResearchBot/1.0")
    timeout: int = int(os.getenv("REQUEST_TIMEOUT", "20"))
    delay: float = float(os.getenv("REQUEST_DELAY_SECONDS", "1.5"))
    max_pages: int = int(os.getenv("MAX_PAGES", "2000"))

settings = Settings()
Path(settings.database_path).parent.mkdir(parents=True, exist_ok=True)
