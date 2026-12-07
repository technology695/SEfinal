"""AI 本地运行时：Ollama 的自动检测、静默安装与模型拉取。

首次使用 AI 功能且本机没有可用运行时，前端调用 /api/agent/runtime/provision，
由本模块在后台线程完成「下载安装包 → 静默安装 → 启动服务 → 拉取模型」，
前端轮询 /api/agent/runtime/status 展示进度。

状态机：idle → checking → downloading → installing → starting → pulling_model → ready / failed
"""
import json
import os
import shutil
import subprocess
import threading
import time
from pathlib import Path

import requests

DEFAULT_BASE_URL = "http://127.0.0.1:11434"
DEFAULT_MODEL = "qwen2.5:1.5b"

# GitHub 直链优先（国内实测 ollama.com 常被墙），失败再回退官网
INSTALLER_URLS = (
    "https://github.com/ollama/ollama/releases/latest/download/OllamaSetup.exe",
    "https://ollama.com/download/OllamaSetup.exe",
)

_STATE = {
    "status": "idle",  # idle/checking/downloading/installing/starting/pulling_model/ready/failed
    "message": "",
    "progress": None,
    "error": "",
}
_lock = threading.Lock()
_worker = None
_EXE_CACHE = {"path": None, "ts": 0.0}


class AINotReady(RuntimeError):
    """本机 AI 运行时不可用（未安装 / 未启动 / 模型缺失 / 正在安装）。"""


# ---------------------------------------------------------------- 配置读取

def _provider():
    try:
        from flask import current_app

        value = str(current_app.config.get("AI_PROVIDER") or "ollama")
    except Exception:
        value = os.environ.get("AI_PROVIDER") or "ollama"
    return value.strip().lower()


def _base_url():
    try:
        from flask import current_app

        return str(current_app.config["OLLAMA_BASE_URL"]).rstrip("/")
    except Exception:
        return os.environ.get("OLLAMA_BASE_URL", DEFAULT_BASE_URL).rstrip("/")


def _deepseek_key():
    try:
        from flask import current_app

        return str(current_app.config.get("DEEPSEEK_API_KEY") or "").strip()
    except Exception:
        return str(os.environ.get("DEEPSEEK_API_KEY") or "").strip()


def _deepseek_base_url():
    try:
        from flask import current_app

        value = current_app.config.get("DEEPSEEK_BASE_URL")
    except Exception:
        value = os.environ.get("DEEPSEEK_BASE_URL")
    return str(value or "https://api.deepseek.com").rstrip("/")


def _model():
    try:
        from flask import current_app

        value = str(current_app.config.get("LLM_MODEL") or "").strip()
    except Exception:
        value = str(os.environ.get("LLM_MODEL") or "").strip()
    if value:
        return value
    return DEFAULT_MODEL if _provider() == "ollama" else ""


def _data_dir():
    """与 launcher 保持一致的数据目录，不依赖 app context。"""
    env = os.environ.get("TUTOR_DATA_DIR")
    if env:
        return Path(env)
    import sys

    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent / "家教平台运行数据"
    return Path(__file__).resolve().parents[2] / "家教平台运行数据"


def _preferred_install_dir():
    """安装目录固定放用户本地目录，避免中文/空格路径影响 Inno Setup 与 Ollama。"""
    local = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
    return Path(local) / "TutorPlatform" / "ollama"


def _installer_path():
    return _data_dir() / "ai_bootstrap" / "OllamaSetup.exe"


# ---------------------------------------------------------------- 探测

def _server_up():
    try:
        r = requests.get(_base_url() + "/api/version", timeout=2)
        return r.ok
    except Exception:
        return False


def _has_model():
    try:
        r = requests.get(_base_url() + "/api/tags", timeout=3)
        r.raise_for_status()
        names = [m.get("name", "") for m in r.json().get("models", [])]
    except Exception:
        return False
    want = _model()
    if want in names:
        return True
    if ":" not in want:
        return any(n.split(":")[0] == want for n in names)
    return False


