"""HTTP 实现。只访问固定的 GET 路径，不转发模型密钥或数据库凭据。"""

import httpx
from pydantic import TypeAdapter

import platform_contracts as dto
from app.integrations.base import PlatformError


class PlatformClient:
    def __init__(self, http: httpx.AsyncClient):
        self.http = http

    async def _get[T](self, path: str, model: type[T], q: dto.Scope | None = None) -> T:
        params = q.model_dump(exclude_none=True) if q else {}
        try:
            res = await self.http.get(path, params=params)
        except httpx.TimeoutException:
            raise PlatformError("platform_timeout", 504) from None
        except httpx.RequestError:
            raise PlatformError("platform_unreachable", 503) from None
        if res.status_code == 404:
            raise PlatformError("platform_not_found", 404)
        if res.status_code == 422:
            raise PlatformError("platform_invalid_query", 422)
        if not res.is_success:
            raise PlatformError("platform_upstream_error", 502)
        try:
            return TypeAdapter(model).validate_json(res.content, strict=True)
        except ValueError:
            raise PlatformError("platform_invalid_response") from None

    async def projects(self) -> list[dto.Project]:
        return await self._get("/projects", list[dto.Project])

    async def project(self, project_id: int) -> dto.Project:
        if type(project_id) is not int or not 0 < project_id <= 2147483647:
            raise PlatformError("platform_invalid_query", 422)
        return await self._get(f"/projects/{project_id}", dto.Project)

    async def purchase_statistics(self, q: dto.Scope) -> dto.Summary[dto.PurchaseStats]:
        return await self._get("/purchases/statistics", dto.Summary[dto.PurchaseStats], q)

    async def purchase_details(self, q: dto.PurchaseQuery) -> dto.Page[dto.Purchase]:
        return await self._get("/purchases/details", dto.Page[dto.Purchase], q)

    async def alarms(self, q: dto.AlarmQuery) -> dto.Page[dto.Alarm]:
        return await self._get("/devices/alarms", dto.Page[dto.Alarm], q)

    async def work_statistics(self, q: dto.Scope) -> dto.Summary[dto.WorkStats]:
        return await self._get("/work-orders/statistics", dto.Summary[dto.WorkStats], q)

    async def work_orders(self, q: dto.WorkQuery) -> dto.Page[dto.WorkOrder]:
        return await self._get("/work-orders", dto.Page[dto.WorkOrder], q)

    async def patrol_statistics(self, q: dto.Scope) -> dto.Summary[dto.PatrolStats]:
        return await self._get("/patrols/statistics", dto.Summary[dto.PatrolStats], q)
