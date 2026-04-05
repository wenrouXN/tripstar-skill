from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


def test_main_app_declares_spa_fallback_for_client_routes():
    source = (ROOT / "backend/app/api/main.py").read_text(encoding="utf-8")

    assert "FileResponse" in source
    assert "{full_path:path}" in source
