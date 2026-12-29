"""Vercel serverless entrypoint for CopperBar POS FastAPI app."""

from backend.database import init_db
from backend.main import app

# Ensure /tmp/bar_pos.db is initialized on serverless cold start
init_db()

__all__ = ["app"]
