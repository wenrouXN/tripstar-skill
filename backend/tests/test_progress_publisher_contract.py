from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


def test_trip_service_uses_global_progress_publisher_singleton():
    source = (ROOT / "backend/app/services/trip_service.py").read_text(encoding="utf-8")

    assert "get_progress_publisher" in source
    assert "ProgressPublisher()" not in source
