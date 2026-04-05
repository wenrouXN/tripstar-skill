from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


def test_runtime_entry_uses_real_backend_app_not_tmp_web_app_shim():
    start_sh = (ROOT / "start.sh").read_text(encoding="utf-8")
    dockerfile = (ROOT / "Dockerfile").read_text(encoding="utf-8")

    assert "tmp.web_app:app" not in start_sh
    assert "backend.app.api.main:app" in start_sh
    assert "COPY backend/ ./backend/" in dockerfile
    assert "backend/requirements.txt" in dockerfile


def test_runtime_entry_does_not_bootstrap_legacy_sqlite_schema():
    start_sh = (ROOT / "start.sh").read_text(encoding="utf-8")

    assert "sqlite3.connect" not in start_sh
    assert "CREATE TABLE IF NOT EXISTS trip_plans" not in start_sh
    assert "按 SQLAlchemy 模型初始化" in start_sh
