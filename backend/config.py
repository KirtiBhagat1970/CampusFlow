"""Settings. Values come from environment variables or an optional .env file."""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def _load_env_file() -> None:
    path = BASE_DIR / ".env"
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


_load_env_file()

MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017")
MONGO_DB = os.getenv("MONGO_DB", "campusflow")
SECRET_KEY = os.getenv("SECRET_KEY", "campusflow-dev-secret-change-me-in-production")
TOKEN_HOURS = int(os.getenv("TOKEN_HOURS", "12"))

ADMIN_NAME = os.getenv("ADMIN_NAME", "CampusFlow Admin")
ADMIN_EMAIL = os.getenv("ADMIN_EMAIL", "admin@campusflow.com").lower()
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "Admin@123")
ALLOW_STUDENT_SIGNUP = os.getenv("ALLOW_STUDENT_SIGNUP", "true").lower() == "true"

UPLOAD_DIR = BASE_DIR / "uploads"
FRONTEND_DIR = BASE_DIR / "frontend"
MAX_UPLOAD_MB = 10
ALLOWED_EXTENSIONS = {
    ".pdf", ".doc", ".docx", ".txt", ".md", ".png", ".jpg", ".jpeg", ".zip",
    ".ppt", ".pptx", ".xls", ".xlsx", ".csv", ".py", ".ipynb", ".java", ".c",
    ".cpp", ".js", ".html", ".css", ".sql",
}
AUTOMATION_INTERVAL_SECONDS = int(os.getenv("AUTOMATION_INTERVAL_SECONDS", "60"))