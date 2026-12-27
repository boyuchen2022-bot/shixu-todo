# 拾序 · FastAPI 待办工作台

一个支持中文自然语言操作的多用户待办系统。可以从日历或列表管理任务、用聊天指令增删改查、上传会议记录提取任务、批量导入与导出数据。管理员可以调整成员角色和权限。页面与 API 同源，SQLite 持久化，不需要单独安装数据库服务。

[六阶段验收报告（PDF）](docs/验收报告.pdf) · [运行证据](docs/evidence/) · [导入样例](examples/)

![工作台](docs/evidence/04-home.png)

## 安装与启动

运行环境为 Python 3.11，使用 FastAPI、Uvicorn、Pydantic、SQLite、Argon2、HTTPX 和原生 HTML、CSS、JavaScript。模型可选 Ollama 或支持 OpenAI Chat Completions 的云服务。

在项目根目录用 PowerShell 执行以下命令。macOS 或 Linux 将第二行换成 `source .venv/bin/activate`。

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
python -m todo.seed
python -m uvicorn todo.main:app --host 127.0.0.1 --port 8126 --no-proxy-headers
```

- 打开 [本机工作台](http://127.0.0.1:8126/)、[API 文档](http://127.0.0.1:8126/docs) 或 [健康检查](http://127.0.0.1:8126/api/health)。Windows 如果不能激活虚拟环境，也可直接用 `.venv\Scripts\python.exe` 替换后续命令中的 `python`。
- 首次部署先执行一次 `python -m todo.seed`。三个测试账号分别为管理员 `mentor`、普通用户 `student`、只读访客 `reader`。随机密码仅保存在数据库同目录下的 `accounts.txt`。使用默认配置时路径为 `data/accounts.txt`。妥善保管，不上传到仓库。
- 运行 `python -m pytest -q` 执行测试，自动使用临时库。仅运行应用可安装 `requirements.txt`。
- 本地模型需要单独安装 [Ollama](https://ollama.com/)，启动服务后运行 `ollama pull qwen2.5:1.5b`。无密钥也能选择本地模型。没有安装模型时可以试用明确标注的中文规则模式。

## 目录

| 路径 | 用途 |
| --- | --- |
| `todo/main.py`、`todo/guard.py` | FastAPI 入口、限流及请求大小检查 |
| `todo/db.py`、`todo/tasks.py` | 建表、事务和待办操作 |
| `todo/access.py`、`todo/seed.py` | 密码、会话、角色权限与本机演示数据 |
| `todo/ai.py`、`todo/chat.py` | 模型适配、操作计划校验、授权与确认 |
| `todo/files.py`、`examples/` | CSV、JSON、聊天附件与示例文件 |
| `todo/static/` | 桌面与移动端界面、样式和插图 |
| `tests/` | 自动化测试 |
| `tools/demo.py`、`deploy/` | 演示启动器与可选 Linux 自动部署 |
| `docs/evidence/` | 分阶段截图、脱敏接口响应与数据库结果 |
| `data/`、`.env` | 本机运行数据和配置，Git 已忽略 |

## 配置与接口

按需复制 `.env.example` 为 `.env`，修改后重启服务。已有系统环境变量优先生效。

| 变量 | 含义 |
| --- | --- |
| `TODO_DB` | 默认 `data/todo.sqlite3`。首次启动自动建表，已有数据不覆盖 |
| `OLLAMA_BASE_URL`、`OLLAMA_MODEL` | 本机服务与模型名，默认 `http://127.0.0.1:11434` 和 `qwen2.5:1.5b` |
| `CLOUD_BASE_URL`、`CLOUD_MODEL`、`CLOUD_API_KEY` | 云端 API 基地址、模型与密钥。后端会追加 `/chat/completions` |
| `CLOUD_ADMIN_ONLY` | 默认 1，仅管理员可调用可能计费的云模型。设置 0 后所有拥有 AI 权限的账号都可用，公开注册时请保留默认值 |

