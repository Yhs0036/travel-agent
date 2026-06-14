"""旅行参数处理工具。"""
from datetime import date


def calculate_trip_days(start_date: date, end_date: date) -> int:
    """按用户直觉计算行程天数，开始和结束日期都计入。"""
    if end_date < start_date:
        raise ValueError("结束日期不能早于开始日期")
    return (end_date - start_date).days + 1


def build_prompt(
    city: str,
    start_date: date,
    end_date: date,
    transport: list[str],
    hotel_type: str,
    preferences: list[str],
    extra: str,
) -> str:
    days = calculate_trip_days(start_date, end_date)
    parts = [
        f"{city}{days}日游",
        f"{start_date.strftime('%Y年%m月%d日')}-{end_date.strftime('%Y年%m月%d日')}",
    ]
    if preferences:
        parts.append(f"喜欢{'、'.join(preferences)}")
    if hotel_type:
        parts.append(f"住宿偏好{hotel_type}")
    if transport:
        parts.append(f"交通方式偏好{'、'.join(transport)}")
    if extra.strip():
        parts.append(f"额外要求: {extra.strip()}")
    parts.append("中等预算")
    return "，".join(parts)
