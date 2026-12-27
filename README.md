# Hi 自习室

[代码与提交历史](https://gitcode.com/tmmmmmmm/shixu-todo) · [验收报告](docs/验收报告.pdf) · [功能演示](docs/evidence/) · [接口与数据库实测](docs/接口与数据库.md) · [公网部署](deploy/README.md)

Hi 自习室提供两层共 **48 个座位**。访客可以先看座位图、按日期和时段查空位。登录后可以预约、改签、签到、续时和离座，也可以让自习助手查座位、安排复习计划或从课程资料里提取任务。

![Hi 自习室两层选座与预约页面](docs/evidence/01-seats.png)

## 先试一次预约

1. 选择明天 14:00 至 16:00，切到二楼。A、B 分别对应一楼和二楼。每层 01–08 为临窗区，09–16 为开放区，17–20 为静音区，21–24 为专注区。
2. 点选可用的座位，核对日期、座号和时段后提交。也可以在自习助手里发送“二楼明天14:00到16:00临窗区有空位吗”，根据返回的空位继续发送“预约明天下午两点到四点的 B-03”。确认后到个人预约中核对记录。
3. 试着改签或取消预约。如果想演示签到，请在营业时间内预约当前时段。每天按北京时间 08:00–23:00 开放，最早可提前 15 分钟签到。
4. 发送“新增 整理线性代数错题”，再用返回的编号发送“完成 #1”。这里的 `1` 是示例学习计划编号。通过“查询已完成的任务”核对结果。

## 本地启动

需要 Python 3.11 和 Git。下面的命令在 Windows PowerShell 中执行。已有代码时直接进入项目根目录，跳过前两行。

```powershell
git clone https://gitcode.com/tmmmmmmm/shixu-todo.git
Set-Location shixu-todo
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m todo.seed
.\.venv\Scripts\python.exe tools/demo.py --open
```

浏览器访问 [Hi 自习室](http://127.0.0.1:8136/)。[接口文档](http://127.0.0.1:8136/docs) 可直接试调，[健康检查](http://127.0.0.1:8136/api/health) 同时检查座位表。需要临时公网访问时，把最后一行替换成 `.\.venv\Scripts\python.exe tools/demo.py --public --open`。连接成功后在本机 `data/public_url.txt` 查看临时地址。隧道关闭或电脑休眠后，原链接可能失效。

应用启动时自动建表并登记 48 个座位。`todo.seed` 额外写入演示预约、学习计划和三种角色的测试账号。首次生成的随机密码只保存在数据库同目录的 `accounts.txt`，默认路径为 `data/accounts.txt`。再次执行会保留已有账号。请单独向验收人提供所需账号，避免把账号文件、数据库或密钥放入截图、仓库和公开下载包。

| 测试用户 | 默认角色 | 可验证的操作 |
| --- | --- | --- |
| `student` | 会员 | 预约和管理自己的座位，编辑个人计划，使用助手与导入导出 |
| `reader` | 只读用户 | 查看座位和自己的计划，验证写入请求被拒绝 |
| `mentor` | 管理员 | 查看全部预约，设置清洁或暂停使用，管理用户角色和权限 |

## 自习助手与资料导入

在项目根目录按需复制 `.env.example` 为 `.env`，保留已有配置。修改配置后重启应用。通过 `GET /api/ai/status` 核对当前账号可用的服务。

- **本地模型** 使用 Ollama。安装后运行 `ollama pull qwen2.5:1.5b`，确认 `ollama list` 能看到该模型。默认服务地址为 `http://127.0.0.1:11434`。
- **云端模型** 通过兼容 Chat Completions 的服务调用。在本机设置 `CLOUD_BASE_URL`、`CLOUD_MODEL` 和 `CLOUD_API_KEY`。默认 `CLOUD_ADMIN_ONLY=1`，仅管理员可用。此次实测使用本地模型，未验证付费云端调用。
- **自动选择** 依次检查当前账号可用的云端、本地模型和中文规则。响应中的 `provider=rules` 表示执行了规则解析。显式指定模型时，调用失败会返回错误。
- **学习计划** 可直接导入 [CSV](examples/学习计划.csv) 或 [JSON](examples/学习计划.json)，并导出本人数据。也可向自习助手上传 [学习任务样例](examples/学习任务.txt)，要求提取学习任务，检查预览后确认导入。选择云端模型时，输入和附件内容可能发往相应服务，请使用脱敏资料。

## 实习阶段与验收

| 阶段 | 可复核内容 | 入口 |
| --- | --- | --- |
| 1 · Git 提交 | 项目初始化、依赖、启动方式和版本记录 | `git log --oneline --decorate` |
| 2 · SQLite | 选座、预约状态变化、学习计划增删改查 | [查询语句与数据表](docs/接口与数据库.md) |
| 3 · 1119 AI Chat | 自然语言查询、新增、更新和确认删除 | [计划会话测试](tests/test_chat.py) |
| 4 · 1126 Ollama 与 RBAC | 模型选择、令牌验证、角色授权和预约隔离 | [权限测试](tests/test_access.py) · [预约会话测试](tests/test_study_ai.py) |
| 5 · 1203 文件交换 | CSV、JSON 往返，附件提取、预览和确认 | [文件测试](tests/test_files.py) · [附件测试](tests/test_attachment.py) |
| 6 · 公网演示 | 本机服务、临时 HTTPS 隧道、运行检查及备选部署 | [部署说明](deploy/README.md) · [演示材料](docs/evidence/) |

在根目录运行 `.\.venv\Scripts\python.exe -m pytest -q` 复核测试。测试使用独立数据库。模型接口的自动化测试与实际 Ollama 调用分开记录，详见[实测说明](docs/接口与数据库.md)。

### 演示证据

[浏览器与 SQLite 逐步记录](docs/evidence/02-sqlite.json)覆盖预约、改签、签到、续时、离座、取消、学习计划增删改和清洁维护。记录通过隔离演示库和 sqlite3 命令行采集。页面使用[原创平面图和环境示意图](docs/视觉素材.md)。

[本地模型](docs/evidence/03-ollama.json)、[角色隔离](docs/evidence/04-permissions.json)和[文件往返](docs/evidence/05-files.json)来自独立的接口复核实验。启动本机 Ollama 并准备好模型后，在项目目录运行 `python tools/verify_study.py` 可重新生成这三份文件。脚本使用临时数据库。另见[自动化测试结果](docs/evidence/06-tests.txt)和[公网浏览器实测](docs/evidence/06-public.json)。

## 技术与目录

FastAPI 通过 Uvicorn 同时提供网页和 JSON 接口。浏览器使用 HTML、CSS 和原生 JavaScript。后端用 Pydantic 校验输入，SQLite 存储预约及个人计划，Argon2 处理密码，HTTPX 访问模型服务。

```text
todo/
  main.py             应用入口与启动建表
  rooms.py            座位、预约、签到与冲突检测
  study_ai.py         自习室会话与预约确认
  tasks.py            学习计划
  ai.py、chat.py      模型适配与计划操作
  access.py、guard.py 身份、权限及请求限制
  files.py            资料解析、导入和导出
  db.py、seed.py      SQLite 事务与演示数据
  static/             页面与静态资源
tools/demo.py         本机启动与临时公网演示
examples/             学习资料示例
tests/                自动化测试
docs/                 数据库核对方法及演示证据
deploy/               部署文档、容器配置与更新脚本
```
