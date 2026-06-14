"""旅行规划服务层，供 API 和其他入口复用。"""
from __future__ import annotations

import asyncio
import os
from collections.abc import AsyncIterator
from dataclasses import dataclass
from datetime import date
from typing import Any

import httpx
from dotenv import load_dotenv
from langchain_core.messages import HumanMessage, SystemMessage

from render import build_plan_markdown, parse_plan
from travel_input import build_prompt


STATUS_PREFIXES = ("🌤️", "🏨", "🏛️", "🚶", "🚗", "🚌", "🔧")
MODEL_FALLBACK_STATUS = "🔧 地图 MCP 暂不可用，已切换为模型兜底生成（不含实时地图数据）。"
MODEL_FALLBACK_PROMPT = """你是旅行规划助手。当前地图、天气、路线 MCP 工具暂不可用。
请基于用户输入和通用旅行常识，生成一份用于本地演示的旅行计划。

要求：
1. 只输出一个 JSON 对象，不要输出 Markdown，不要包裹 ```json。
2. 不要声称使用了实时地图、实时天气或实时价格。
3. weather_info 可给出季节性参考信息，并在 overall_suggestions 中说明“天气、价格和路线为参考，出行前请复核实时信息”。
4. 每天安排 2-3 个景点，包含早中晚三餐、住宿、交通方式和预算。
5. 严格使用下面字段：
{
  "city": "城市名称",
  "start_date": "YYYY-MM-DD",
  "end_date": "YYYY-MM-DD",
  "days": [
    {
      "date": "YYYY-MM-DD",
      "day_index": 0,
      "description": "第1天行程概述",
      "transportation": "交通方式",
      "accommodation": "住宿类型",
      "hotel": {
        "name": "酒店名称",
        "address": "酒店地址",
        "location": {"longitude": 0, "latitude": 0},
        "price_range": "300-500元",
        "rating": "4.5",
        "distance": "距离核心区域约2公里",
        "type": "中档型酒店",
        "estimated_cost": 400
      },
      "attractions": [
        {
          "name": "景点名称",
          "address": "详细地址",
          "location": {"longitude": 0, "latitude": 0},
          "visit_duration": 120,
          "description": "景点描述",
          "category": "景点类别",
          "ticket_price": 60
        }
      ],
      "meals": [
        {"type": "breakfast", "name": "早餐推荐", "description": "早餐描述", "estimated_cost": 30},
        {"type": "lunch", "name": "午餐推荐", "description": "午餐描述", "estimated_cost": 50},
        {"type": "dinner", "name": "晚餐推荐", "description": "晚餐描述", "estimated_cost": 80}
      ]
    }
  ],
  "weather_info": [
    {
      "date": "YYYY-MM-DD",
      "day_weather": "多云",
      "night_weather": "晴",
      "day_temp": 26,
      "night_temp": 18,
      "wind_direction": "参考",
      "wind_power": "参考"
    }
  ],
  "overall_suggestions": "总体建议",
  "budget": {
    "total_attractions": 180,
    "total_hotels": 1200,
    "total_meals": 480,
    "total_transportation": 200,
    "total": 2060
  }
}
"""


@dataclass
class PlanResult:
    plan: dict[str, Any] | None
    raw_text: str
    status_lines: list[str]
    markdown: str


def _flatten_exceptions(exc: BaseException) -> list[BaseException]:
    if isinstance(exc, BaseExceptionGroup):
        flattened: list[BaseException] = []
        for sub_exc in exc.exceptions:
            flattened.extend(_flatten_exceptions(sub_exc))
        return flattened
    return [exc]


def format_planner_error(exc: BaseException) -> str:
    """把底层异步/MCP异常转成前端可读的错误信息。"""
    leaves = _flatten_exceptions(exc)
    messages: list[str] = []

    for leaf in leaves:
        if isinstance(leaf, httpx.HTTPStatusError):
            status_code = leaf.response.status_code
            url = str(leaf.request.url)
            if "dashscope.aliyuncs.com/api/v1/mcps/amap-maps/mcp" in url:
                messages.append(
                    "DashScope Amap Maps MCP 返回 "
                    f"{status_code}，地图工具加载失败。请检查百炼 MCP 广场是否已开通/升级 "
                    "Amap Maps、DASHSCOPE_API_KEY 是否可用，以及账户额度；也可以稍后重试。"
                )
            else:
                messages.append(f"外部 HTTP 服务返回 {status_code}: {url}")
        else:
            messages.append(str(leaf) or leaf.__class__.__name__)

    deduped = list(dict.fromkeys(message for message in messages if message))
    return "；".join(deduped) or str(exc) or exc.__class__.__name__


def _is_dashscope_mcp_http_error(exc: BaseException) -> bool:
    for leaf in _flatten_exceptions(exc):
        if not isinstance(leaf, httpx.HTTPStatusError):
            continue
        url = str(leaf.request.url)
        if (
            "dashscope.aliyuncs.com/api/v1/mcps/amap-maps/mcp" in url
            and leaf.response.status_code >= 500
        ):
            return True
    return False


