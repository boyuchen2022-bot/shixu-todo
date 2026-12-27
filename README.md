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
