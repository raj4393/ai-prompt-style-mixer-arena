"""Top-level entry point exposing FastAPI app for direct uvicorn execution.
Usage: uvicorn main:app --reload --port 8000
"""

from pathlib import Path
from dotenv import load_dotenv

# Automatically load backend/.env so GEMINI_API_KEY persists across terminal restarts
load_dotenv(dotenv_path=Path(__file__).resolve().parent / ".env", override=False)

from app.main import app

__all__ = ["app"]
