"""仅用于验证调用链，不包含业务意图或工具。"""

from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from app.llm import Model, ModelError


class CheckState(TypedDict, total=False):
    expected: str
    reply: str
    verified: bool


def build_check_graph(model: Model):
    async def call_model(state: CheckState) -> CheckState:
        reply = await model.complete(
            f"Reply with exactly {state['expected']} and nothing else.", max_tokens=16
        )
        return {"reply": reply}

    def verify(state: CheckState) -> CheckState:
        if state["reply"] != state["expected"]:
            raise ModelError("model_unexpected_reply")
        return {"verified": True}

    graph = StateGraph(CheckState)
    graph.add_node("call_model", call_model)
    graph.add_node("verify", verify)
    graph.add_edge(START, "call_model")
    graph.add_edge("call_model", "verify")
    graph.add_edge("verify", END)
    return graph.compile()
