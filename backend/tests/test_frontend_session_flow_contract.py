from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


def test_frontend_api_service_switches_to_session_routes_only():
    api_source = (ROOT / "frontend/src/services/api.ts").read_text(encoding="utf-8")

    assert "/api/chat/ask" not in api_source
    assert "/api/chat/history/" not in api_source
    assert "/api/trip/result/task/" not in api_source
    assert "/api/trip/result/session/" not in api_source
    assert "/api/trip/result/plan/" not in api_source
    assert "/api/trip/progress/" not in api_source

    assert "/api/trip/${sessionId}/chat" in api_source
    assert "/api/trip/${sessionId}/chat/history" in api_source
    assert "/api/events/${sessionId}" in api_source


def test_landing_redirects_with_session_id_in_url():
    landing_source = (ROOT / "frontend/src/views/Landing.vue").read_text(encoding="utf-8")

    assert "session_id" in landing_source
    assert "router.push('/result')" not in landing_source
