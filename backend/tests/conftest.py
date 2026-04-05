"""Pytest configuration and fixtures for backend tests"""

import sys
from pathlib import Path

import pytest

# Ensure backend package is importable
ROOT = Path(__file__).resolve().parents[2]  # backend/tests/../.. -> project root
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def pytest_configure(config):
    """
    Called before test collection.
    
    Clear SQLAlchemy Base.metadata to prevent duplicate table/model registration
    when multiple test files import the same models.
    """
    from backend.app.db.database import Base
    Base.metadata.clear()


@pytest.fixture(autouse=True)
def clean_sqlalchemy_base():
    """
    Automatically clear SQLAlchemy Base.metadata before each test.
    
    This provides additional safety for tests that might re-import models
    during execution.
    """
    from backend.app.db.database import Base
    Base.metadata.clear()
    yield