import json
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, StreamingResponse

from api.schemas import HealthResponse, PlanRequest, PlanResponse
from planner_service import PlannerService, format_planner_error


app = FastAPI(
    title="智能旅行助手 API",
    description="基于 Multi-Agent 和高德地图 MCP 的旅行规划服务。",
    version="0.1.0",
)

planner_service = PlannerService()


def _frontend_path() -> Path:
    return Path(__file__).resolve().parent.parent / "frontend" / "index.html"


@app.get("/", response_class=HTMLResponse)
def frontend() -> HTMLResponse:
    index_path = _frontend_path()
    if not index_path.exists():
        raise HTTPException(status_code=404, detail="前端页面不存在")
    return HTMLResponse(index_path.read_text(encoding="utf-8"))


@app.get("/api/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(
        status="ok",
        service="travel-agent-api",
        has_dashscope_api_key=planner_service.has_api_key(),
    )


@app.post("/api/plan", response_model=PlanResponse)
async def create_plan(request: PlanRequest) -> PlanResponse:
    try:
        result = await planner_service.generate_plan(
            city=request.city,
            start_date=request.start_date,
            end_date=request.end_date,
            transport=request.transport,
            hotel_type=request.hotel_type,
            preferences=request.preferences,
            extra=request.extra,
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"旅行计划生成失败：{format_planner_error(exc)}") from exc

    return PlanResponse(
        plan=result.plan,
        raw_text=result.raw_text,
        status_lines=result.status_lines,
        markdown=result.markdown,
    )


@app.post("/api/plan/stream")
async def stream_plan(request: PlanRequest) -> StreamingResponse:
    async def events():
        async for event in planner_service.stream_plan(
            city=request.city,
            start_date=request.start_date,
            end_date=request.end_date,
            transport=request.transport,
            hotel_type=request.hotel_type,
            preferences=request.preferences,
            extra=request.extra,
        ):
            yield json.dumps(event, ensure_ascii=False) + "\n"

    return StreamingResponse(events(), media_type="application/x-ndjson; charset=utf-8")
