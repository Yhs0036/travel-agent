import importlib
import sys


def import_config_with_test_key(monkeypatch):
    monkeypatch.setenv("DASHSCOPE_API_KEY", "test-dashscope-key")
    sys.modules.pop("config", None)
    return importlib.import_module("config")


def test_config_loads_api_key_and_mcp_settings(monkeypatch):
    config = import_config_with_test_key(monkeypatch)

    assert config.CONFIG.api_key == "test-dashscope-key"
    assert config.CONFIG.model_name == "qwen3-max"
    assert config.CONFIG.mcp_transport == "http"
    assert "amap-maps/mcp" in config.CONFIG.mcp_url


def test_config_groups_mcp_tools_by_domain(monkeypatch):
    config = import_config_with_test_key(monkeypatch)

    assert "maps_text_search" in config.CONFIG.tool_domains["poi"]
    assert config.CONFIG.tool_domains["weather"] == ["maps_weather"]
    assert "maps_direction_driving_by_address" in config.CONFIG.tool_domains["route"]
