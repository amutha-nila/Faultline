import os
from pathlib import Path
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")

ACCESS_PASSWORD = os.getenv("FAULTLINE_ACCESS_PASSWORD", "").strip()

MAX_UPLOAD_MB = int(os.getenv("FAULTLINE_MAX_UPLOAD_MB", "20"))

DB_PATH = Path(
    os.getenv(
        "FAULTLINE_DB_PATH",
        str(PROJECT_ROOT / "data" / "faultline.db")
    )
)

DB_PATH.parent.mkdir(parents=True, exist_ok=True)