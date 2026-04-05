from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


def test_runtime_defaults_to_single_worker_for_sqlite_startup_safety():
    start_sh = (ROOT / "start.sh").read_text(encoding="utf-8")

    assert "export WORKERS=${WORKERS:-1}" in start_sh
    assert "export WORKERS=${WORKERS:-4}" not in start_sh
