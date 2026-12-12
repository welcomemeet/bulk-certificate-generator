import os

os.environ.setdefault("DATABASE_URL", "sqlite:////tmp/certificates.db")
os.environ.setdefault("GENERATED_DIR", "/tmp/certificates-generated")

from app.main import app


class StripVercelFunctionPrefix:
    def __init__(self, application):
        self.application = application

    async def __call__(self, scope, receive, send):
        if scope["type"] in {"http", "websocket"}:
            path = scope.get("path", "")
            if path == "/api/index":
                scope["path"] = "/"
                scope["raw_path"] = b"/"
            elif path.startswith("/api/index/"):
                stripped = path[len("/api/index"):]
                scope["path"] = stripped
                scope["raw_path"] = stripped.encode("utf-8")
        await self.application(scope, receive, send)


app = StripVercelFunctionPrefix(app)
