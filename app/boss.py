"""老板采购问答。仅允许查询服务端已授权的模拟园区。"""

import re
from decimal import ROUND_HALF_UP, Decimal

from fastapi import APIRouter, Request
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

import platform_contracts as dto
from app.integrations.base import PlatformError
from app.intent.graph import shanghai_today
from app.intent.normalize import ALL, MONTH_PATTERN, SPECIFIC_DATE, WRITE, compact, normalize
from app.intent.schema import Extraction, IntentRequest

router = APIRouter()
METRICS = {
    "total_amount": "实付金额",
    "paid_orders": "实付订单数",
    "yuan_per_m2": "每平方米支出",
    "yuan_per_employee": "人均支出",
}


class Context(BaseModel):
    model_config = ConfigDict(extra="forbid")
    month: str = Field(pattern=r"^20[0-9]{2}-(0[1-9]|1[0-2])$")
    project_id: int | None = Field(None, gt=0)


class Question(IntentRequest):
    context: Context | None = None


def money(value):
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def calculate(metric, amount, count, area, people):
    if metric == "paid_orders":
        return count, "笔"
    if metric == "yuan_per_m2":
        return amount / area, "元/㎡"
    if metric == "yuan_per_employee":
        return (amount / people if people else None), "元/人"
    return amount, "元"


def identify(text):
    if re.search("每平方米|每平米|每平方|每平|单位面积|㎡", text):
        return "yuan_per_m2"
    if "人均" in text:
        return "yuan_per_employee"
    if re.search("多少笔|几笔|订单数|多少单|几单", text):
        return "paid_orders"
    if re.search("花|多少钱|金额|支出|费用|成本|明细|订单|总额", text):
        return "total_amount"


async def parse(body, request, projects):
    text = compact(body.question)
    previous = body.context
    if previous and not MONTH_PATTERN.search(text) and not SPECIFIC_DATE.search(text):
        text = previous.month + " " + text
    if (
        previous
        and previous.project_id
        and re.search(
            "^(?:20[0-9]{2}-[0-9]{2} )?(?:那|再查)?(?:明细|展开订单|看看明细|列出订单)[？?]?$", text
        )
    ):
        park = next((p for p in projects if p.id == previous.project_id), None)
        if park:
            text += park.name
    metric = identify(text)
    if (
        metric
        and ("采购" in text or (previous and re.search("哪|明细|订单|人均|每平", text)))
        and not re.search("工单|告警|巡逻|巡更|预算|取消|退款|设备|工资|合同|营收|利润", text)
    ):
        op = "aggregate"
        if re.search("最高|最多|最大", text):
            op = "highest"
        elif re.search("最低|最少|最小", text):
            op = "lowest"
        elif re.search("各园区|分别|排名|对比", text):
            op = "by_project"
        raw = Extraction(intent="purchase_statistics", metric=metric, operation=op)
        return normalize(text, raw, projects, shanghai_today())
    state = await request.app.state.intent_graph.ainvoke({"question": text})
    return state["result"]


async def paid_details(client, pid, month, expected, amount):
    orders = []
    while len(orders) < expected:
        page = await client.purchase_details(
            dto.PurchaseQuery(
                project_id=pid,
                month=month,
                status="paid",
                date_basis="paid",
                limit=100,
                offset=len(orders),
            )
        )
        if page.total != expected or not page.items or page.offset != len(orders):
            raise PlatformError("purchase_reconciliation_failed")
        for order in page.items:
            if (
                order.project_id != pid
                or order.status != "paid"
                or not order.paid_on
                or order.paid_on.isoformat()[:7] != month
            ):
                raise PlatformError("purchase_reconciliation_failed")
            orders.append(order)
    if (
        len({o.id for o in orders}) != expected
        or len(orders) != expected
        or sum(o.amount_yuan for o in orders) != amount
    ):
        raise PlatformError("purchase_reconciliation_failed")
    return orders


