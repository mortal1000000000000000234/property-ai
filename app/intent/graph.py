from collections.abc import Callable
from datetime import date, datetime
from typing import TypedDict
from zoneinfo import ZoneInfo

from langgraph.graph import END, START, StateGraph
from pydantic import ValidationError

from app.integrations.base import Platform
from app.intent.normalize import WRITE, compact, normalize, reject
from app.intent.prompt import SYSTEM
from app.intent.schema import Extraction, IntentResult
from app.llm import Model, ModelError


def shanghai_today() -> date:
    return datetime.now(ZoneInfo("Asia/Shanghai")).date()


class State(TypedDict, total=False):
    question: str
    parsed: Extraction
    result: IntentResult


def build_intent_graph(
    model: Model, platform: Platform, clock: Callable[[], date] = shanghai_today
):
    async def extract(state: State) -> State:
        question = state["question"]
        if WRITE.search(compact(question)):
            return {"parsed": Extraction(intent="unsupported")}
        text = await model.complete_json(question, system=SYSTEM)
        try:
            return {"parsed": Extraction.model_validate_json(text)}
        except ValidationError:
            raise ModelError("model_invalid_intent") from None

    def route(state: State) -> str:
        intent = state["parsed"].intent
        return intent if intent in ("clarify", "unsupported") else "normalize"

    def unsupported(state: State) -> State:
        return {"result": reject("目前只解析采购、工单、设备告警和巡逻的只读问题。")}

    def clarify(state: State) -> State:
        return {
            "result": IntentResult(
                status="clarify",
                intent="clarify",
                route="clarify",
                missing_fields=["intent"],
                message="请一次询问一个业务指标，并说明园区和时间。",
            )
        }

    async def normalize_params(state: State) -> State:
        catalog = await platform.projects()
        return {"result": normalize(state["question"], state["parsed"], catalog, clock())}

    graph = StateGraph(State)
    graph.add_node("extract", extract)
    graph.add_edge(START, "extract")
    branches = {"normalize": normalize_params, "clarify": clarify, "unsupported": unsupported}
    for name, node in branches.items():
        graph.add_node(name, node)
        graph.add_edge(name, END)
    graph.add_conditional_edges("extract", route, {name: name for name in branches})
    return graph.compile()
