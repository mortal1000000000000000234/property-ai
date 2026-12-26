from collections import defaultdict
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import func, select

import platform_contracts as dto
from mock_platform.models import alarms, devices, employees, items, orders, patrols, projects, work

p, e, d, a, w, b, t = (
    table.c for table in (projects, employees, devices, alarms, work, orders, patrols)
)
project_fields = (p.id.label("project_id"), p.name.label("project_name"))
headcount = (
    select(func.count())
    .select_from(employees)
    .where(e.project_id == p.id)
    .correlate(projects)
    .scalar_subquery()
)


class Missing(LookupError):
    pass


def ratio(amount, denominator):
    if not denominator:
        return None
    return (Decimal(amount) / Decimal(denominator)).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )


def project_list(conn, project_id=None):
    query = select(projects, headcount.label("employee_count")).order_by(p.id)
    if project_id is not None:
        query = query.where(p.id == project_id)
    return conn.execute(query).mappings().all()


def period(conn, scope):
    if scope.project_id is not None and not conn.scalar(
        select(p.id).where(p.id == scope.project_id)
    ):
        raise Missing("园区不存在")
    start, end = conn.execute(select(func.min(t.planned_on), func.max(t.planned_on))).one()
    if not start:
        raise Missing("尚未生成快照")
    if scope.month:
        from calendar import monthrange

        first = date.fromisoformat(scope.month + "-01")
        last = first.replace(day=monthrange(first.year, first.month)[1])
        start, end = max(start, first), min(end, last)
        if start > end:
            raise Missing("该月份不在快照覆盖范围内")
    return {"start": start, "end": end}


def scoped(stmt, q, span, column):
    stmt = stmt.where(column.between(span["start"], span["end"]))
    return stmt.where(p.id == q.project_id) if q.project_id else stmt


def summary(conn, q, kind):
    span = period(conn, q)
    if kind == "purchase":
        dt = b.paid_on
        stmt = (
            select(
                *project_fields,
                p.area_m2,
                headcount.label("employee_count"),
                func.count().label("paid_orders"),
                func.sum(b.amount_cents).label("cents"),
            )
            .select_from(orders.join(projects))
            .where(b.status == "paid")
        )
    elif kind == "work":
        dt = w.opened_on
        stmt = select(
            *project_fields,
            func.count().label("total"),
            *(
                func.count().filter(w.status == s).label(s)
                for s in ["waiting", "working", "closed"]
            ),
            func.count()
            .filter(w.status == "closed", w.duration_min > w.sla_min)
            .label("overdue_closed"),
            func.sum(w.duration_min).label("minutes"),
        ).select_from(work.join(alarms).join(devices).join(projects))
    elif kind == "patrol":
        dt = t.planned_on
        stmt = select(
            *project_fields,
            func.count().label("planned"),
            *(func.count().filter(t.status == s).label(s) for s in ["on_time", "late", "missed"]),
        ).select_from(patrols.join(employees).join(projects))
    else:
        raise ValueError(kind)
    stmt = scoped(stmt, q, span, dt).group_by(p.id, p.name, p.area_m2).order_by(p.id)
    rows = []
    for record in conn.execute(stmt).mappings():
        row = dict(record)
        if kind == "purchase":
            paid = ratio(row.pop("cents"), 100)
            row.update(
                paid_yuan=paid,
                yuan_per_m2=ratio(paid, row["area_m2"]),
                yuan_per_employee=ratio(paid, row["employee_count"]),
            )
        elif kind == "work":
            row.update(
                open_count=row["waiting"] + row["working"],
                avg_closed_minutes=ratio(row.pop("minutes") or 0, row["closed"]),
            )
        else:
            row["completion_pct"] = ratio((row["on_time"] + row["late"]) * 100, row["planned"])
        rows.append(row)
    return {**span, "rows": rows}


def details(conn, q):
    span = period(conn, q)
    if isinstance(q, dto.PurchaseQuery):
        dt, pk, status = (b.paid_on if q.date_basis == "paid" else b.ordered_on), b.id, b.status
        stmt = select(
            *project_fields, b.id, b.ordered_on, b.paid_on, b.status, b.amount_cents
        ).select_from(orders.join(projects))
    elif isinstance(q, dto.AlarmQuery):
        dt, pk, status = a.occurred_on, a.id, a.status
        stmt = select(
            *project_fields,
            a.id,
            a.device_id,
            d.name.label("device_name"),
            a.description,
            a.occurred_on,
            a.status,
        ).select_from(alarms.join(devices).join(projects))
    else:
        dt, pk, status = w.opened_on, w.id, w.status
        stmt = select(*project_fields, work, e.name.label("assignee_name")).select_from(
            work.join(alarms).join(devices).join(projects).join(employees, w.assignee_id == e.id)
        )
    stmt = scoped(stmt, q, span, dt)
    if q.status:
        stmt = stmt.where(
            status.in_(["waiting", "working"]) if q.status == "open" else status == q.status
        )
    count = conn.scalar(select(func.count()).select_from(stmt.subquery()))
    page = stmt.order_by(dt.desc(), pk.desc()).offset(q.offset).limit(q.limit)
    records = [dict(row) for row in conn.execute(page).mappings()]
    if isinstance(q, dto.PurchaseQuery) and records:
        grouped = defaultdict(list)
        lines = (
            select(items)
            .where(items.c.order_id.in_([r["id"] for r in records]))
            .order_by(items.c.id)
        )
        for line in conn.execute(lines):
            grouped[line.order_id].append(
                dict(
                    product=line.product,
                    quantity=line.quantity,
                    unit_yuan=ratio(line.unit_cents, 100),
                )
            )
        for row in records:
            row.update(amount_yuan=ratio(row.pop("amount_cents"), 100), items=grouped[row["id"]])
    return {**span, "items": records, "total": count, "offset": q.offset, "limit": q.limit}