@router.post("/api/v1/boss/ask", summary="老板采购问答、排名及付款核对", tags=["经营问答"])
async def ask(body: Question, request: Request):
    client = request.app.state.platform

    def reply(message, status="clarify", **fields):
        return JSONResponse(
            jsonable_encoder(
                dict(status=status, answer=message, request_id=request.state.request_id, **fields),
                custom_encoder={Decimal: str},
            )
        )

    text = compact(body.question)
    if WRITE.search(text) or re.search("删除|下单|付款给|执行|作废|转账", text):
        return reply("仅支持只读采购查询。", "unsupported")
    allowed = request.app.state.settings.boss_project_ids
    projects = [p for p in await client.projects() if allowed is None or p.id in allowed]
    if not projects or (
        body.context
        and body.context.project_id
        and body.context.project_id not in {p.id for p in projects}
    ):
        return reply("当前范围没有可访问的园区。", "forbidden")
    result = await parse(body, request, projects)
    if result.status != "ready":
        return reply(result.message or "请补充月份和园区。", result.status)
    if not result.month or result.route != "purchase" or result.status_filter == "cancelled":
        return reply("当前经营接口支持实付采购金额、笔数、单位成本和实付订单。", "unsupported")
    pid = result.project_id
    if pid is None and not ALL.search(text):
        return reply("请明确查询园区或全部园区。")
    targets = [p for p in projects if pid is None or p.id == pid]
    if not targets:
        return reply("园区超出可见范围。", "forbidden")
    month = result.month
    metric = "total_amount" if result.metric == "details" else result.metric
    rows = []
    amount = Decimal("0")
    count = area = people = 0
    for park in targets:
        stats = await client.purchase_statistics(dto.Scope(month=month, project_id=park.id))
        if (
            len(stats.rows) != 1
            or stats.rows[0].project_id != park.id
            or stats.start.isoformat()[:7] != month
            or stats.end.isoformat()[:7] != month
        ):
            raise PlatformError("purchase_invalid_scope")
        r = stats.rows[0]
        if r.area_m2 <= 0 or r.employee_count < 0:
            raise PlatformError("purchase_invalid_denominator")
        amount += r.paid_yuan
        count += r.paid_orders
        area += r.area_m2
        people += r.employee_count
        value, unit = calculate(metric, r.paid_yuan, r.paid_orders, r.area_m2, r.employee_count)
        if value is None:
            return reply("员工数为零，无法计算人均支出。")
        rows.append(
            dict(
                project_id=park.id,
                project_name=park.name,
                amount=money(r.paid_yuan),
                orders=r.paid_orders,
                area_m2=r.area_m2,
                employees=r.employee_count,
                value=value,
            )
        )
    rows.sort(key=lambda r: r["value"], reverse=result.operation != "lowest")
    for row in rows:
        row["value"] = money(row["value"])
    scope = targets[0].name if pid else f"全部授权园区（{len(rows)} 个）"
    answer = f"{month}，{scope}采购实付 {amount:,.2f} 元，共 {count} 笔。"
    if result.operation in ("highest", "lowest"):
        best = rows[0]["value"]
        winners = "、".join(r["project_name"] for r in rows if r["value"] == best)
        answer += f"{winners}{METRICS[metric]}{'最高' if result.operation == 'highest' else '最低'}，为 {best:,} {unit}。"
    elif metric.startswith("yuan"):
        avg, _ = calculate(metric, amount, count, area, people)
        answer += f"{METRICS[metric]}为 {money(avg):,} {unit}。"
    orders = []
    if pid or result.intent == "purchase_details":
        for row in rows:
            orders.extend(
                await paid_details(client, row["project_id"], month, row["orders"], row["amount"])
            )
    return reply(
        answer,
        "ready",
        month=month,
        scope=scope,
        amount=money(amount),
        paid_orders=count,
        start=stats.start,
        end=stats.end,
        rows=rows,
        orders=orders,
        metric=metric,
        unit=unit,
        context=Context(month=month, project_id=pid),
        source="模拟智慧平台 · 按付款日期，排除取消单",
    )
