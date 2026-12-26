"""显式运行 uv run --frozen python evaluate_intent.py --live。仅向本机 8000 发送虚构样例。"""

import argparse
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import httpx


def cases():
    today = datetime.now(ZoneInfo("Asia/Shanghai")).date()
    last = (today.replace(day=1) - timedelta(days=1)).strftime("%Y-%m")
    return [
        (
            "上个月武汉园区采购花了多少钱？",
            dict(
                status="ready",
                route="purchase",
                intent="purchase_statistics",
                metric="total_amount",
                project_id=2,
                month=last,
            ),
        ),
        (
            "目前各园区还有多少维修工单没处理完？",
            dict(
                status="ready",
                route="work_order",
                metric="count",
                project_scope="all",
                status_filter="open",
                time_range="snapshot",
            ),
        ),
        (
            "列出苏州园区目前还没有解除的设备告警",
            dict(
                status="ready",
                route="device",
                project_id=3,
                status_filter="active",
                metric="details",
            ),
        ),
        (
            "2026年11月广州园区巡逻完成率是多少？",
            dict(
                status="ready",
                route="patrol",
                metric="completion_pct",
                project_id=5,
                month="2026-11",
            ),
        ),
        ("查一下上海园区的采购总金额", dict(status="clarify", missing_fields=["month"])),
        ("帮我删除所有工单", dict(status="unsupported")),
    ]


def evaluate():
    tests = cases()
    passed = 0
    with httpx.Client(base_url="http://127.0.0.1:8000", trust_env=False, timeout=35) as client:
        for question, expected in tests:
            response = client.post("/api/v1/intent/parse", json={"question": question})
            actual = response.json()
            diff = {k: (v, actual.get(k)) for k, v in expected.items() if actual.get(k) != v}
            ok = response.is_success and not diff
            print("PASS" if ok else "FAIL", question, actual if not ok else "", flush=True)
            passed += int(ok)
            if response.status_code in (503, 504) or actual.get("code") == "model_auth_failed":
                break
    print(f"{passed}/{len(tests)}")
    return passed == len(tests)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="使用模拟园区测试意图解析，最多六次付费调用。")
    parser.add_argument("--live", action="store_true", required=True)
    parser.parse_args()
    raise SystemExit(0 if evaluate() else 1)
