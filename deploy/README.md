# Hi 自习室部署与验收

## Windows 本机和临时公网入口

演示采用本机运行 FastAPI、SQLite 和 Ollama 的方式。网页与接口共用 `127.0.0.1:8136`。`tools/demo.py --public` 通过 OpenSSH 将 Web 端口转发到 localhost.run。隧道入口面向公网，演示时只使用测试资料，不要转发模型端口或公开账号文件。

先按[项目说明](../README.md)安装依赖并初始化演示数据。PowerShell 中从仓库根目录运行以下命令，首次使用时检查 `ssh.exe` 是否存在。

```powershell
Get-Command ssh.exe
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
.\.venv\Scripts\python.exe tools/demo.py --public --open
```

`--open` 打开本机网页。启动窗口打印临时 HTTPS 网址后，另开一个 PowerShell 窗口，进入相同目录执行检查。

```powershell
$local = 'http://127.0.0.1:8136'
$public = (Get-Content -LiteralPath .\data\public_url.txt -Raw).Trim().TrimEnd('/')
$public
Invoke-RestMethod "$local/api/health"
Invoke-RestMethod "$public/api/health"
(Invoke-RestMethod "$public/api/seats").seats.Count
```

两次健康检查都应返回 `{"service":"hi-study","status":"ok","database":"ok"}`，座位数应为 `48`。再用手机移动网络打开本次网址，选一个将来的空闲时段并预约。回到本机用同一账号重新查询个人记录，按[数据库核对步骤](../docs/接口与数据库.md)检查同一笔订单。

**临时入口的有效期取决于电脑和 SSH 进程。** 演示期间保持联网、电脑唤醒和终端运行。`data/public_url.txt` 只保存最近一次获取的地址，可能已经失效。隧道中断后重新运行启动命令，以新窗口输出和公网健康检查为准。按 Ctrl+C 结束本次启动的子进程，已在运行并被复用的进程需在原终端关闭。

### 配置与排查

| 配置 | 用途与检查方法 |
| --- | --- |
| `TODO_DB` | 默认 `data/todo.sqlite3`，相对路径从项目根目录计算。请保证运行账号能写入父目录。 |
| `OLLAMA_BASE_URL`、`OLLAMA_MODEL` | 默认 `http://127.0.0.1:11434` 和 `qwen2.5:1.5b`。先运行 `ollama pull qwen2.5:1.5b`，再检查 `ollama list`。 |
| `HISTUDY_OLLAMA_HOME` | 可选便携版根目录，内部应有 `ollama\ollama.exe` 和 `models\`。标准安装可留空并通过 PATH 查找。 |
| `CLOUD_BASE_URL`、`CLOUD_MODEL`、`CLOUD_API_KEY` | 只在本机填写服务商提供的 API 基址、模型名和密钥。程序会追加 `/chat/completions`。 |
| `CLOUD_ADMIN_ONLY` | 默认 `1`，普通用户仍可用本地模型或中文规则。 |

- 本机访问失败时检查 `Get-NetTCPConnection -LocalPort 8136` 和启动日志。启动器会复用已正常工作的 Hi 自习室服务。修改代码或 `.env` 后需重新启动原服务。
- 只需本机演示时去掉 `--public`。单独调试后端可运行 `.\.venv\Scripts\python.exe -m uvicorn todo.main:app --host 127.0.0.1 --port 8136 --no-proxy-headers`。
- 如果本机正常而公网失败，请检查 OpenSSH、网络连通性和隧道日志。检查 `/api/health` 返回值，避免把第三方提示页当成应用首页。
- 返回 `429` 时等一分钟再试。隧道用户可能共享同一来源地址。默认单进程每个来源每分钟可注册 10 次、登录 30 次，两个会话接口各 20 次。
- 用 `student` 测预约，`reader` 测只读，`mentor` 测管理权限。随机密码位于数据库同目录的 `accounts.txt`。不要在仓库、录屏或公网页面展示它，也不要上传 `.env`、会话令牌、SSH 凭据或数据库。

## 备选方案 · Linux 容器

以下命令供具备 Docker 和 Compose 的独立主机使用。容器部署和定时更新未纳入本次 Windows 公网演示。容器与本机服务占用同一端口，请择一运行。

```bash
test -f .env || cp .env.example .env
chmod 600 .env
docker compose -f deploy/compose.yaml config --quiet
docker build --target checks -f deploy/Dockerfile -t hi-study:checks .
docker run --rm --network none hi-study:checks
docker compose -f deploy/compose.yaml build web
docker compose -f deploy/compose.yaml run --rm --no-deps web python -m todo.seed
docker compose -f deploy/compose.yaml up -d --no-build
docker compose -f deploy/compose.yaml ps
curl -fsS http://127.0.0.1:8136/api/health
```

`web` 以 UID 10001 运行，宿主机 `127.0.0.1:8136` 映射到容器 `8000`。命名卷 `hi-study_todo-data` 挂载到 `/app/data`，其中保存数据库和测试账号。发布前使用 SQLite 备份功能或停服备份数据卷，保留可恢复副本。常规停机用 `docker compose -f deploy/compose.yaml stop`，保留数据卷。长期公网部署需另行配置反向代理、域名及 HTTPS。

Compose 覆盖 `TODO_DB` 和 `OLLAMA_BASE_URL`。容器会访问 `host.docker.internal:11434`。宿主机 Ollama 只监听回环地址时，容器可能连不上。可选用前面的本机方案，或在隔离网络中仅允许容器访问模型服务。

### 备选 Git 更新

[更新脚本](update.sh) 需要独立的受信任部署目录、运行正常的 Compose 服务，以及 Bash、Git、flock、curl、tar、Python 3 和 Docker。先为私有仓库配置非交互只读凭据。检出 `main`，确认工作区干净，并独立核对 `origin` 与批准的仓库地址完全一致。

```bash
export HISTUDY_TRUSTED_REMOTE='https://gitcode.com/tmmmmmmm/shixu-todo.git'
bash deploy/update.sh
```

脚本加锁并抓取远端 `main`，只接受快进提交。涉及 `deploy/`、`.dockerignore`、`.env` 或 `data/` 的变更需要手动复核。候选版本从 Git 归档构建，在禁网容器里运行测试，通过后替换服务并检查 HTTP 与数据库。成功后才快进工作目录。先手动验证，再按服务器需要用定时任务调用同一命令并传入相同环境变量。

若服务切换后检查失败，脚本会尝试恢复上一镜像。**镜像回退不会还原 SQLite 数据。** 如需手动恢复，先确认数据库与旧版本兼容，并核对 `hi-study:previous` 是目标镜像，再执行以下命令。

```bash
docker image tag hi-study:previous hi-study:current
docker compose -f deploy/compose.yaml up -d --no-build --no-deps --force-recreate web
curl -fsS http://127.0.0.1:8136/api/health
```
