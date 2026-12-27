# 拾序 · FastAPI 待办工作台

专业实习项目。使用 Python 3.11、FastAPI、Uvicorn 和 SQLite，前后端同源。阶段 1 已完成应用入口和健康检查，后续逐步加入任务操作、自然语言助手、权限与数据交换。

## 快速开始

在仓库根目录运行以下命令。Windows 使用 PowerShell，macOS 或 Linux 将第二行换成 `source .venv/bin/activate`。

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
python -m uvicorn todo.main:app --host 127.0.0.1 --port 8126
```

访问 [本机应用](http://127.0.0.1:8126/) 和 [接口文档](http://127.0.0.1:8126/docs)。运行 `python -m pytest -q` 执行测试。阶段 1 的健康检查无需登录，仅在本机运行。

## 项目目录

| 路径 | 用途 |
| --- | --- |
| `todo/main.py` | 拾序应用入口与健康检查 |
| `tests/` | 测试用例 |
| `docs/evidence/` | 实测记录 |

## 阶段 1 · 初始化

使用仓库级的用户名和 GitCode 隐私邮箱。提交前用 `git status` 检查范围，通过 `git log --oneline` 查看各阶段记录。数据库、环境变量及私有测试账号均不入库。见 [健康检查](docs/evidence/01-health.json)。

[接口页面截图](docs/evidence/01-service.png)

## 阶段 2 · 数据库查看

启动时自动创建 SQLite 数据库与索引。API 支持新建、按编号查询、关键词与状态筛选、局部更新、删除。工作台可按日期和优先级筛选，并实时汇总。此版本使用隔离的本机演示用户，尚未加入鉴权，请勿对公网开放。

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

模型只提议结构化操作。后端负责字段检查、限定数据所属用户、调用与网页相同的任务函数。删除需要 5 分钟内二次确认，确认前若内容发生改变则拒绝执行。当前阶段仅供本机运行。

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
