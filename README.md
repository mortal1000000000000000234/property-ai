# property-ai · 园区 AI

首次克隆请先在根目录执行以下命令构建前端，再启动服务。

~~~powershell
npm.cmd --prefix frontend ci
npm.cmd --prefix frontend run build
~~~

采购问答使用模拟平台，服务端 BOSS_PROJECT_IDS 可配置可见园区，例如 [2]。默认本地演示可查看所有园区。

# 园区 AI 服务 · Python 基础层

本项目包含 AI 服务（8000）和独立的模拟智慧平台（8001）。平台从本机 Docker PostgreSQL（55432）查询虚构数据。见 [模拟平台运行与接口说明](PLATFORM.md)。所有命令均在本目录执行。

## 园知 AI 前端

- 当前运行的旧版 API 可配合 [本地预览](http://127.0.0.1:5173/ui/) 使用。在项目目录双击 start-web.cmd 可重新启动预览，需保持 8000 和 8001 两个服务在线。
- 使用新版 start.cmd 启动后，[首页](http://127.0.0.1:8000/) 直接提供编译后的 Vue 页面。接口文档仍在 /docs。前端无需单独运行。
- 点击示例填入问题，Enter 发送，Shift + Enter 换行。每次请求独立发送至 DeepSeek，可能产生费用。解析结果可以复制或修改原问题，记录仅保存在当前浏览器标签页，最多 30 条。
- 源码位于 frontend/src。在本项目根目录执行 npm.cmd --prefix frontend ci 和 npm.cmd --prefix frontend run build 可重新构建。开发时使用 npm.cmd --prefix frontend run dev。页面调用同源 API，不读取服务端密钥。

## 开始使用

服务在运行时，直接打开 [接口文档](http://127.0.0.1:8000/docs) 或 [健康检查](http://127.0.0.1:8000/health)。同一端口只启动一个实例。3187 是独立的旧演示。

Windows 下可双击 `start.cmd`，或用 PowerShell 执行以下命令。运行中的终端用 Ctrl+C 退出。项目不自动注册开机服务。

```powershell
uv sync --frozen
uv run --frozen uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-access-log
```

如果后台已有服务，可用下面两条命令核实端口所属进程。确认命令行和可执行路径是本项目的 Uvicorn 实例后，再用任务管理器结束对应进程，避免误关其他 Python 服务。

```powershell
$ownerId = (Get-NetTCPConnection -State Listen -LocalPort 8000).OwningProcess
Get-CimInstance Win32_Process -Filter "ProcessId=$ownerId" | Select-Object ProcessId, ExecutablePath, CommandLine
```

## 服务检查

- **意图识别**　[POST /api/v1/intent/parse](http://127.0.0.1:8000/docs) 解析中文问题，返回业务路由、参数或追问提示。使用 DeepSeek 可能产生少量费用。查看 [测试示例和代码说明](INTENT.md)。

- **平台联调**　[GET /api/v1/platform/check](http://127.0.0.1:8000/api/v1/platform/check) 通过 HTTP 读取园区总数，无模型费用。详见 [平台模块](PLATFORM.md)。
- **本地检查**　GET /health 只报告进程状态、模型名称和是否有非空密钥。即使密钥错误或断网也可能返回 ok。
- **真实检查**　在 /docs 展开 POST /api/v1/model/check，点击 Try it out，填入 `{"confirm": true}`，点击 Execute。每次最多发送一条固定指令，限制回复为 16 个 token，不自动重试，可能产生少量费用。返回 verified 为 true 表示模型回复去除首尾空白后与 PONG 完全一致。没有业务问答接口。
- **请求追踪**　可用响应头 X-Request-ID 或响应体 request_id 在 logs/app.log 中查找相同编号。elapsed_ms 是图执行时间，日志记录整个 HTTP 请求时间。日志用 UTC 时间，每份 5 MiB，最多保留 3 份归档。

```powershell
Invoke-RestMethod 'http://127.0.0.1:8000/health'
# 下一行会调用真实模型
Invoke-RestMethod -Method Post -Uri 'http://127.0.0.1:8000/api/v1/model/check' -ContentType 'application/json' -Body '{"confirm":true}'
```

## 配置

启动读取系统环境变量，其次读取项目根目录的 .env，最后使用默认值。已有系统密钥可以跳过创建 .env。没有密钥时，可复制 .env.example 为 .env 并在本机填写。修改配置后重启服务。不要将密钥放入代码、聊天或仓库。

| 变量 | 默认值 | 用途 |
| --- | --- | --- |
| DEEPSEEK_API_KEY | 空 | 仅服务端调用时使用，缺少时返回 503 |
| DEEPSEEK_MODEL | deepseek-flash | 模型标识 |
| MODEL_TIMEOUT_SECONDS | 20 | 一次模型调用总超时，范围大于 0 且不超过 120 |
| LOG_LEVEL | INFO | DEBUG、INFO、WARNING、ERROR |
| LOG_TO_FILE | true | 关闭后仅向控制台写入应用日志 |

## 逐文件导读

| 文件 | 作用和依赖 |
| --- | --- |
| [.python-version](.python-version) | 指定 uv 使用 Python 3.12。 |
| [pyproject.toml](pyproject.toml) | 声明运行依赖与测试、格式化工具，设置 pytest 与 Ruff 规则。 |
| [uv.lock](uv.lock) | uv 生成的精确依赖版本与校验信息。项目使用官方 PyPI，运行脚本直接使用锁文件，不修改系统镜像设置。 |
| [.env.example](.env.example) | 配置模板，留空密钥。 |
| [.gitignore](.gitignore) | 排除密钥、虚拟环境、日志和工具缓存。 |
| [start.cmd](start.cmd) | 先切换到脚本目录，调用 uv 和 Uvicorn，加载 app.main 中的 app 对象。 |
| [app/__init__.py](app/__init__.py) | 标识 Python 包，导入包本身不发起网络请求。 |
| [app/config.py](app/config.py) | Settings 用 Pydantic 校验环境变量，密钥用 SecretStr 表示。 |
| [app/logs.py](app/logs.py) | 组装控制台、轮转文件和 JSON 格式器。只记录选定的运行字段。 |
| [app/main.py](app/main.py) | 应用装配入口。注册路由和中间件，在 lifespan 创建共享 HTTP 客户端并编译图，关停时关闭客户端和日志。将 ModelError 转为统一错误响应。 |
| [app/api.py](app/api.py) | 定义健康检查、模型测试和请求响应格式。确认参数通过才执行图。 |
| [app/graph.py](app/graph.py) | 定义图状态及调用、验证两个节点。节点依赖 Model 协议，无需理解供应商接口。 |
| [app/llm.py](app/llm.py) | 定义 Model 协议及 DeepSeek 异步实现。负责鉴权、请求、超时、提取文本和错误转换。 |
| [tests/test_foundation.py](tests/test_foundation.py) | 注入 HTTPX 模拟传输，测试真实路由、图和客户端逻辑，不请求外网。 |
| [README.md](README.md) | 本文，记录启动、调用、配置与验收。 |

运行生成的 .venv、logs/app.log、__pycache__、.pytest_cache 和 .ruff_cache 均可再生成，无需手改。

## 调用关系

```text
start.cmd → uv → Uvicorn → app/main.py
                              ├─ config.py → Settings
                              ├─ logs.py → 控制台与轮转文件
                              ├─ llm.py → DeepSeek(配置, 共享 HTTP 客户端)
                              └─ graph.py → 编译图并保存到 app.state

请求 → main.py 生成请求编号 → api.py
                              ├─ GET /health → 仅读取配置
                              └─ POST /api/v1/model/check
                                     ↓ confirm 为 true
                                  graph.ainvoke
                                     ↓
                                  call_model → llm.complete → DeepSeek
                                     ↓
                                  verify → 核验 PONG → 返回耗时与请求编号
异常 → ModelError → main.py 统一转换为 HTTP 状态码与错误代码
```

## 回归检查与排错

```powershell
uv run --frozen pytest
uv run --frozen ruff check app tests migrations mock_platform platform_contracts.py
uv run --frozen ruff format --check app tests migrations mock_platform platform_contracts.py
```

| 代码 | 检查方向 |
| --- | --- |
| model_not_configured / model_auth_failed | 环境变量未加载或密钥无效 |
| model_rate_limited / model_insufficient_balance | 限流或余额不足 |
| model_timeout / model_unreachable | 超时或网络不可用 |
| model_invalid_response / model_empty_response | 供应商返回格式或内容异常 |
| model_unexpected_reply | 调用成功但回复与预期不符 |
| model_upstream_error | 其他供应商错误，检查模型名和服务状态 |

本机开发版未做用户认证和按用户限流，confirm 仅用于避免误触。保持 127.0.0.1 监听，避免公开暴露付费接口。


