import asyncio
import importlib
import sys
from dataclasses import dataclass


@dataclass
class FakeTool:
    name: str


def import_mcp_client(monkeypatch):
    monkeypatch.setenv("DASHSCOPE_API_KEY", "test-dashscope-key")
    sys.modules.pop("config", None)
    sys.modules.pop("mcp_client", None)
    return importlib.import_module("mcp_client")


def test_mcp_client_is_singleton(monkeypatch):
    mcp_client = import_mcp_client(monkeypatch)
    mcp_client.McpClientManager.reset()

    first = mcp_client.McpClientManager()
    second = mcp_client.McpClientManager()

    assert first is second


def test_get_tools_for_filters_tools_by_domain(monkeypatch):
    mcp_client = import_mcp_client(monkeypatch)
    mcp_client.McpClientManager.reset()

    async def fake_get_all_tools(self):
        return [
            FakeTool("maps_text_search"),
            FakeTool("maps_weather"),
            FakeTool("maps_direction_driving_by_address"),
            FakeTool("unrelated_tool"),
        ]

    monkeypatch.setattr(mcp_client.McpClientManager, "get_all_tools", fake_get_all_tools)

    manager = mcp_client.McpClientManager()
    route_tools = asyncio.run(manager.get_tools_for("route"))
    weather_tools = asyncio.run(manager.get_tools_for("weather"))

    assert [tool.name for tool in route_tools] == ["maps_direction_driving_by_address"]
    assert [tool.name for tool in weather_tools] == ["maps_weather"]
