from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends, FastAPI, Path, Query, Request
from fastapi.responses import JSONResponse, RedirectResponse
from sqlalchemy import Connection
from sqlalchemy.exc import SQLAlchemyError
from starlette.middleware.trustedhost import TrustedHostMiddleware

import platform_contracts as dto
from mock_platform import services
from mock_platform.database import engine_for


def connection(request: Request):
    with request.app.state.engine.connect() as conn:
        yield conn


DB = Annotated[Connection, Depends(connection)]
Filters = Annotated[dto.Scope, Query()]


def create_app(engine=None):
    @asynccontextmanager
    async def lifespan(app):
        app.state.engine = engine if engine is not None else engine_for()
        try:
            yield
        finally:
            if engine is None:
                app.state.engine.dispose()

    app = FastAPI(
        title="智慧园区 · 模拟平台",
        version="0.1.0",
        lifespan=lifespan,
        description="全部为虚构数据。只读接口，金额单位为元。月份留空时查询整个快照。",
    )
    app.add_middleware(
        TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"]
    )

    @app.exception_handler(services.Missing)
    async def missing(request, exc):
        return JSONResponse({"detail": str(exc)}, status_code=404)

    @app.exception_handler(SQLAlchemyError)
    async def db_error(request, exc):
        return JSONResponse({"detail": "模拟数据库不可用，请检查初始化状态"}, status_code=503)

    @app.get("/", include_in_schema=False)
    def docs():
        return RedirectResponse("/docs")

    @app.get("/health", summary="数据库联通与快照覆盖日期")
    def health(db: DB) -> dto.Period:
        return services.period(db, dto.Scope())

    @app.get("/projects", summary="园区列表")
    def projects(db: DB) -> list[dto.Project]:
        return services.project_list(db)

    @app.get("/projects/{project_id}", summary="园区详情")
    def project(project_id: Annotated[int, Path(gt=0, le=2147483647)], db: DB) -> dto.Project:
        rows = services.project_list(db, project_id)
        if not rows:
            raise services.Missing("园区不存在")
        return rows[0]

    @app.get("/purchases/statistics", summary="按实付月份统计各园区采购支出，排除取消单")
    def purchase_stats(q: Filters, db: DB) -> dto.Summary[dto.PurchaseStats]:
        return services.summary(db, q, "purchase")

    @app.get("/purchases/details", summary="按下单月份查询采购单及明细")
    def purchases(q: Annotated[dto.PurchaseQuery, Query()], db: DB) -> dto.Page[dto.Purchase]:
        return services.details(db, q)

    @app.get("/devices/alarms", summary="按发生月份查询设备告警")
    def alarms(q: Annotated[dto.AlarmQuery, Query()], db: DB) -> dto.Page[dto.Alarm]:
        return services.details(db, q)

    @app.get("/work-orders/statistics", summary="按开单月份统计工单，超时和均时只计算完工单")
    def work_stats(q: Filters, db: DB) -> dto.Summary[dto.WorkStats]:
        return services.summary(db, q, "work")

    @app.get("/work-orders", summary="按开单月份查询维修工单")
    def work_orders(q: Annotated[dto.WorkQuery, Query()], db: DB) -> dto.Page[dto.WorkOrder]:
        return services.details(db, q)

    @app.get("/patrols/statistics", summary="按计划月份统计巡逻，迟到计入完成")
    def patrol_stats(q: Filters, db: DB) -> dto.Summary[dto.PatrolStats]:
        return services.summary(db, q, "patrol")

    return app


app = create_app()
