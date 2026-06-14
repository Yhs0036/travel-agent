"""渲染工具 —— JSON 解析、CLI 格式化、Streamlit 组件。"""
import json


def parse_plan(text: str) -> dict | None:
    """从混合文本中提取并解析旅行计划 JSON。"""
    decoder = json.JSONDecoder()
    for index, char in enumerate(text):
        if char != "{":
            continue

        try:
            data, _ = decoder.raw_decode(text[index:])
        except json.JSONDecodeError:
            continue

        if isinstance(data, dict):
            return data

    return None


# ==================== CLI 格式化 ====================

def _weather_icon(weather: str) -> str:
    mapping = {
        "晴": "☀️", "多云": "⛅", "阴": "☁️",
        "小雨": "🌧️", "中雨": "🌧️", "大雨": "⛈️", "暴雨": "⛈️",
        "雪": "❄️", "雾": "🌫️", "霾": "🌫️",
    }
    for key, icon in mapping.items():
        if key in weather:
            return icon
    return "🌡️"


def format_plan_cli(json_text: str) -> str | None:
    """将 Planner JSON 渲染为 CLI 可读的中文旅行计划。"""
    data = parse_plan(json_text)
    if data is None:
        return None

    lines = []
    city = data.get("city", "未知")
    start_date = data.get("start_date", "")
    end_date = data.get("end_date", "")

    lines.append("")
    lines.append("╔" + "═" * 58 + "╗")
    title = f"  🌴 {city} {start_date} ~ {end_date} 旅行计划"
    lines.append(f"║{title:<56}║")
    lines.append("╚" + "═" * 58 + "╝")

    # 天气
    weather_info = data.get("weather_info", [])
    if weather_info:
        lines.append("")
        lines.append("🌤️  天气概况")
        for w in weather_info:
            d = w.get("date", "")[-5:]
            di = _weather_icon(w.get("day_weather", ""))
            ni = _weather_icon(w.get("night_weather", ""))
            lines.append(
                f"   {d}  {di} {w.get('day_weather', '?')} → "
                f"{ni} {w.get('night_weather', '?')}  "
                f"{w.get('day_temp', '?')}°C / {w.get('night_temp', '?')}°C  "
                f"{w.get('wind_direction', '')}{w.get('wind_power', '')}"
            )

    # 每日行程
    for day in data.get("days", []):
        idx = day.get("day_index", 0) + 1
        d = day.get("date", "")[-5:]
        desc = day.get("description", "")
        lines.append("")
        lines.append("━" * 60)
        lines.append(f"📅 Day {idx}  {d}  {desc}")
        lines.append("━" * 60)

        hotel = day.get("hotel", {})
        if hotel.get("name"):
            lines.append(
                f"  🏨 {hotel['name']}  ★{hotel.get('rating', '')}  "
                f"¥{hotel.get('estimated_cost', 0)}/晚  |  {hotel.get('address', '')}"
            )
        lines.append(f"  🚌 {day.get('transportation', '')}")

        attractions = day.get("attractions", [])
        if attractions:
            lines.append(f"  🏛️  景点 ({len(attractions)}个):")
            for a in attractions:
                ticket = a.get("ticket_price", 0)
                ts = "免费" if ticket == 0 else f"¥{ticket}"
                lines.append(f"     · {a.get('name', '?')}")
                lines.append(
                    f"       {a.get('address', '')}  |  {a.get('category', '')}  |  "
                    f"游玩约{a.get('visit_duration', 0)}分钟  |  {ts}"
                )

        meals = day.get("meals", [])
        if meals:
            lines.append("  🍽️  餐饮:")
            for m in meals:
                mt = {"breakfast": "早", "lunch": "午", "dinner": "晚"}
                label = mt.get(m.get("type", ""), "餐")
                lines.append(f"     {label} {m.get('name', '?')}  ¥{m.get('estimated_cost', 0)}")

    # 预算
    budget = data.get("budget", {})
    if budget:
        lines.append("")
        lines.append("━" * 60)
        lines.append("💰 预算汇总")
        lines.append(
            f"   景点: ¥{budget.get('total_attractions', 0):>6}  |  "
            f"酒店: ¥{budget.get('total_hotels', 0):>6}  |  "
            f"餐饮: ¥{budget.get('total_meals', 0):>6}  |  "
            f"交通: ¥{budget.get('total_transportation', 0):>6}"
        )
        lines.append(f"   📊 总计: ¥{budget.get('total', 0):,}")

    # 建议
    suggestions = data.get("overall_suggestions", "")
    if suggestions:
        lines.append("")
        lines.append("💡 旅行建议")
        for tip in suggestions.replace("；", ";").split(";"):
            tip = tip.strip()
            if tip:
                lines.append(f"   {tip}")

    lines.append("")
    return "\n".join(lines)


