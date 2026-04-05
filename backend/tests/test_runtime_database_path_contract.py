from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


def test_backend_database_default_points_to_container_data_dir():
    source = (ROOT / "backend/app/core/config.py").read_text(encoding="utf-8")

    assert 'sqlite:///app/data/tripstar.db' in source
    assert 'sqlite:///./data/tripstar.db' not in source
