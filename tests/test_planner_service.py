import asyncio
from datetime import date

import httpx

from planner_service import MODEL_FALLBACK_STATUS, PlannerService, format_planner_error


def test_generate_plan_builds_prompt_and_returns_parsed_result(monkeypatch):
    service = PlannerService()
    captured = {}

    class FakePlanner:
        async def stream(self, prompt: str):
            captured["prompt"] = prompt
            yield "\n🌤️ 查询天气...\n"
            yield '{"city": "长沙", "start_date": "2026-05-21", "end_date": "2026-05-23", "days": [], "weather_info": [], "budget": {"total": 0}}'

    monkeypatch.setattr(service, "_get_planner", lambda: FakePlanner())

    result = asyncio.run(
        service.generate_plan(
            city="长沙",
            start_date=date(2026, 5, 21),
            end_date=date(2026, 5, 23),
            transport=["公共交通"],
            hotel_type="中档型酒店",
            preferences=["历史文化"],
            extra="住五一广场附近",
        )
    )

    assert "长沙3日游" in captured["prompt"]
    assert "住宿偏好中档型酒店" in captured["prompt"]
    assert result.status_lines == ["🌤️ 查询天气..."]
    assert result.plan["city"] == "长沙"
    assert "长沙旅行计划" in result.markdown


def test_stream_plan_emits_status_token_and_final(monkeypatch):
    service = PlannerService()

    class FakePlanner:
        async def stream(self, prompt: str):
            yield "\n🏨 搜索酒店...\n"
            yield '{"city": "杭州", "days": [], "weather_info": [], "budget": {"total": 0}}'

    monkeypatch.setattr(service, "_get_planner", lambda: FakePlanner())

    async def collect():
        return [
            event
            async for event in service.stream_plan(
                city="杭州",
                start_date=date(2026, 6, 1),
                end_date=date(2026, 6, 1),
                transport=[],
                hotel_type=None,
                preferences=[],
                extra=None,
            )
        ]

    events = asyncio.run(collect())

    assert [event["type"] for event in events] == ["status", "token", "final"]
    assert events[0]["content"] == "🏨 搜索酒店..."
    assert events[-1]["plan"]["city"] == "杭州"


def test_stream_plan_falls_back_when_dashscope_mcp_returns_500(monkeypatch):
    service = PlannerService()

    class FakePlanner:
        async def stream(self, prompt: str):
            request = httpx.Request(
                "POST",
                "https://dashscope.aliyuncs.com/api/v1/mcps/amap-maps/mcp",
            )
            response = httpx.Response(500, request=request)
            raise ExceptionGroup(
                "unhandled errors in a TaskGroup",
                [
                    httpx.HTTPStatusError(
                        "Server error",
                        request=request,
                        response=response,
                    )
                ],
            )
            yield "{}"

    async def fake_stream_model_only(prompt: str):
        yield '{"city": "烟台", "days": [], "weather_info": [], "budget": {"total": 0}}'

    monkeypatch.setattr(service, "_get_planner", lambda: FakePlanner())
    monkeypatch.setattr(service, "_stream_model_only", fake_stream_model_only)

    async def collect():
        return [
            event
            async for event in service.stream_plan(
                city="烟台",
                start_date=date(2026, 6, 11),
                end_date=date(2026, 6, 12),
                transport=[],
                hotel_type=None,
                preferences=[],
                extra=None,
            )
        ]

    events = asyncio.run(collect())

    assert [event["type"] for event in events] == ["status", "token", "final"]
    assert events[0]["content"] == MODEL_FALLBACK_STATUS
    assert events[-1]["plan"]["city"] == "烟台"
    assert events[-1]["status_lines"] == [MODEL_FALLBACK_STATUS]


def test_format_planner_error_keeps_plain_exception_message():
    assert format_planner_error(ValueError("日期错误")) == "日期错误"


def test_format_planner_error_unwraps_dashscope_mcp_error():
    request = httpx.Request(
        "POST",
        "https://dashscope.aliyuncs.com/api/v1/mcps/amap-maps/mcp",
    )
    response = httpx.Response(500, request=request)
    exc = ExceptionGroup(
        "unhandled errors in a TaskGroup",
        [
            httpx.HTTPStatusError(
                "Server error",
                request=request,
                response=response,
            )
        ],
    )

    message = format_planner_error(exc)

    assert "DashScope Amap Maps MCP 返回 500" in message
    assert "地图工具加载失败" in message