def find_ollama_exe():
    """查找本机 ollama.exe：自定义目录 → 用户安装 → Program Files → PATH → 常见盘符。"""
    now = time.time()
    if now - _EXE_CACHE["ts"] < 10:
        return _EXE_CACHE["path"]

    candidates = []
    envp = os.environ.get("TUTOR_OLLAMA_EXE")
    if envp:
        candidates.append(Path(envp))
    candidates.append(_preferred_install_dir() / "ollama.exe")
    local = os.environ.get("LOCALAPPDATA")
    if local:
        candidates.append(Path(local) / "Programs" / "Ollama" / "ollama.exe")
    for var in ("ProgramFiles", "ProgramFiles(x86)"):
        p = os.environ.get(var)
        if p:
            candidates.append(Path(p) / "Ollama" / "ollama.exe")
    found_in_path = shutil.which("ollama")
    if found_in_path:
        candidates.append(Path(found_in_path))
    for drive in "CDEFGHIJ":
        candidates.append(Path(f"{drive}:\\Ollama\\ollama.exe"))
        candidates.append(Path(f"{drive}:\\ollama\\ollama.exe"))

    result = None
    for c in candidates:
        try:
            if c.is_file():
                result = c
                break
        except OSError:
            continue
    _EXE_CACHE.update(path=result, ts=now)
    return result


# ---------------------------------------------------------------- 安装 / 启动

def _set(status, message, progress=None, error=""):
    _STATE.update(status=status, message=message, progress=progress, error=error)


def _download_installer(dest: Path, timeout=(8, 120)):
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_name(dest.name + ".part")
    last_err = None
    for url in INSTALLER_URLS:
        try:
            _set("downloading", "正在连接下载服务器…", 0)
            with requests.get(url, stream=True, timeout=timeout) as r:
                r.raise_for_status()
                total = int(r.headers.get("Content-Length") or 0)
                done = 0
                with open(tmp, "wb") as f:
                    for chunk in r.iter_content(chunk_size=1024 * 1024):
                        if not chunk:
                            continue
                        f.write(chunk)
                        done += len(chunk)
                        mb = done // (1024 * 1024)
                        if total:
                            pct = int(done * 100 / total)
                            _set("downloading", f"正在下载 Ollama 安装包… {mb}MB / {total // (1024 * 1024)}MB", pct)
                        else:
                            _set("downloading", f"正在下载 Ollama 安装包… {mb}MB", None)
            tmp.replace(dest)
            return dest
        except Exception as e:  # 换下一个下载源
            last_err = e
            try:
                tmp.unlink(missing_ok=True)
            except OSError:
                pass
    raise RuntimeError(f"下载 Ollama 安装包失败：{last_err}")


def _install(installer: Path):
    _set("installing", "正在静默安装 Ollama…")
    # Inno Setup 参数：路径用双引号包裹，避免用户名含空格时解析错误
    cmd = (
        f'"{installer}" /VERYSILENT /NORESTART /SUPPRESSMSGBOXES /CLOSEAPPLICATIONS '
        f'/DIR="{_preferred_install_dir()}"'
    )
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    proc = subprocess.run(cmd, timeout=1800, creationflags=flags)
    if proc.returncode != 0:
        raise RuntimeError(f"Ollama 安装程序返回错误码 {proc.returncode}")
    _EXE_CACHE["ts"] = 0.0  # 安装后强制重新查找


def _start_server(exe: Path, wait=60):
    env = dict(os.environ)
    flags = getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(subprocess, "CREATE_NO_WINDOW", 0)
    subprocess.Popen(
        [str(exe), "serve"],
        env=env,
        creationflags=flags,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        stdin=subprocess.DEVNULL,
    )
    deadline = time.time() + wait
    while time.time() < deadline:
        if _server_up():
            return True
        time.sleep(0.5)
    return False


def _pull_model():
    url = _base_url() + "/api/pull"
    with requests.post(url, json={"model": _model(), "stream": True}, stream=True, timeout=(10, 900)) as r:
        r.raise_for_status()
        for line in r.iter_lines():
            if not line:
                continue
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                continue
            if obj.get("error"):
                raise RuntimeError(obj["error"])
            status = obj.get("status") or ""
            total = obj.get("total") or 0
            completed = obj.get("completed") or 0
            if total:
                pct = int(completed * 100 / total)
                _set("pulling_model", f"正在下载模型 {_model()}… {completed // (1024 * 1024)}MB / {total // (1024 * 1024)}MB", pct)
            else:
                _set("pulling_model", f"正在准备模型 {_model()}…（{status}）")
            if status == "success":
                return


