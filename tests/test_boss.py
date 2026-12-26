from fastapi.testclient import TestClient
from httpx import ASGITransport

from app.main import create_app
from mock_platform.main import app


def test_boss():
    with TestClient(app), TestClient(create_app(platform_transport=ASGITransport(app=app))) as c:

        def ask(q, ctx=None):
            r = c.post("/api/v1/boss/ask", json={"question": q, "context": ctx})
            assert r.status_code == 200, r.text
            return r.json()

        a = ask("2026年11月武汉园区采购花了多少钱？")
        assert a["amount"] == "116684.36" and len(a["orders"]) == 11
        b = ask("哪个园区每平方米花得最多？", a["context"])
        assert b["month"] == "2026-11" and len(b["rows"]) == 5
        assert b["rows"][0]["project_name"] == "武汉园区"


def test_scope_rechecked():
    from app.config import Settings

    with (
        TestClient(app),
        TestClient(
            create_app(Settings(boss_project_ids=[2]), platform_transport=ASGITransport(app=app))
        ) as c,
    ):
        path = "/api/v1/boss/ask"
        r = c.post(path, json={"question": "2026年11月全部园区采购花了多少钱？"}).json()
        assert [row["project_id"] for row in r["rows"]] == [2]
        denied = c.post(
            path, json={"question": "明细", "context": {"month": "2026-11", "project_id": 5}}
        ).json()
        assert denied["status"] == "forbidden" and "orders" not in denied
        assert c.post(path, json={"question": "采购", "project_ids": [1]}).status_code == 422
        assert c.post(path, json={"question": "删除采购订单"}).json()["status"] == "unsupported"
