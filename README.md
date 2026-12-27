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
