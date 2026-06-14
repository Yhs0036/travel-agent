from datetime import date
from typing import Any

from pydantic import BaseModel, Field, model_validator


class PlanRequest(BaseModel):
    city: str = Field(..., min_length=1, description="目的地城市")
    start_date: date = Field(..., description="开始日期")
    end_date: date = Field(..., description="结束日期")
    transport: list[str] = Field(default_factory=list, description="交通方式偏好")
    hotel_type: str | None = Field(default=None, description="住宿偏好")
    preferences: list[str] = Field(default_factory=list, description="旅行偏好")
    extra: str | None = Field(default=None, description="额外要求")

    @model_validator(mode="after")
    def validate_date_range(self):
        if self.end_date < self.start_date:
            raise ValueError("结束日期不能早于开始日期")
        return self


class PlanResponse(BaseModel):
    plan: dict[str, Any] | None
    raw_text: str
    status_lines: list[str]
    markdown: str


class HealthResponse(BaseModel):
    status: str
    service: str
    has_dashscope_api_key: bool
