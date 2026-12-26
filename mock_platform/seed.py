"""首次写入模拟数据。再次运行保留原有快照，拒绝补写到不完整的库。"""

from calendar import monthrange
from datetime import date, datetime
from random import Random
from zoneinfo import ZoneInfo

import sqlalchemy as sa
from psycopg import sql

from mock_platform import models as m
from mock_platform.database import engine_for, password

PARKS = [("上海", 100000), ("武汉", 80000), ("苏州", 120000), ("成都", 160000), ("广州", 200000)]
CATEGORIES = ["消防泵", "道闸", "配电箱", "烟感探测器", "排水泵"]
FAULTS = ["压力异常", "启闭异常", "温度过高", "设备离线", "水位异常"]


def snapshot(today: date):
    rng = Random(7306)
    rows = {table: [] for table in m.metadata.sorted_tables}

    def add(table, **values):
        uid = len(rows[table]) + 1
        rows[table].append({"id": uid, **values})
        return uid

    for city, area in PARKS:
        pid = add(
            m.projects,
            name=city + "园区",
            city=city,
            address=city + "市示范物流路" + str(area // 1000) + "号",
            area_m2=area,
        )
        staff = []
        for i in range(20):
            role = "工程" if i < 8 else "安保" if i < 18 else "行政"
            staff.append(
                add(m.employees, project_id=pid, name=f"{city}{role}{i + 1:02d}", role=role)
            )
        devices = [
            add(
                m.devices,
                project_id=pid,
                name=f"{city}{CATEGORIES[i % 5]}-{i + 1:03d}",
                category=CATEGORIES[i % 5],
            )
            for i in range(100)
        ]
        for back in range(11, -1, -1):
            year, index = divmod(today.year * 12 + today.month - 1 - back, 12)
            month = index + 1
            days = today.day if back == 0 else monthrange(year, month)[1]

            def day(n, year=year, month=month, days=days):
                return date(year, month, min(n, days))

            for i in range(min(12, days)):
                when = day(i * 2 + 1 if days >= 23 else i + 1)
                cancelled = i == 5
                parts = [
                    ("消防器材", rng.randint(8, 24), rng.randint(30000, 81000)),
                    ("保洁耗材", rng.randint(30, 90), rng.randint(1200, 4300)),
                ]
                amount = sum(q * p for _, q, p in parts)
                oid = add(
                    m.orders,
                    project_id=pid,
                    ordered_on=when,
                    paid_on=None if cancelled else when,
                    status="cancelled" if cancelled else "paid",
                    amount_cents=amount,
                )
                for product, q, price in parts:
                    add(m.items, order_id=oid, product=product, quantity=q, unit_cents=price)

            for i in range(min(days, 12)):
                when = day(i + 1)
                idx = rng.randrange(100)
                state = ("waiting" if i == 0 else "working") if back == 0 and i < pid else "closed"
                aid = add(
                    m.alarms,
                    device_id=devices[idx],
                    occurred_on=when,
                    description=FAULTS[idx % 5],
                    status="resolved" if state == "closed" else "active",
                )
                add(
                    m.work,
                    alarm_id=aid,
                    assignee_id=staff[i % 8],
                    opened_on=when,
                    status=state,
                    duration_min=rng.randint(15, 210) if state == "closed" else None,
                    sla_min=120,
                )
            for i in range(days):
                for j, checkpoint in enumerate(["东门", "消防通道", "仓库"]):
                    state = rng.choices(["on_time", "late", "missed"], weights=[90, 7, 3])[0]
                    add(
                        m.patrols,
                        employee_id=staff[8 + (i + j) % 10],
                        planned_on=day(i + 1),
                        checkpoint=checkpoint,
                        status=state,
                    )
    return rows


def seed(engine, today):
    with engine.begin() as conn:
        if conn.dialect.name == "postgresql":
            conn.execute(sa.text("SELECT pg_advisory_xact_lock(31878001)"))
        counts = [
            conn.scalar(sa.select(sa.func.count()).select_from(t)) for t in m.metadata.sorted_tables
        ]
        if all(counts):
            return False
        if any(counts):
            raise RuntimeError("检测到已有部分数据，已停止，未覆盖原记录")
        for table, records in snapshot(today).items():
            conn.execute(table.insert(), records)
    return True


def grant_reader(engine):
    with engine.begin() as conn:
        if not conn.scalar(sa.text("SELECT 1 FROM pg_roles WHERE rolname='park_reader'")):
            stmt = sql.SQL("CREATE ROLE park_reader LOGIN PASSWORD {}").format(
                sql.Literal(password())
            )
            with conn.connection.driver_connection.cursor() as cursor:
                cursor.execute(stmt)
        conn.execute(sa.text("ALTER ROLE park_reader SET default_transaction_read_only = on"))
        conn.execute(sa.text("GRANT USAGE ON SCHEMA public TO park_reader"))
        for table in m.metadata.sorted_tables:
            conn.execute(sa.text(f"GRANT SELECT ON TABLE public.{table.name} TO park_reader"))


if __name__ == "__main__":
    engine = engine_for(owner=True)
    print(
        "Created demo snapshot"
        if seed(engine, datetime.now(ZoneInfo("Asia/Shanghai")).date())
        else "Kept existing snapshot"
    )
    grant_reader(engine)
    with engine_for().connect() as c:
        for t in m.metadata.sorted_tables:
            print(t.name, c.scalar(sa.select(sa.func.count()).select_from(t)))