def build_plan_markdown(plan: dict) -> str:
    """将旅行计划结构化数据导出为 Markdown。"""
    md = f"# 🌴 {plan.get('city', '')}旅行计划\n\n"
    md += f"**日期:** {plan.get('start_date', '')} ~ {plan.get('end_date', '')}\n\n"

    weather_info = plan.get("weather_info", [])
    if weather_info:
        md += "## 🌤️ 天气预报\n\n"
        for weather in weather_info:
            md += (
                f"- {weather.get('date', '')[-5:]}: "
                f"{weather.get('day_weather', '')}/{weather.get('night_weather', '')}  "
                f"{weather.get('day_temp', '')}°C~{weather.get('night_temp', '')}°C  "
                f"{weather.get('wind_direction', '')}{weather.get('wind_power', '')}\n"
            )
        md += "\n"

    days = plan.get("days", [])
    if days:
        md += "## 📅 每日行程\n\n"
        for day in days:
            idx = day.get("day_index", 0) + 1
            md += f"### Day {idx} — {day.get('date', '')[-5:]}  {day.get('description', '')}\n\n"

            hotel = day.get("hotel", {})
            if hotel.get("name"):
                md += (
                    f"- **住宿:** {hotel['name']}  ★{hotel.get('rating', '')}  "
                    f"¥{hotel.get('estimated_cost', 0)}/晚  |  {hotel.get('address', '')}\n"
                )
            md += f"- **交通:** {day.get('transportation', '')}\n"

            for attraction in day.get("attractions", []):
                ticket = "免费" if attraction.get("ticket_price", 0) == 0 else f"¥{attraction.get('ticket_price', 0)}"
                md += (
                    f"  - **{attraction.get('name', '')}** ({attraction.get('category', '')})  "
                    f"⏱️{attraction.get('visit_duration', 0)}分钟  {ticket}  |  "
                    f"{attraction.get('address', '')}\n"
                )

            meal_labels = {"breakfast": "早餐", "lunch": "午餐", "dinner": "晚餐"}
            for meal in day.get("meals", []):
                label = meal_labels.get(meal.get("type", ""), "餐")
                md += f"  - {label}: {meal.get('name', '')}  ¥{meal.get('estimated_cost', 0)}\n"
            md += "\n"

    budget = plan.get("budget", {})
    if budget:
        md += "## 💰 预算汇总\n\n"
        md += "| 项目 | 金额 |\n|------|------|\n"
        md += f"| 景点门票 | ¥{budget.get('total_attractions', 0):,} |\n"
        md += f"| 酒店住宿 | ¥{budget.get('total_hotels', 0):,} |\n"
        md += f"| 餐饮美食 | ¥{budget.get('total_meals', 0):,} |\n"
        md += f"| 交通出行 | ¥{budget.get('total_transportation', 0):,} |\n"
        md += f"| **总计** | **¥{budget.get('total', 0):,}** |\n"

    suggestions = plan.get("overall_suggestions", "")
    if suggestions:
        md += "\n## 💡 旅行建议\n\n"
        for tip in suggestions.replace("；", ";").split(";"):
            tip = tip.strip()
            if tip:
                md += f"- {tip}\n"

    return md
