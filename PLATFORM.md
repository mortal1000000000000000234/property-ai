# 模拟智慧平台与 AI 只读客户端

## 三步验收

1. 打开 [平台健康检查](http://127.0.0.1:8001/health)，查看当前数据库快照的起止日期。接口返回的 end 包含当天。
2. 打开 [模拟平台接口文档](http://127.0.0.1:8001/docs)，或直接查看 [五个园区](http://127.0.0.1:8001/projects)、[尚未完成的工单](http://127.0.0.1:8001/work-orders?status=open)、[采购汇总](http://127.0.0.1:8001/purchases/statistics)。
3. 在 [AI 服务联调入口](http://127.0.0.1:8000/api/v1/platform/check) 确认 connected 为 true、project_count 为 5。该接口实际调用平台，不调用 DeepSeek。8000 的 /health 只检查 AI 服务本身。

## 启动和停止

需要先启动 Docker Desktop。Windows 在项目根目录运行以下脚本。端口已经有本项目在运行时，不用重复启动。

| 文件 | 运行时机 | 行为 |
| --- | --- | --- |
| [setup-platform.cmd](setup-platform.cmd) | 首次安装或数据库结构变更时 | 同步 uv.lock、准备凭据、启动 PostgreSQL、迁移、生成快照、授权并以只读身份核对记录数。 |
| [start-platform.cmd](start-platform.cmd) | 启动平台 | 确认数据库健康，启动本机 8001 服务。首次缺少凭据时会调用初始化脚本。 |
| [start.cmd](start.cmd) | 启动 AI 服务 | 在另一个窗口运行 8000 服务，平台不可用时模型检查仍可单独运行。 |

脚本内的 PyPI 地址仅在该窗口有效。终端前台服务用 Ctrl+C 退出。后台启动时可按 README 说明查端口所属进程，先核实命令行再关闭。以下命令只管理本项目的 PostgreSQL 并保留数据卷。

```powershell
docker compose --env-file .env.db ps
docker compose --env-file .env.db stop db
docker compose --env-file .env.db up -d --wait db
```

- Compose 项目为 property-ai-demo，使用 postgres:15。本机连接 127.0.0.1:55432，库名 park_demo，专用卷 property-ai-demo_park_data。
- park_owner 仅在迁移和初始化使用。平台服务使用 park_reader，只被授予 8 张表的 SELECT 权限。AI 服务只读取 HTTP 接口。
- .env.db 和 .env.reader 是本地自动生成的两个独立密码文件，由 .gitignore 排除。不要上传、删除或随源码发送。它们必须与保留的数据库卷配套。项目 .env 留给应用配置。
- 本机演示不包含用户登录和园区级授权。project_id 是筛选条件。生产接入前需要在服务端按登录身份约束可查范围。

## 业务接口

均使用 GET。除园区两个接口外，支持 project_id 和 month（YYYY-MM）。园区缺省代表全部园区，月份缺省代表整个快照。统计返回 start、end、rows。明细返回 start、end、total、items，按日期和编号倒序，limit 默认 20、最多 100，offset 从 0 开始。园区不存在或月份超出快照返回 404，参数错误返回 422。

| 路径 | 客户端方法 | 口径 |
| --- | --- | --- |
| /projects | projects | 园区、地址、面积和员工数 |
| /projects/{project_id} | project | 单个园区 |
| /purchases/statistics | purchase_statistics | 按实付月，排除取消单。单位面积成本按园区面积算，人均成本按快照员工数算 |
| /purchases/details | purchase_details | 按下单月，status 可选 paid、cancelled。每张订单包含商品、单价和数量 |
| /devices/alarms | alarms | 按发生月，status 可选 active、resolved |
| /work-orders/statistics | work_statistics | 按开单月，返回快照时点的状态分布。超时完工数按耗时超过 SLA 计算，平均耗时仅含已完工 |
| /work-orders | work_orders | 按开单月，status 可选 waiting、working、closed、open。open 为前两种之和 |
| /patrols/statistics | patrol_statistics | 按计划月，完成率为（准时 + 迟到）÷ 计划数 × 100 |

金额以分入库，接口以元返回十进制字符串。比例和均值保留两位小数。无记录的分组不生成虚构的零。每张模拟实付单当日付款，接真实平台后跨月付款需按实付日期对账。

## 代码与数据流

```text
8000 app/api.py
  → app/integrations/base.py 定义 Platform 协议
  → app/integrations/platform_client.py 调用固定 GET 路由，校验返回结构
  → 8001 mock_platform/main.py 校验参数
  → mock_platform/services.py 执行只读查询、汇总和分页
  → mock_platform/database.py 连接 PostgreSQL
```

- platform_contracts.py 集中定义请求参数和响应模型。两个服务共享数据约定，各自独立运行。AI 端可用环境变量 PLATFORM_BASE_URL 和 PLATFORM_TIMEOUT_SECONDS（默认 5 秒）指向兼容的服务。真实平台协议不同则在适配器中映射。
- mock_platform/models.py 定义 SQLAlchemy 表。alembic.ini 和 migrations/env.py 连接迁移环境，migrations/versions/0001_initial_platform.py 固化首版结构。migrations/script.py.mako 用于生成新版本。
- mock_platform/prepare_db.py 仅写入缺失的随机凭据文件。mock_platform/seed.py 用固定随机种子创建虚构数据，首次生成包含当前月在内的 12 个自然月，截至上海当日。已有完整快照时保留，部分表有记录且部分表为空时中止。快照不会每日自动更新。
- tests/test_platform.py 用内存 SQLite 和 HTTP 模拟传输进行回归，不碰运行中的数据库和付费模型。运行 `uv run --frozen pytest`。实际 PostgreSQL 的表结构比对可运行 `uv run --frozen alembic check`。

## 本次验收样例

本机首次生成于 2026-12-24。5 个园区、100 名员工、500 台设备、720 张采购单、1440 条采购明细、720 条设备告警、720 张工单、5370 条巡逻计划。新环境在不同日期初始化时数值可能改变。

[武汉 2026 年 11 月统计](http://127.0.0.1:8001/purchases/statistics?project_id=2&month=2026-11) 可与 [同期实付单](http://127.0.0.1:8001/purchases/details?project_id=2&month=2026-11&status=paid) 核对。11 笔共 116684.36 元，除以 80000 平方米后约为 1.46 元/㎡。未调用模型，尚未实现中文问答、Text2SQL 或业务写入。
