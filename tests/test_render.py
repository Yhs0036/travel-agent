from render import build_plan_markdown, format_plan_cli, parse_plan


def test_parse_plan_extracts_plain_json():
    data = parse_plan('{"city": "杭州", "days": []}')

    assert data == {"city": "杭州", "days": []}


def test_parse_plan_skips_invalid_braces_and_extracts_first_json_object():
    text = """
    模型说明：这里可能出现 {不是合法JSON}
    ```json
    {"city": "成都", "start_date": "2026-06-01", "end_date": "2026-06-03"}
    ```
    结束语
    """

    data = parse_plan(text)

    assert data is not None
    assert data["city"] == "成都"
    assert data["start_date"] == "2026-06-01"


def test_parse_plan_returns_none_when_no_json_object_exists():
    assert parse_plan("没有结构化旅行计划") is None


def test_format_plan_cli_renders_basic_plan():
    text = """
    {
      "city": "杭州",
      "start_date": "2026-06-01",
      "end_date": "2026-06-01",
      "weather_info": [{"date": "2026-06-01", "day_weather": "晴", "night_weather": "多云", "day_temp": 26, "night_temp": 20}],
      "days": [{"date": "2026-06-01", "day_index": 0, "description": "西湖游览", "transportation": "步行", "hotel": {"name": "西湖酒店", "rating": "4.5", "estimated_cost": 400, "address": "西湖边"}, "attractions": [], "meals": []}],
      "overall_suggestions": "注意防晒",
      "budget": {"total_attractions": 0, "total_hotels": 400, "total_meals": 0, "total_transportation": 0, "total": 400}
    }
    """

    formatted = format_plan_cli(text)

    assert formatted is not None
    assert "杭州" in formatted
    assert "西湖酒店" in formatted
    assert "预算汇总" in formatted


def test_build_plan_markdown_renders_weather_days_and_budget():
    markdown = build_plan_markdown(
        {
            "city": "杭州",
            "start_date": "2026-06-01",
            "end_date": "2026-06-02",
            "weather_info": [
                {"date": "2026-06-01", "day_weather": "晴", "night_weather": "多云", "day_temp": 26, "night_temp": 20}
            ],
            "days": [
                {
                    "date": "2026-06-01",
                    "day_index": 0,
                    "description": "西湖游览",
                    "transportation": "步行",
                    "hotel": {"name": "西湖酒店", "rating": "4.5", "estimated_cost": 400, "address": "西湖边"},
                    "attractions": [{"name": "西湖", "category": "自然风光", "visit_duration": 180, "ticket_price": 0, "address": "杭州市西湖区"}],
                    "meals": [{"type": "lunch", "name": "杭帮菜", "estimated_cost": 80}],
                }
            ],
            "overall_suggestions": "注意防晒；提前预约",
            "budget": {"total_attractions": 0, "total_hotels": 400, "total_meals": 80, "total_transportation": 20, "total": 500},
        }
    )

    assert "# 🌴 杭州旅行计划" in markdown
    assert "## 🌤️ 天气预报" in markdown
    assert "西湖酒店" in markdown
    assert "| **总计** | **¥500** |" in markdown
    assert "- 提前预约" in markdown