使用 `POST /api/auth/register` 或 `POST /api/auth/login` 提交用户名和密码，登录后带上 `Authorization: Bearer <token>`。也可在 Swagger 页面点击 Authorize，粘贴登录返回的 token 值。

| 操作 | 接口 |
| --- | --- |
| 查看会话、退出 | GET /api/auth/me，POST /api/auth/logout |
| 创建与查询 | POST /api/todos，GET /api/todos?q=周报&completed=false |
| 单条查询、修改、删除 | GET、PATCH、DELETE /api/todos/{id} |
| 管理账号和角色 | GET /api/admin/users，PATCH /api/admin/users/{id}，GET /api/admin/roles，PUT /api/admin/roles/{role} |
| 模型状态和自然语言操作 | GET /api/ai/status，POST /api/chat，表单字段为 message、provider、file、confirm_token |
| 导入与导出 | POST /api/import，GET /api/export?format=csv 或 json |

## 阶段 1 · 初始化

[AtomGit 代码仓库](https://gitcode.com/tmmmmmmm/shixu-todo) 以 main 为默认分支。

使用仓库级的用户名和 GitCode 隐私邮箱。提交前用 `git status` 检查范围，通过 `git log --oneline` 查看各阶段记录。数据库、环境变量及私有测试账号均不入库。见 [健康检查](docs/evidence/01-health.json)。

[接口页面截图](docs/evidence/01-service.png)

## 阶段 2 · 数据库查看

启动时自动创建 SQLite 数据库与索引。API 支持新建、按编号查询、关键词与状态筛选、局部更新、删除。工作台可按日期和优先级筛选，并实时汇总。阶段 2 当时使用独立的本机演示库。请用阶段 6 完整版本部署。

实测对照（在测试库中操作同一条 #7 记录）

| 浏览器操作 | HTTP 返回 | sqlite3 只读查询 |
| --- | --- | --- |
| [新建](docs/evidence/02-insert.png) | POST /api/todos → 201 | completed = 0 |
| [勾选完成](docs/evidence/02-update.png) | PATCH /api/todos/7 → 200 | completed = 1 |
| [刷新后删除](docs/evidence/02-delete.png) | DELETE /api/todos/7 → 200 | 0 行 |

[原始接口响应与数据库查询记录](docs/evidence/02-sqlite.json)

```bash
sqlite3 -readonly -header -column data/todo.sqlite3 "SELECT id,title,completed,due_date FROM todos ORDER BY id DESC LIMIT 10;"
```

## 阶段 3 · 1119 AI Chat

- 云端使用 OpenAI 兼容的 Chat Completions API，复制 .env.example 为 .env 后填写 CLOUD_BASE_URL、CLOUD_MODEL 与 CLOUD_API_KEY，再重启服务。
- 本地可运行 `ollama pull qwen2.5:1.5b` 后启动 Ollama。默认连接 http://127.0.0.1:11434 。
- 自动模式优先使用已配置的云端，其次是本机 Ollama。两者都不可用时可使用标明的中文规则。显式选择模型时，连接或解析失败会显示错误。云端会收到本次指令与所附文件，避免上传隐私资料。
- 示例依次为「新增 明天提交周报」「查询未完成的任务」「完成 #1」「删除 #1」。请用页面显示的真实编号替换 #1。

模型只提议结构化操作。后端负责字段检查、限定数据所属用户、调用与网页相同的任务函数。删除需要 5 分钟内二次确认，确认前若内容发生改变则拒绝执行。

[聊天实测](docs/evidence/03-chat.png) · [删除确认](docs/evidence/03-confirm.png) · [模型与数据库对照](docs/evidence/03-model-db.json) · [Ollama 原始调用](docs/evidence/03-ollama.json)

## 阶段 4 · 1126 Ollama 与 RBAC

首次启动前可运行 `python -m todo.seed`，在本机生成三组独立随机密码与演示任务。仅在本机查看 `data/accounts.txt`，已有账号不覆盖。管理员 mentor 分配角色和权限，student 为普通用户，reader 默认为只读。自行注册默认为普通用户，注册接口拒绝指定角色。角色配置保存在数据库中，管理员也不能读取他人的待办。

密码使用 Argon2id 处理。登录后使用 24 小时有效的随机 Bearer Token，数据库只保存摘要，注销立即失效。每次请求都从数据库读取当前权限。AI 调用结束后会再次检查会话及权限。

[登录](docs/evidence/04-login.png) · [本地模型](docs/evidence/04-home.png) · [角色管理](docs/evidence/04-roles.png) · [访问控制结果](docs/evidence/04-permissions.json)

本阶段实测切换了 Ollama 原生接口与本机 OpenAI 兼容接口。后者用本地 /v1/chat/completions 验证请求协议，尚未向云端厂商发起真实计费调用。

## 阶段 5 · 1203 导入导出与附件

普通导入支持 UTF-8 CSV、JSON，每次最多 500 条且不超过 1 MiB，任一记录无效则整批不写入。导出范围为当前用户的全部记录。超过导入上限的大文件需要拆分。导出文件不含原始编号或账号字段，重复导入会追加记录。

聊天框可上传 TXT、Markdown、CSV、JSON，限 6000 字、最多 50 条任务。选择「分析附件」只返回分析，选择「提取任务并批量导入」会先给出预览。导入需同时拥有新增和导入权限。示例见 [examples](examples/)。

[文件操作](docs/evidence/05-file.png) · [模型分析](docs/evidence/05-analysis.png) · [批量预览](docs/evidence/05-preview.png) · [写入结果](docs/evidence/05-result.png) · [接口与数据库记录](docs/evidence/05-files.json)


## 阶段 6 · 公网部署与复测

本次实测采用 Windows 本机、Uvicorn、SQLite、Ollama 和 localhost.run HTTPS 隧道。服务只在本机 8126 端口监听，隧道仅转发这个端口。数据库、凭据文件、Ollama 接口不直接对公网提供服务。

1. 完成上方安装与演示账号初始化，确保命令行可使用 `ssh`。
2. 在项目根目录运行 `python tools/demo.py --public --open`。仅本地演示省略 `--public`。如果 8126 已运行拾序，启动器会复用服务。
3. 复制终端显示的最新地址，或读取 `data/public_url.txt`。在另一网络打开首页及 `/api/health`，注册一个测试账号，新增任务并刷新，确认仍能查询。通过浏览器进入 AI 助手，选本地模型后发送「查询未完成的任务」。
4. 保持电脑联网、进程和隧道运行。使用 Ctrl+C 退出本次启动的进程。免费域名可能轮换，重启后请以新地址为准。公网只用于短期演示，请使用专用测试密码和非敏感样例。部署期间限流按连接来源计数，透过同一本机隧道的访问共享额度。

实测地址和时间保存在 [公网 HTTP 记录](docs/evidence/06-public.json)。普通用户访问管理员接口返回 403。公网创建任务后经列表和刷新复查，系统可从 Ollama 获取指令并写入 SQLite。[公网桌面截图](docs/evidence/06-public.png) · [移动端截图](docs/evidence/06-mobile.png) · [自动测试](docs/evidence/06-tests.txt)

另提供 [Docker Compose 与 Git 自动更新](deploy/README.md)，含快进检查、测试、健康检查和镜像回退。本次 Windows 环境采用前台服务，未安装 Docker，也未启用定时更新。长期运行需准备稳定主机、固定域名与备份方案。

### 复核建议

- 使用 `student` 体验普通任务、AI 和数据交换，使用 `reader` 复核只读视图，再使用 `mentor` 修改角色并刷新验证。
- 证据使用独立测试数据库与演示账号，不同阶段的任务编号可以不同。服务端时间戳为 UTC，界面按本地日历显示日期。模型对相对日期按北京时间解析。
- 使用 `git log --oneline --reverse` 检查提交历史。若收到 Git bundle，可执行 `git clone 拾序.bundle shixu-todo` 还原带历史的项目，再按开头步骤运行。
