from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


def test_frontend_runtime_does_not_default_to_localhost_8000_api_base():
    source = (ROOT / "frontend/src/services/api.ts").read_text(encoding="utf-8")

    assert "http://localhost:8000" not in source
