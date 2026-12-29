"""ASGI entry point: uv run uvicorn api.main:app --host 127.0.0.1 --port 8000."""

from api.app import create_app

app = create_app()
