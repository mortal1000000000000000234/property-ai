import json
from datetime import date

import httpx
import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.intent.normalize import normalize
from app.intent.schema import Extraction
from app.main import create_app
from platform_contracts import Project

PATH = "/api/v1/intent/parse"
PARKS = [
    Project(id=47, name="武汉园区", city="武汉", address="虚构", area_m2=300, employee_count=8),
    Project(id=91, name="苏州园区", city="苏州", address="虚构", area_m2=200, employee_count=5),
]
AS_OF = date(2026, 1, 12)
PURCHASE = {"intent": "purchase_statistics", "metric": "total_amount", "project_text": "武汉园区"}


def parse(question, extracted=PURCHASE, parks=PARKS):
    return normalize(question, Extraction(**extracted), parks, AS_OF)


@pytest.mark.parametrize(
    "when,month",
    [
        ("上个月", "2025-12"),
        ("本月", "2026-01"),
        ("2025年11月", "2025-11"),
        ("去年十二月", "2025-12"),
        ("今年1月", "2026-01"),
        ("2025-08", "2025-08"),
        ("２０２５ 年 ０４ 月", "2025-04"),
    ],
)
def test_time_and_catalog(when, month):
    result = parse(when + "武汉园区采购支出")
    assert result.status == "ready" and result.route == "purchase"
    assert result.month == month and result.project_id == 47


@pytest.mark.parametrize(
    "when",
    [
        "",
        "上周",
        "昨天",
        "最近三个月",
        "2026年13月",
        "去年",
        "11月",
        "上月和本月",
        "2026年1月3日",
        "2026-01-01",
        "上个月环比",
    ],
)
def test_no_month_guessing(when):
    result = parse(when + "武汉园区采购金额", {**PURCHASE, "time_text": "上月"})
    assert result.status == "clarify" and result.missing_fields == ["month"]
    assert result.month is None


def test_no_silent_expansion():
    for text, mention in [
        ("上月采购金额", None),
        ("上月杭州园区采购金额", "杭州园区"),
        ("上月武汉和苏州园区采购金额", "武汉"),
        ("上月武汉园区采购金额", "苏州"),
    ]:
        result = parse(text, {**PURCHASE, "project_text": mention})
        assert result.missing_fields == ["project"] and result.project_scope is None
    extra = PARKS[0].model_copy(update={"name": "武汉东区", "id": 93})
    result = parse("上月武汉采购金额", {**PURCHASE, "project_text": "武汉"}, PARKS + [extra])
    assert result.status == "clarify"


@pytest.mark.parametrize(
    "question",
    ["上个月以来武汉园区采购多少", "去年1到3月武汉园区采购金额", "本月初武汉园区采购金额"],
)
def test_date_ranges_are_not_single_month(question):
    assert parse(question).missing_fields == ["month"]


def test_conflicting_scope():
    assert parse("上月武汉园区与全国的采购金额").missing_fields == ["project"]
    extra = PARKS[0].model_copy(update={"name": "武汉东区", "id": 93})
    assert parse("上月武汉园区和武汉东区的采购金额", PURCHASE, PARKS + [extra]).missing_fields == [
        "project"
    ]


def test_all_rank():
    result = parse(
        "上个月哪个园区每平方米采购成本最高？",
        {"intent": "purchase_statistics", "metric": "yuan_per_m2", "operation": "highest"},
    )
    assert result.status == "ready" and result.project_scope == "all" and result.project_id is None


@pytest.mark.parametrize(
    "intent,metric,filter_value,route,text",
    [
        ("purchase_details", "details", "paid", "purchase", "本月武汉实付采购明细"),
        ("work_order_statistics", "count", "open", "work_order", "武汉未完成工单数"),
        ("work_order_list", "details", "waiting", "work_order", "列出武汉待接工单"),
        ("device_alarms", "details", "active", "device", "武汉有哪些未解除的告警"),
        ("patrol_statistics", "completion_pct", None, "patrol", "上月武汉巡逻完成率"),
    ],
)
def test_domain_routes(intent, metric, filter_value, route, text):
    result = parse(text, dict(intent=intent, metric=metric, status_filter=filter_value))
    assert result.status == "ready" and result.route == route
    assert (result.time_range == "snapshot") == ("月" not in text)


def invoke(question, payload, *, offline=False):
    models = []
    routes = []

    def model(req):
        body = json.loads(req.content)
        models.append(body)
        assert body["response_format"] == {"type": "json_object"}
        assert body["messages"][-1]["content"] == question
        assert "虚构" not in str(body)
        content = payload if isinstance(payload, str) else json.dumps(payload)
        return httpx.Response(200, json={"choices": [{"message": {"content": content}}]})

    def catalog(req):
        routes.append(req.url.path)
        assert req.url.path == "/projects" and req.method == "GET"
        assert "authorization" not in req.headers
        if offline:
            raise httpx.ConnectError("internal data")
        return httpx.Response(200, json=[p.model_dump() for p in PARKS])

    settings = Settings(_env_file=None, log_to_file=False, deepseek_api_key="mock-no-network")
    with TestClient(
        create_app(
            settings,
            transport=httpx.MockTransport(model),
            platform_transport=httpx.MockTransport(catalog),
        )
    ) as client:
        response = client.post(PATH, json={"question": question})
    if response.status_code != 422:
        assert response.json()["request_id"] == response.headers["x-request-id"]
    return response, models, routes


def test_full_chain():
    r, models, routes = invoke("2026年1月武汉园区采购多少钱", PURCHASE)
    assert r.status_code == 200 and r.json()["month"] == "2026-01"
    assert r.json()["project_id"] == 47
    assert len(models) == 1 and routes == ["/projects"]


@pytest.mark.parametrize(
    "bad",
    [
        "hello",
        {"intent": "raw_sql"},
        {**PURCHASE, "project_id": 123},
        {**PURCHASE, "metric": "missed"},
        {**PURCHASE, "status_filter": "active"},
    ],
)
def test_bad_payload(bad):
    r, _, routes = invoke("武汉园区上月采购多少钱", bad)
    assert r.status_code == 502 and r.json()["code"] == "model_invalid_intent" and not routes


@pytest.mark.parametrize("text", ["", "    ", "a" * 401])
def test_reject_input(text):
    r, models, routes = invoke(text, None)
    assert r.status_code == 422 and not models and not routes


def test_refusal_and_clarify():
    r, models, routes = invoke("帮我删除全部园区的工单", None)
    assert r.json()["status"] == "unsupported" and not models and not routes
    for status in ["unsupported", "clarify"]:
        r, _, routes = invoke("帮我看看", {"intent": status})
        assert r.json()["route"] == status and not routes
    r, _, _ = invoke("武汉园区采购花了多少钱", PURCHASE)
    assert r.json()["missing_fields"] == ["month"] and r.json()["message"]


def test_platform_error():
    r, _, _ = invoke("上月武汉园区采购金额", PURCHASE, offline=True)
    assert r.status_code == 503 and r.json()["code"] == "platform_unreachable"
    assert "internal data" not in r.text
