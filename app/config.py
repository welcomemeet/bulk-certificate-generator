import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
IS_VERCEL = os.getenv("VERCEL") == "1"
DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "sqlite:////tmp/certiflow.db" if IS_VERCEL else f"sqlite:///{BASE_DIR / 'certificates.db'}",
)
GENERATED_DIR = Path(os.getenv(
    "GENERATED_DIR",
    "/tmp/certiflow-generated" if IS_VERCEL else BASE_DIR / "generated",
))
MAX_BATCH_SIZE = int(os.getenv("MAX_BATCH_SIZE", "5000"))
MAX_UPLOAD_SIZE = int(os.getenv("MAX_UPLOAD_SIZE", "10")) * 1024 * 1024
ALLOWED_ORIGINS = [
    origin.strip()
    for origin in os.getenv(
        "ALLOWED_ORIGINS",
        "https://bulk-certificate-generator-gold.vercel.app,"
        "https://bulk-certificate-generator-gold-eight.vercel.app,"
        "https://certiflow-platform.vercel.app,"
        "http://localhost:5173,http://127.0.0.1:5173",
    ).split(",")
    if origin.strip()
]
PUBLIC_VERIFICATION_BASE_URL = os.getenv(
    "PUBLIC_VERIFICATION_BASE_URL",
    "http://localhost:5173/verify",
)
TEMPLATE_DIR = BASE_DIR / "app" / "templates"

GENERATED_DIR.mkdir(parents=True, exist_ok=True)