# ---------------------------------------------------------------- 对外接口

def provision():
    """启动后台安装线程。已在运行时返回 False。云端模式不支持本地安装。"""
    if _provider() == "deepseek":
        return False
    global _worker
    with _lock:
        if _worker is not None and _worker.is_alive():
            return False
        _worker = threading.Thread(target=_provision_worker, name="ai-provision", daemon=True)
        _worker.start()
        return True


def _provision_worker():
    try:
        _set("checking", "正在检查本机 AI 组件…")
        if not _server_up():
            exe = find_ollama_exe()
            if exe is None:
                installer = _download_installer(_installer_path())
                _install(installer)
                try:
                    installer.unlink()
                except OSError:
                    pass
                exe = find_ollama_exe()
                if exe is None:
                    raise RuntimeError("Ollama 安装完成，但未找到 ollama.exe")
            _set("starting", "正在启动 Ollama 服务…")
            if not _start_server(exe, wait=90):
                raise RuntimeError("Ollama 服务启动超时，请检查防火墙或手动运行 ollama serve")
        if not _has_model():
            _set("pulling_model", f"正在下载模型 {_model()}（约 1GB）…", 0)
            _pull_model()
        _set("ready", "AI 组件已就绪", 100)
    except Exception as e:
        _set("failed", "", error=str(e) or e.__class__.__name__)


def snapshot():
    """给前端的状态快照（含实时探测）。"""
    if _provider() == "deepseek":
        key_ready = bool(_deepseek_key())
        return {
            "provider": "deepseek",
            "status": "ready" if key_ready else "failed",
            "message": "DeepSeek 云端服务已就绪" if key_ready else "",
            "progress": 100 if key_ready else None,
            "error": "" if key_ready else "未配置 DeepSeek API Key，请联系管理员。",
            "ready": key_ready,
            "server_up": False,
            "model": _model(),
            "model_installed": key_ready,
            "base_url": _deepseek_base_url(),
            "ollama_exe": "",
            "install_supported": False,
        }

    server = _server_up()
    model_ok = _has_model() if server else False
    ready = server and model_ok
    st = dict(_STATE)
    st.update(
        server_up=server,
        model=_model(),
        model_installed=model_ok,
        ready=ready,
        base_url=_base_url(),
        ollama_exe=str(find_ollama_exe() or ""),
        provider="ollama",
        install_supported=True,
    )
    if ready and st["status"] != "ready":
        st["status"] = "ready"
        st["message"] = "AI 组件已就绪"
        st["progress"] = 100
        st["error"] = ""
    return st


def ensure_ready():
    """请求前调用：不可用则抛 AINotReady；可用则静默启动已安装的服务。"""
    if _provider() == "deepseek":
        if _deepseek_key() and _model():
            return
        raise AINotReady("未配置 DeepSeek API Key，请联系管理员配置。")

    status = _STATE["status"]
    if status in ("checking", "downloading", "installing", "starting", "pulling_model"):
        p = _STATE.get("progress")
        suffix = f"（{p}%）" if p is not None else ""
        raise AINotReady("AI 组件正在准备中" + suffix + "，请稍候再试")
    if _server_up():
        if _has_model():
            return
        raise AINotReady("检测到 Ollama，但模型尚未下载。请在 AI 页面点击「安装 AI 组件」自动下载模型。")
    exe = find_ollama_exe()
    if exe is not None and _start_server(exe, wait=15):
        if _has_model():
            return
        raise AINotReady("检测到 Ollama，但模型尚未下载。请在 AI 页面点击「安装 AI 组件」自动下载模型。")
    raise AINotReady(
        "本机未检测到 AI 组件（Ollama）。请在 AI 页面点击「安装 AI 组件」，程序会自动下载并安装，无需手动配置。"
    )


def start_if_installed():
    """启动时调用：本机已装 Ollama 就顺手拉起服务，不影响主流程。"""
    if _provider() == "deepseek":
        return False
    try:
        if _server_up():
            return True
        exe = find_ollama_exe()
        if exe is None:
            return False
        return _start_server(exe, wait=20)
    except Exception:
        return False
