"""Foreground demo launcher, with optional HTTPS forwarding of this app only."""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import webbrowser
from pathlib import Path
from urllib.request import ProxyHandler, build_opener

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
os.chdir(ROOT)
load_dotenv(ROOT / ".env")
BASE = "http://127.0.0.1:8136"
LOCAL = build_opener(ProxyHandler({}))
STATE = ROOT / "data"
STATE.mkdir(exist_ok=True)
children = []


def fetch(url):
    try:
        with LOCAL.open(url, timeout=2) as response:
            return json.load(response)
    except (OSError, ValueError):
        return {}


def healthy():
    answer = fetch(BASE + "/api/health")
    return answer.get("service") == "hi-study" and answer.get("database") == "ok"


def start(*argv, **kwargs):
    child = subprocess.Popen(argv, **kwargs)
    children.append(child)
    return child


def start_ai():
    if (
        os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434").rstrip("/")
        != "http://127.0.0.1:11434"
    ):
        return
    if fetch("http://127.0.0.1:11434/api/version").get("version"):
        return
    portable = os.getenv("HISTUDY_OLLAMA_HOME")
    if portable:
        home = Path(portable).resolve()
        exe = home / "ollama" / "ollama.exe"
        if not exe.is_file():
            raise SystemExit("未找到指定的 Ollama，请检查 HISTUDY_OLLAMA_HOME。")
        profile = home / "ollama" / "local-profile"
        profile.mkdir(exist_ok=True)
        env = dict(
            os.environ,
            OLLAMA_HOST="127.0.0.1:11434",
            OLLAMA_MODELS=str(home / "models"),
            OLLAMA_NO_CLOUD="1",
            OLLAMA_NUM_PARALLEL="1",
            HOME=str(profile),
            USERPROFILE=str(profile),
        )
    else:
        exe = shutil.which("ollama")
        if not exe:
            print("未发现 Ollama，可先使用中文规则或已配置的云端服务。")
            return
        env = dict(os.environ, OLLAMA_HOST="127.0.0.1:11434")
    start(str(exe), "serve", env=env)
    for _ in range(20):
        if fetch("http://127.0.0.1:11434/api/version").get("version"):
            return
        time.sleep(0.5)
    print("本地模型尚未就绪，请稍后刷新。")


def tunnel():
    if not healthy():
        raise SystemExit("自习室服务检查失败，未公开端口。")
    if not shutil.which("ssh"):
        raise SystemExit("需要 OpenSSH 客户端才能使用公网演示。")
    process = start(
        "ssh",
        "-T",
        "-o",
        "BatchMode=yes",
        "-o",
        "IdentitiesOnly=yes",
        "-o",
        "IdentityFile=none",
        "-o",
        "ServerAliveInterval=35",
        "-o",
        "ServerAliveCountMax=3",
        "-o",
        "ExitOnForwardFailure=yes",
        "-o",
        "ConnectTimeout=15",
        "-o",
        "StrictHostKeyChecking=accept-new",
        "-o",
        "UserKnownHostsFile=data/tunnel_hosts",
        "-R",
        "80:127.0.0.1:8136",
        "nokey@localhost.run",
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        errors="replace",
    )

    def read_urls():
        for line in process.stdout:
            match = re.search(r"https://[a-zA-Z0-9.-]+\.lhr\.life\b", line)
            if match:
                url = match.group()
                print("公网临时地址", url, flush=True)
                (STATE / "public_url.txt").write_text(url + "\n", encoding="utf-8")
            elif (
                "error" in line.lower()
                or "failed" in line.lower()
                or "denied" in line.lower()
            ):
                print(line.strip(), flush=True)

    threading.Thread(target=read_urls, daemon=True).start()
    return process


def main():
    parser = argparse.ArgumentParser(description="运行 Hi 自习室预约服务")
    parser.add_argument(
        "--public",
        action="store_true",
        help="允许 localhost.run 将此应用临时发布到公网",
    )
    parser.add_argument("--open", action="store_true", help="在默认浏览器打开本地页面")
    args = parser.parse_args()
    start_ai()
    if not healthy():
        if not (ROOT / os.getenv("TODO_DB", "data/todo.sqlite3")).exists():
            subprocess.run([sys.executable, "-m", "todo.seed"], check=True)
        web = start(
            sys.executable,
            "-m",
            "uvicorn",
            "todo.main:app",
            "--host",
            "127.0.0.1",
            "--port",
            "8136",
            "--no-proxy-headers",
            "--no-access-log",
            "--limit-concurrency",
            "48",
        )
        for _ in range(40):
            if web.poll() is not None:
                raise SystemExit("Web 服务启动失败，请检查端口和依赖。")
            if healthy():
                break
            time.sleep(0.3)
    if not healthy():
        raise SystemExit("本机服务未就绪。")
    print(
        "本机入口", BASE, "。请保持窗口开启，按 Ctrl+C 结束本次启动的进程。", flush=True
    )
    if args.open:
        webbrowser.open(BASE)
    public = tunnel() if args.public else None
    while children:
        time.sleep(3)
        if public and public.poll() is not None:
            raise SystemExit("隧道已断开，请检查网络后重新启动。")
        if not healthy():
            raise SystemExit("自习室服务已停止。")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
    finally:
        for child in reversed(children):
            if child.poll() is None:
                child.terminate()
                try:
                    child.wait(timeout=8)
                except subprocess.TimeoutExpired:
                    child.kill()
