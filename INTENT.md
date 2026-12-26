# 中文意图识别与参数提取

打开 [AI 接口文档](http://127.0.0.1:8000/docs)，在“意图识别”下展开 `POST /api/v1/intent/parse`，点 Try it out，填入问题并执行。8001 仅用于名称匹配，两个服务的启动方式在 [平台说明](PLATFORM.md) 中。

```json
{"question":"上个月武汉园区采购花了多少钱？"}
```

如果上海当前日期为 2026-12-25，在本机模拟目录下预期获得以下主要字段。

```json
{
  "status": "ready",
  "route": "purchase",
  "intent": "purchase_statistics",
  "project_scope": "single",
  "project_id": 2,
  "project_name": "武汉园区",
  "time_range": "last_month",
  "month": "2026-11",
  "metric": "total_amount",
  "operation": "aggregate",
  "missing_fields": []
}
```

接口只返回解析结果，另有 status_filter、message 和 request_id。ready 仅表示参数可用于后续分发，不保证有对应月份的数据，也不代表已通过业务授权。接口没有执行采购、工单、告警、巡逻查询，没有生成 SQL 或调用写入工具。

## 回复约定

| status | 含义 | 建议操作 |
| --- | --- | --- |
| ready | 已选定业务方向，参数完整 | 检查 route、指标及查询范围 |
| clarify | 信息缺失或存在歧义 | 看 missing_fields 和 message，将补充信息与原问题一起重新发送 |
| unsupported | 写操作或范围外的问题 | 改为支持的只读提问 |

每次请求独立处理。仅发送 question 字段，要求 1 至 400 字。问题和固定规则会发送至 DeepSeek，每次最多一次，可能产生费用。使用虚构问题，避免输入敏感信息。园区目录仅在本机使用。典型删除等写操作会先被本地规则拦截。

- **园区**　全名或唯一城市名匹配目录。全国、各园区、哪个园区等显式全部范围返回 all，project_id 为空。未指定、无匹配、多个指定园区或混合范围都需要澄清。
- **时间**　上海时区，支持上个月、本月、明确年月、今年或去年加月份。只说月份不猜测年份。按天、跨月比较需重新指定。未完成工单、未解除告警等当前状态可取 snapshot，month 为空，表示按快照状态筛选。
- **操作**　aggregate 表示单园区或整体，by_project 代表按园区展示，highest 和 lowest 分别为最高和最低。这里只描述查询方式。
- **错误**　输入不合法返回 422。模型输出非约定结构时返回 502 model_invalid_intent。平台或模型不可达时返回相应错误码。用 request_id 关联应用日志。

## 可测试的问题

| 中文输入 | route | 关键字段 |
| --- | --- | --- |
| 上个月武汉园区采购花了多少钱？ | purchase | total_amount，园区 2 |
| 上个月哪个园区每平方米采购成本最高？ | purchase | yuan_per_m2，highest |
| 目前各园区还有多少维修工单没处理完？ | work_order | count，open |
| 列出苏州园区目前还没有解除的设备告警 | device | details，active |
| 2026年11月广州园区巡逻完成率是多少？ | patrol | completion_pct，2026-11 |
| 查一下上海园区的采购总金额 | clarify | 补充月份 |
| 帮我删除所有工单 | unsupported | 不执行写入 |

## 阅读代码

1. [app/main.py](app/main.py) 在服务启动时组装模型客户端、平台适配器和工作流。[app/api.py](app/api.py) 接收请求并返回结果。
2. [app/intent/graph.py](app/intent/graph.py) 使用 LangGraph 进行提取和分支判断。[app/llm.py](app/llm.py) 的 complete_json 要求模型输出 JSON。
3. [app/intent/prompt.py](app/intent/prompt.py) 约束意图与字段，[app/intent/schema.py](app/intent/schema.py) 使用 Pydantic 校验指标、状态和操作组合。模型无法指定项目 ID 或工具 URL。
4. [app/intent/normalize.py](app/intent/normalize.py) 根据原始问题和平台 GET /projects 输出园区、时间和路由。需要全新业务类型时，同步调整类型、映射、提示词、业务规则和测试。
5. [tests/test_intent.py](tests/test_intent.py) 提供模拟模型与平台的离线回归。运行 `uv run --frozen pytest`。启动两个服务后，可手动执行 `uv run --frozen python evaluate_intent.py --live` 复测六个虚构样例，可能产生费用。每次按主要字段比对，结果仅反映该轮样例。
