from datetime import date

import pytest

from travel_input import build_prompt, calculate_trip_days


def test_calculate_trip_days_includes_start_and_end_date():
    assert calculate_trip_days(date(2026, 5, 21), date(2026, 5, 23)) == 3
    assert calculate_trip_days(date(2026, 5, 21), date(2026, 5, 21)) == 1


def test_calculate_trip_days_rejects_invalid_range():
    with pytest.raises(ValueError, match="结束日期不能早于开始日期"):
        calculate_trip_days(date(2026, 5, 24), date(2026, 5, 23))


def test_build_prompt_uses_inclusive_trip_days_and_user_preferences():
    prompt = build_prompt(
        city="长沙",
        start_date=date(2026, 5, 21),
        end_date=date(2026, 5, 23),
        transport=["公共交通", "步行"],
        hotel_type="中档型酒店",
        preferences=["自然风光", "历史文化"],
        extra="住五一广场附近",
    )

    assert "长沙3日游" in prompt
    assert "2026年05月21日-2026年05月23日" in prompt
    assert "喜欢自然风光、历史文化" in prompt
    assert "住宿偏好中档型酒店" in prompt
    assert "交通方式偏好公共交通、步行" in prompt
    assert "额外要求: 住五一广场附近" in prompt
