from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


def test_main_app_serves_frontend_static_entry():
    source = (ROOT / "backend/app/api/main.py").read_text(encoding="utf-8")

    assert "StaticFiles" in source
    assert "frontend/dist" in source or "static" in source
    assert 'app.get("/")' not in source
