import asyncio
from datetime import date
from decimal import Decimal

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool

import platform_contracts as dto
from app.config import Settings
from app.integrations.platform_client import PlatformClient
from app.main import create_app as ai_app
from mock_platform.main import create_app
from mock_platform.models import metadata
from mock_platform.seed import seed


@pytest.fixture(scope="module")
def platform():
    db = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
    metadata.create_all(db)
    assert seed(db, date(2026, 2, 17))
    assert not seed(db, date(2026, 3, 1))
    with TestClient(create_app(db)) as client:
        yield client
    db.dispose()


def test_snapshot(platform):
    assert platform.get("/health").json() == {"start": "2025-03-01", "end": "2026-02-17"}
    assert len(platform.get("/projects").json()) == 5
    assert platform.get("/projects/2").json()["employee_count"] == 20
    assert platform.post("/projects").status_code == 405


@pytest.mark.parametrize(
    "url,status",
    [
        ("/projects/99", 404),
        ("/work-orders?month=2025-02", 404),
        ("/devices/alarms?project_id=88", 404),
        ("/purchases/details?limit=101", 422),
        ("/purchases/statistics?month=2025-13", 422),
        ("/work-orders?status=bad", 422),
        ("/work-orders?offset=-1", 422),
        ("/patrols/statistics?unknown=1", 422),
    ],
)
def test_validation(platform, url, status):
    assert platform.get(url).status_code == status


def test_purchase_reconciliation(platform):
    q = "?project_id=2&month=2026-01"
    stats = platform.get("/purchases/statistics" + q).json()["rows"]
    assert len(stats) == 1
    orders = platform.get("/purchases/details" + q).json()["items"]
    assert len(orders) == 12 and stats[0]["paid_orders"] == 11
    assert all(o["project_id"] == 2 for o in orders)
    for order in orders:
        assert Decimal(order["amount_yuan"]) == sum(
            Decimal(line["unit_yuan"]) * line["quantity"] for line in order["items"]
        )
    paid = sum(Decimal(o["amount_yuan"]) for o in orders if o["status"] == "paid")
    assert Decimal(stats[0]["paid_yuan"]) == paid
    assert stats[0]["area_m2"] == 80000


def test_work_and_pagination(platform):
    open_page = platform.get("/work-orders?status=open").json()
    assert open_page["total"] == 15
    assert all(x["status"] != "closed" for x in open_page["items"])
    assert platform.get("/devices/alarms?status=active").json()["total"] == 15
    results = platform.get("/work-orders/statistics").json()["rows"]
    assert sum(r["open_count"] for r in results) == 15
    assert all(r["total"] == r["closed"] + r["open_count"] for r in results)
    p1 = platform.get("/work-orders?status=open&limit=5").json()
    p2 = platform.get("/work-orders?status=open&limit=10&offset=5").json()
    assert p1["items"] + p2["items"] == open_page["items"]


def test_patrol(platform):
    rows = platform.get("/patrols/statistics?month=2026-02").json()["rows"]
    for r in rows:
        assert r["planned"] == 51 == r["late"] + r["missed"] + r["on_time"]


def test_all_adapter_methods(platform):
    async def check():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=platform.app), base_url="http://testserver"
        ) as http:
            api = PlatformClient(http)
            assert len(await api.projects()) == 5
            assert (await api.project(2)).city == "武汉"
            s = dto.Scope(project_id=2, month="2026-01")
            assert len((await api.purchase_statistics(s)).rows) == 1
            assert (
                await api.purchase_details(dto.PurchaseQuery(status="paid", month="2026-01"))
            ).total == 55
            assert (await api.work_orders(dto.WorkQuery(status="open"))).total == 15
            assert (await api.alarms(dto.AlarmQuery(status="active"))).total == 15
            assert len((await api.work_statistics(s)).rows) == 1
            assert len((await api.patrol_statistics(s)).rows) == 1

    asyncio.run(check())


@pytest.mark.parametrize(
    "case,status", [("ok", 200), ("timeout", 504), ("error", 502), ("invalid", 502)]
)
def test_ai_integration(platform, case, status):
    calls = []

    def handle(req):
        assert (
            req.url.path == "/projects"
            and req.method == "GET"
            and "authorization" not in req.headers
        )
        if case == "timeout":
            raise httpx.ReadTimeout("private info")
        if case == "invalid":
            return httpx.Response(200, json={"wrong": "private info"})
        if case == "error":
            return httpx.Response(500, text="private info")
        return httpx.Response(200, json=platform.get("/projects").json())

    app = ai_app(
        Settings(_env_file=None, log_to_file=False),
        transport=httpx.MockTransport(calls.append),
        platform_transport=httpx.MockTransport(handle),
    )
    with TestClient(app) as client:
        r = client.get("/api/v1/platform/check")
        assert r.status_code == status
        if case == "ok":
            assert r.json() == {"connected": True, "project_count": 5}
        assert "private info" not in r.text
    assert not calls
