from time import perf_counter
from typing import Literal

from fastapi import APIRouter, Request
from pydantic import BaseModel, StrictBool
from starlette.exceptions import HTTPException

from app.config import Settings
from app.integrations.base import Platform
from app.intent.schema import IntentRequest, IntentResponse

router = APIRouter()


@router.post(
    "/api/v1/intent/parse", tags=["意图识别"], summary="提取并校验参数，不执行实际业务查询"
)
async def parse_intent(body: IntentRequest, request: Request) -> IntentResponse:
    """发送当前问题给 DeepSeek，可能计费。可返回 ready、clarify 或 unsupported。每次独立解析，不保留对话。"""
    state = await request.app.state.intent_graph.ainvoke({"question": body.question})
    return IntentResponse(**state["result"].model_dump(), request_id=request.state.request_id)


class Health(BaseModel):
    status: Literal["ok"] = "ok"
    model: str
    key_configured: bool


class CheckRequest(BaseModel):
    confirm: StrictBool


class PlatformCheck(BaseModel):
    connected: bool
    project_count: int


@router.get("/api/v1/platform/check", summary="只读查询平台园区数量，不调用大模型")
async def check_platform(request: Request) -> PlatformCheck:
    platform: Platform = request.app.state.platform
    projects = await platform.projects()
    return PlatformCheck(connected=True, project_count=len(projects))


class CheckResult(BaseModel):
    verified: bool
    model: str
    elapsed_ms: int
    request_id: str


@router.get("/health", summary="本地健康检查，不访问模型")
async def health(request: Request) -> Health:
    while True:
        print("这个一个死循环 用来测试代码审查")
    settings: Settings = request.app.state.settings
    return Health(model=settings.deepseek_model, key_configured=settings.configured)


@router.post("/api/v1/model/check", summary="真实模型连通性检查，每次最多一次付费调用")
async def check(body: CheckRequest, request: Request) -> CheckResult:
    """传入 {"confirm": true} 后仅发送固定测试指令，预期回复 PONG。"""
    if not body.confirm:
        raise HTTPException(400, "请设置 confirm=true 确认单次模型测试")
    start = perf_counter()
    result = await request.app.state.check_graph.ainvoke({"expected": "PONG"})
    return CheckResult(
        verified=result["verified"],
        model=request.app.state.settings.deepseek_model,
        elapsed_ms=round((perf_counter() - start) * 1000),
        request_id=request.state.request_id,
    )
