"""
Top-level conftest — sets required environment variables before any app module is imported,
so that pydantic-settings / config.py doesn't fail in unit tests.
"""

import os
import sys
from pathlib import Path

# Add backend to Python path
sys.path.insert(0, str(Path(__file__).parent / "backend"))

# Minimal env vars needed for app.config to load without errors
os.environ.setdefault("OPENAI_API_KEY", "sk-test-key-for-unit-tests")
os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://test:test@localhost:5432/test_db")
os.environ.setdefault("SECRET_KEY", "test-secret-key-for-unit-tests-only")
os.environ.setdefault("LLM_PROVIDER", "openai")
os.environ.setdefault("OPENAI_EMBEDDING_DIMENSIONS", "3072")
os.environ.setdefault("DATA_DIR", "/tmp/ragfinance_test_data")

