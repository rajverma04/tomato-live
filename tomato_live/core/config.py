from __future__ import annotations

from pathlib import Path
import os




def load_dotenv() -> None:
    path = Path(".env")
    if path.exists():
        for line in path.read_text().splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, value = line.split("=", 1)
                os.environ.setdefault(key.strip(), value.strip().strip("\"'"))


load_dotenv()
DB_PATH = os.getenv("DATABASE_PATH", "tomato.db")
PORT = int(os.getenv("PORT", "3000"))
JWT_SECRET = os.getenv("JWT_SECRET", "")
WEBHOOK_SECRET = os.getenv("WEBHOOK_SECRET", "")
SUPPORT_AI_URL = os.getenv("SUPPORT_AI_URL", "").strip()
SUPPORT_AI_API_KEY = os.getenv("SUPPORT_AI_API_KEY", "")
SUPPORT_AI_MODEL = os.getenv("SUPPORT_AI_MODEL", "").strip()
EVAL_ENABLED = os.getenv("EVAL_ACTORS_ENABLED", "false").lower() == "true"
RADIUS_KM = float(os.getenv("DISPATCH_RADIUS_KM", "5"))
MAX_DISPATCH_RADIUS_KM = max(
    RADIUS_KM, float(os.getenv("MAX_DISPATCH_RADIUS_KM", "10"))
)
SURGE_BACKLOG_THRESHOLD = max(1, int(os.getenv("SURGE_BACKLOG_THRESHOLD", "20")))
SURGE_ENABLED = os.getenv("SURGE_ASSIGNMENT_ENABLED", "true").lower() == "true"
BATCHING_ENABLED = os.getenv("BATCHING_ENABLED", "true").lower() == "true"
BATCH_DISTANCE_KM = max(0.1, float(os.getenv("BATCH_DISTANCE_KM", "1")))
BATCH_WINDOW_SECONDS = max(0, int(os.getenv("BATCH_WINDOW_MS", "250"))) / 1000
TRACKING_RETENTION_DAYS = max(1, int(os.getenv("TRACKING_RETENTION_DAYS", "30")))
ALLOWED_ORIGINS = {
    x.strip()
    for x in os.getenv(
        "CORS_ORIGINS", "http://localhost:3000,http://localhost:8081"
    ).split(",")
    if x.strip()
}
