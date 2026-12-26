"""八张业务表。金额以分存储，业务日使用上海本地日期。"""

import sqlalchemy as sa

metadata = sa.MetaData()
C = sa.Column
Integer = sa.Integer
S = sa.String


def pk():
    return C("id", Integer, primary_key=True, autoincrement=False)


def ref(name, table):
    return C(name, Integer, sa.ForeignKey(f"{table}.id"), nullable=False, index=True)


def project():
    return ref("project_id", "projects")


def date_column(name):
    return C(name, sa.Date, nullable=False, index=True)


projects = sa.Table(
    "projects",
    metadata,
    pk(),
    C("name", S(80), unique=True, nullable=False),
    C("city", S(40), nullable=False),
    C("address", S(160), nullable=False),
    C("area_m2", Integer, nullable=False),
    sa.CheckConstraint("area_m2>0"),
)
employees = sa.Table(
    "employees",
    metadata,
    pk(),
    project(),
    C("name", S(40), nullable=False),
    C("role", S(32), nullable=False),
)
orders = sa.Table(
    "purchase_orders",
    metadata,
    pk(),
    project(),
    date_column("ordered_on"),
    C("paid_on", sa.Date, index=True),
    C("amount_cents", Integer, nullable=False),
    C("status", S(20), nullable=False),
    sa.CheckConstraint("amount_cents>=0"),
    sa.CheckConstraint(
        "(status='paid' AND paid_on IS NOT NULL AND paid_on>=ordered_on) OR (status='cancelled' AND paid_on IS NULL)"
    ),
)
items = sa.Table(
    "purchase_items",
    metadata,
    pk(),
    ref("order_id", "purchase_orders"),
    C("product", S(80), nullable=False),
    C("quantity", Integer, nullable=False),
    C("unit_cents", Integer, nullable=False),
    sa.CheckConstraint("quantity>0 AND unit_cents>=0"),
)
devices = sa.Table(
    "devices",
    metadata,
    pk(),
    project(),
    C("name", S(80), nullable=False),
    C("category", S(40), nullable=False),
)
alarms = sa.Table(
    "device_alarms",
    metadata,
    pk(),
    ref("device_id", "devices"),
    date_column("occurred_on"),
    C("description", S(100), nullable=False),
    C("status", S(20), nullable=False),
    sa.CheckConstraint("status IN ('active','resolved')"),
)
work = sa.Table(
    "work_orders",
    metadata,
    pk(),
    ref("alarm_id", "device_alarms"),
    ref("assignee_id", "employees"),
    date_column("opened_on"),
    C("status", S(20), nullable=False),
    C("duration_min", Integer),
    C("sla_min", Integer, nullable=False),
    sa.CheckConstraint("sla_min>0"),
    sa.CheckConstraint(
        "(status='closed' AND duration_min IS NOT NULL AND duration_min>=0) OR (status IN ('waiting','working') AND duration_min IS NULL)"
    ),
)
patrols = sa.Table(
    "patrol_records",
    metadata,
    pk(),
    ref("employee_id", "employees"),
    date_column("planned_on"),
    C("checkpoint", S(80), nullable=False),
    C("status", S(20), nullable=False),
    sa.CheckConstraint("status IN ('on_time','late','missed')"),
)
