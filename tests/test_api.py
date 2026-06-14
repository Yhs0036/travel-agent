import json

from fastapi.testclient import TestClient

from planner_service import PlanResult


def _payload():
    return {
        "city": "长沙",
        "start_date": "2026-05-21",
        "end_date": "2026-05-23",
        "transport": ["公共交通", "步行"],
        "hotel_type": "中档型酒店",
        "preferences": ["自然风光", "历史文化"],
        "extra": "住五一广场附近",
    }


def test_health_does_not_require_real_api_key(monkeypatch):
    import api.main as api_main

    monkeypatch.setattr(api_main.planner_service, "has_api_key", lambda: False)
    client = TestClient(api_main.app)

    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "service": "travel-agent-api",
        "has_dashscope_api_key": False,
    }


def test_frontend_returns_html():
    import api.main as api_main

    client = TestClient(api_main.app)
    response = client.get("/")

    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert "智能旅行助手" in response.text


def test_create_plan_uses_fake_service(monkeypatch):
    import api.main as api_main

    captured = {}

    class FakeService:
        async def generate_plan(self, **kwargs):
            captured.update(kwargs)
            return PlanResult(
                plan={"city": "长沙", "days": []},
                raw_text='{"city": "长沙", "days": []}',
                status_lines=["🌤️ 查询天气..."],
                markdown="# 长沙旅行计划",
            )

    monkeypatch.setattr(api_main, "planner_service", FakeService())
    client = TestClient(api_main.app)

    response = client.post("/api/plan", json=_payload())

    assert response.status_code == 200
    data = response.json()
    assert data["plan"]["city"] == "长沙"
    assert data["raw_text"]
    assert data["markdown"] == "# 长沙旅行计划"
    assert captured["city"] == "长沙"
    assert captured["transport"] == ["公共交通", "步行"]


def test_stream_plan_emits_ndjson_events(monkeypatch):
    import api.main as api_main

    class FakeService:
        async def stream_plan(self, **kwargs):
            yield {"type": "status", "content": "🌤️ 查询天气..."}
            yield {"type": "token", "content": '{"city": "长沙"}'}
            yield {
                "type": "final",
                "plan": {"city": "长沙"},
                "raw_text": '{"city": "长沙"}',
                "status_lines": ["🌤️ 查询天气..."],
                "markdown": "# 长沙旅行计划",
            }

    monkeypatch.setattr(api_main, "planner_service", FakeService())
    client = TestClient(api_main.app)

    response = client.post("/api/plan/stream", json=_payload())

    assert response.status_code == 200
    events = [json.loads(line) for line in response.text.splitlines() if line.strip()]
    assert [event["type"] for event in events] == ["status", "token", "final"]
    assert events[-1]["plan"]["city"] == "长沙"


def test_plan_rejects_invalid_date_range():
    import api.main as api_main

    payload = _payload()
    payload["end_date"] = "2026-05-20"
    client = TestClient(api_main.app)

    response = client.post("/api/plan", json=payload)

    assert response.status_code == 422
