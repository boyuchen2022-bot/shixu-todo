# 拾序的容器部署与自动更新

这是一套可选的 Linux 部署方案。使用 Docker Engine 和 Compose v2，在一台专用主机上运行单个 FastAPI 容器。以下命令都从仓库根目录执行。

## 第一次启动

```bash
umask 077
test -f .env || cp .env.example .env
# 按需编辑 .env 中的模型名称和云端配置，再继续
docker compose -f deploy/compose.yaml config --quiet
docker build --target checks -f deploy/Dockerfile -t shixu-todo:checks .
docker run --rm --network none shixu-todo:checks
docker compose -f deploy/compose.yaml build web
docker compose -f deploy/compose.yaml run --rm --no-deps web python -m todo.seed
docker compose -f deploy/compose.yaml up -d --no-build
docker compose -f deploy/compose.yaml ps
curl -fsS http://127.0.0.1:8126/api/health
```

健康检查应返回 `status` 和 `database` 均为 `ok`。浏览器打开 <http://127.0.0.1:8126/> 登录并新增任务，重启容器后再确认任务仍在。仅在私密终端运行下列命令读取首次初始化的随机账号密码，勿放入截图、日志或 Git。

```bash
docker compose -f deploy/compose.yaml exec web cat /app/data/accounts.txt
```

镜像基于 Debian Bookworm 的 Python 3.11 slim，服务使用 UID 10001 运行。命名卷 `shixu_todo-data` 挂载到 `/app/data`，存放 SQLite 和测试账号文件。Compose 在运行时注入根目录的 `.env`，并固定库路径为 `/app/data/todo.sqlite3`。镜像构建上下文排除了本地数据、密钥和环境文件。不要使用 `docker compose down -v`，该命令会删除数据卷。

## Ollama 和公网入口

容器内使用 `http://host.docker.internal:11434` 访问宿主机上的 Ollama。先拉取 `.env` 中配置的模型，再从容器检查可达性。

```bash
docker compose -f deploy/compose.yaml exec -T web python -c "import httpx; r=httpx.get('http://host.docker.internal:11434/api/tags', timeout=5); r.raise_for_status(); print([m['name'] for m in r.json()['models']])"
```

Linux 上仅监听宿主机 `127.0.0.1` 的 Ollama 通常无法通过 Docker 网关访问。可将 Ollama 的监听地址设为宿主机的 Docker 网桥地址，并用防火墙只允许本项目的容器网络访问该端口。不要把模型接口开放到公网。

应用端口仅绑定 `127.0.0.1:8126`。需要公网访问时，在同一宿主机上配置带 HTTPS 的反向代理或隧道，目标为 `http://127.0.0.1:8126`。从外网检查首页、登录和 `/api/health`。查看错误可用 `docker compose -f deploy/compose.yaml logs --tail 80 web`。

## 可选的 Git 定时更新

只对有写入权限控制、已审核的 `main` 分支启用。更新会执行仓库中的构建和测试代码，并将运行环境提供给新版本。请使用独立的部署克隆和受信任的只读拉取凭据，避免多人共用部署目录。主机需有 Bash、Git、Docker Compose、Python 3、curl、tar 和 flock。首次启动并验证正常后，先手动运行一次。

```bash
export SHIXU_TRUSTED_REMOTE='https://gitcode.com/tmmmmmmm/shixu-todo.git'
bash deploy/update.sh
```

核对 `git remote get-url origin` 与批准的地址完全一致。确认后自行用 `crontab -e` 加入以下内容，将 `/srv/shixu` 替换为实际部署目录。脚本没有安装定时任务的行为。

```cron
PATH=/usr/local/bin:/usr/bin:/bin
SHIXU_TRUSTED_REMOTE=https://gitcode.com/tmmmmmmm/shixu-todo.git
*/10 * * * * /bin/bash /srv/shixu/deploy/update.sh
```

每轮更新会加锁，检查远端、分支、工作区和快进条件。部署配置有改动、分支分叉或存在本地修改时会停止，等待人工处理。候选版本从 Git 导出到临时目录，在隔离容器中离线运行测试，测试通过才构建运行镜像并短暂重建服务。只有实际访问本机 HTTP 接口确认应用和数据库健康后，脚本才执行快进合并。

新容器启动、健康检查或快进合并失败时，脚本会重新部署旧镜像并再次检查健康状态。**镜像回退不会恢复数据库**。涉及表结构或不向后兼容的数据变化时，先暂停定时任务，用 SQLite 在线备份或停服备份整个卷，验证恢复流程后再手动发布。

如自动回退失败，检查日志并确认数据库与旧版兼容，再手动恢复。

```bash
docker image tag shixu-todo:previous shixu-todo:current
docker compose -f deploy/compose.yaml up -d --no-build --force-recreate web
curl -fsS http://127.0.0.1:8126/api/health
```
