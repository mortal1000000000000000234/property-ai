"""平台 HTTP 合同，模拟服务和适配器共同依赖，不包含 ORM 或 HTTP 实现。"""

from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, PositiveInt


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Scope(Contract):
    project_id: PositiveInt | None = Field(
        None, le=2147483647, description="省略时查询全部模拟园区"
    )
    month: str | None = Field(
        None,
        pattern=r"^20[0-9]{2}-(0[1-9]|1[0-2])$",
        description="上海自然月 YYYY-MM，省略则覆盖整个快照",
    )


class PageQuery(Scope):
    limit: int = Field(20, ge=1, le=100)
    offset: int = Field(0, ge=0, le=1000000)


class PurchaseQuery(PageQuery):
    date_basis: Literal["ordered","paid"] = "ordered"
    status: Literal["paid", "cancelled"] | None = None


class AlarmQuery(PageQuery):
    status: Literal["active", "resolved"] | None = None


class WorkQuery(PageQuery):
    status: Literal["waiting", "working", "closed", "open"] | None = Field(
        None, description="open 包含 waiting 和 working"
    )


class Project(Contract):
    id: PositiveInt
    name: str
    city: str
    address: str
    area_m2: PositiveInt
    employee_count: int


class Period(Contract):
    start: date
    end: date


class Summary[T](Period):
    rows: list[T]


class Page[T](Period):
    total: int
    limit: int
    offset: int
    items: list[T]


class Row(Contract):
    project_id: int
    project_name: str


class PurchaseStats(Row):
    paid_orders: int
    paid_yuan: Decimal
    area_m2: int
    employee_count: int
    yuan_per_m2: Decimal
    yuan_per_employee: Decimal | None


class Item(Contract):
    product: str
    quantity: int
    unit_yuan: Decimal


class Purchase(Row):
    id: int
    ordered_on: date
    paid_on: date | None
    status: Literal["paid", "cancelled"]
    amount_yuan: Decimal
    items: list[Item]


class Alarm(Row):
    id: int
    device_id: int
    device_name: str
    description: str
    occurred_on: date
    status: Literal["active", "resolved"]


class WorkOrder(Row):
    id: int
    alarm_id: int
    assignee_id: int
    assignee_name: str
    opened_on: date
    status: Literal["waiting", "working", "closed"]
    sla_min: int
    duration_min: int | None


class WorkStats(Row):
    total: int
    waiting: int
    working: int
    open_count: int
    closed: int
    overdue_closed: int
    avg_closed_minutes: Decimal | None


class PatrolStats(Row):
    planned: int
    on_time: int
    late: int
    missed: int
    completion_pct: Decimal | None