class PlannerService:
    def __init__(self) -> None:
        self._planner = None
        self._lock = asyncio.Lock()

    def has_api_key(self) -> bool:
        load_dotenv()
        return bool(os.getenv("DASHSCOPE_API_KEY"))

    def _get_planner(self):
        if not self.has_api_key():
            raise RuntimeError("缺少 DASHSCOPE_API_KEY，请先在 .env 或系统环境变量中配置。")

        if self._planner is None:
            from agents.planner import TripPlanner
            from config import CONFIG

            self._planner = TripPlanner(CONFIG.create_llm())

        return self._planner

    def _create_plain_llm(self):
        if not self.has_api_key():
            raise RuntimeError("缺少 DASHSCOPE_API_KEY，请先在 .env 或系统环境变量中配置。")

        from config import CONFIG

        return CONFIG.create_llm()

    def _make_prompt(
        self,
        *,
        city: str,
        start_date: date,
        end_date: date,
        transport: list[str],
        hotel_type: str | None,
        preferences: list[str],
        extra: str | None,
    ) -> str:
        return build_prompt(
            city=city,
            start_date=start_date,
            end_date=end_date,
            transport=transport,
            hotel_type=hotel_type or "",
            preferences=preferences,
            extra=extra or "",
        )

    def _finalize(self, raw_text: str, status_lines: list[str]) -> PlanResult:
        plan = parse_plan(raw_text)
        markdown = build_plan_markdown(plan) if plan else ""
        return PlanResult(
            plan=plan,
            raw_text=raw_text,
            status_lines=status_lines,
            markdown=markdown,
        )

    @staticmethod
    def _is_status_token(token: str) -> bool:
        stripped = token.strip()
        return bool(stripped) and stripped.startswith(STATUS_PREFIXES)

    async def generate_plan(
        self,
        *,
        city: str,
        start_date: date,
        end_date: date,
        transport: list[str],
        hotel_type: str | None,
        preferences: list[str],
        extra: str | None,
    ) -> PlanResult:
        prompt = self._make_prompt(
            city=city,
            start_date=start_date,
            end_date=end_date,
            transport=transport,
            hotel_type=hotel_type,
            preferences=preferences,
            extra=extra,
        )

        raw_parts: list[str] = []
        status_lines: list[str] = []
        async with self._lock:
            try:
                planner = self._get_planner()
                async for token in planner.stream(prompt):
                    if self._is_status_token(token):
                        status_lines.append(token.strip())
                    else:
                        raw_parts.append(token)
            except Exception as exc:
                if not _is_dashscope_mcp_http_error(exc):
                    raise
                status_lines.append(MODEL_FALLBACK_STATUS)
                async for token in self._stream_model_only(prompt):
                    raw_parts.append(token)

        return self._finalize("".join(raw_parts), status_lines)

    async def _stream_model_only(self, prompt: str) -> AsyncIterator[str]:
        llm = self._create_plain_llm()
        async for chunk in llm.astream(
            [
                SystemMessage(content=MODEL_FALLBACK_PROMPT),
                HumanMessage(content=prompt),
            ]
        ):
            content = chunk.content
            if isinstance(content, str) and content:
                yield content
            elif isinstance(content, list):
                for item in content:
                    if isinstance(item, dict) and item.get("text"):
                        yield str(item["text"])

    async def stream_plan(
        self,
        *,
        city: str,
        start_date: date,
        end_date: date,
        transport: list[str],
        hotel_type: str | None,
        preferences: list[str],
        extra: str | None,
    ) -> AsyncIterator[dict[str, Any]]:
        prompt = self._make_prompt(
            city=city,
            start_date=start_date,
            end_date=end_date,
            transport=transport,
            hotel_type=hotel_type,
            preferences=preferences,
            extra=extra,
        )

        raw_parts: list[str] = []
        status_lines: list[str] = []
        async with self._lock:
            try:
                planner = self._get_planner()
                async for token in planner.stream(prompt):
                    if self._is_status_token(token):
                        status = token.strip()
                        status_lines.append(status)
                        yield {"type": "status", "content": status}
                    else:
                        raw_parts.append(token)
                        yield {"type": "token", "content": token}

                result = self._finalize("".join(raw_parts), status_lines)
                yield {
                    "type": "final",
                    "plan": result.plan,
                    "raw_text": result.raw_text,
                    "status_lines": result.status_lines,
                    "markdown": result.markdown,
                }
            except Exception as exc:
                if not _is_dashscope_mcp_http_error(exc):
                    yield {"type": "error", "message": format_planner_error(exc)}
                    return

                status_lines.append(MODEL_FALLBACK_STATUS)
                yield {"type": "status", "content": MODEL_FALLBACK_STATUS}
                async for token in self._stream_model_only(prompt):
                    raw_parts.append(token)
                    yield {"type": "token", "content": token}

                result = self._finalize("".join(raw_parts), status_lines)
                yield {
                    "type": "final",
                    "plan": result.plan,
                    "raw_text": result.raw_text,
                    "status_lines": result.status_lines,
                    "markdown": result.markdown,
                }
