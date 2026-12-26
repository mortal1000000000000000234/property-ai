from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

Intent = Literal[
    "purchase_statistics",
    "purchase_details",
    "work_order_statistics",
    "work_order_list",
    "device_alarms",
    "patrol_statistics",
    "clarify",
    "unsupported",
]
Route = Literal["purchase", "work_order", "device", "patrol", "clarify", "unsupported"]
Operation = Literal["aggregate", "by_project", "highest", "lowest"]
Metric = Literal[
    "total_amount",
    "paid_orders",
    "yuan_per_m2",
    "yuan_per_employee",
    "count",
    "avg_closed_minutes",
    "overdue_closed",
    "completion_pct",
    "planned",
    "on_time",
    "late",
    "missed",
    "details",
]
Filter = Literal["paid", "cancelled", "waiting", "working", "open", "closed", "active", "resolved"]

# 只有下列组合可分发。统计取数与明细过滤分开。
CATALOG = {
    "purchase_statistics": (
        "purchase",
        ("total_amount", "paid_orders", "yuan_per_m2", "yuan_per_employee"),
        (),
    ),
    "purchase_details": ("purchase", ("details",), ("paid", "cancelled")),
    "work_order_statistics": (
        "work_order",
        ("count", "avg_closed_minutes", "overdue_closed"),
        ("open", "closed", "waiting", "working"),
    ),
    "work_order_list": ("work_order", ("details",), ("open", "closed", "waiting", "working")),
    "device_alarms": ("device", ("count", "details"), ("active", "resolved")),
    "patrol_statistics": ("patrol", ("completion_pct", "planned", "on_time", "late", "missed"), ()),
}


class IntentRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    question: str = Field(min_length=1, max_length=400, examples=["上个月武汉园区采购花了多少钱？"])


class Extraction(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)
    intent: Intent
    project_text: str | None = Field(None, min_length=1, max_length=80)
    time_text: str | None = Field(None, min_length=1, max_length=40)
    metric: Metric | None = None
    status_filter: Filter | None = None
    operation: Operation = "aggregate"

    @model_validator(mode="after")
    def check_combination(self):
        if self.intent in CATALOG:
            _, metrics, filters = CATALOG[self.intent]
            if self.metric and self.metric not in metrics:
                raise ValueError("metric does not match intent")
            if self.status_filter and self.status_filter not in filters:
                raise ValueError("invalid status for this intent")
            if self.metric == "details" and self.operation in ("highest", "lowest"):
                raise ValueError("details cannot be ranked")
            if self.metric in (
                "avg_closed_minutes",
                "overdue_closed",
            ) and self.status_filter not in (None, "closed"):
                raise ValueError("only completed orders have a duration")
        return self


class IntentResult(BaseModel):
    status: Literal["ready", "clarify", "unsupported"]
    route: Route
    intent: Intent
    metric: Metric | None = None
    operation: Operation | None = None
    status_filter: Filter | None = None
    project_scope: Literal["single", "all"] | None = None
    project_id: int | None = None
    project_name: str | None = None
    time_range: Literal["last_month", "current_month", "explicit_month", "snapshot"] | None = None
    month: str | None = None
    missing_fields: list[str] = Field(default_factory=list)
    message: str | None = None


class IntentResponse(IntentResult):
    request_id: str
