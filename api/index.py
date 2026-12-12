import os

os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/certificates.db")
os.environ.setdefault("GENERATED_DIR", "/tmp/certificates-generated")

from app.main import app
app.root_path = "/api/index"
