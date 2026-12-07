"""应用配置。

AI 后端有两种模式，通过 AI_PROVIDER 选择：

- ollama（默认）：本机 Ollama，OpenAI 兼容接口，不需要 API Key。
- deepseek：DeepSeek 云端 API，由 Flask 后端读取 DEEPSEEK_API_KEY 调用。

数据库默认指向 phpStudy 自带的 MySQL（root/root，库名 tutor_platform），
可通过环境变量覆盖：DB_HOST / DB_PORT / DB_USER / DB_PASSWORD / DB_NAME。
"""
import os
import secrets


def _env_bool(name, default=True):
    value = os.environ.get(name)
    if value is None or not value.strip():
        return default
    return value.strip().lower() not in ("0", "false", "no", "off")


class Config:
    # ---- AI 后端：ollama / deepseek ----
    AI_PROVIDER = (os.environ.get("AI_PROVIDER") or "ollama").strip().lower()
    if AI_PROVIDER not in ("ollama", "deepseek"):
        AI_PROVIDER = "ollama"

    DEEPSEEK_API_KEY = (os.environ.get("DEEPSEEK_API_KEY") or "").strip()
    DEEPSEEK_BASE_URL = (
        os.environ.get("DEEPSEEK_BASE_URL") or "https://api.deepseek.com"
    ).strip().rstrip("/")
    DEEPSEEK_DISABLE_THINKING = _env_bool("DEEPSEEK_DISABLE_THINKING", True)

    # 云端默认 30 秒；本地 CPU 推理默认放宽到 120 秒
    LLM_TIMEOUT = float(
        os.environ.get("LLM_TIMEOUT") or ("30" if AI_PROVIDER == "deepseek" else "120")
    )

    # 云端模式没有显式配置时生成随机值；容器部署应在 .env 固定一个值。
    SECRET_KEY = os.environ.get("SECRET_KEY") or (
        secrets.token_hex(32)
        if AI_PROVIDER == "deepseek"
        else "tutor-platform-dev-secret"
    )

    # ---- MySQL（phpStudy 默认账号 root / 密码 root）----
    DB_HOST = os.environ.get("DB_HOST", "127.0.0.1")
    DB_PORT = int(os.environ.get("DB_PORT", "3306"))
    DB_USER = os.environ.get("DB_USER", "root")
    DB_PASSWORD = os.environ.get("DB_PASSWORD", "root")
    DB_NAME = os.environ.get("DB_NAME", "tutor_platform")

    SQLALCHEMY_DATABASE_URI = os.environ.get("DATABASE_URL") or (
        f"mysql+pymysql://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}"
        "?charset=utf8mb4"
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True}

    # ---- 本地大模型（Ollama，OpenAI 兼容接口）----
    OLLAMA_BASE_URL = os.environ.get("OLLAMA_BASE_URL", "http://localhost:11434")
    LLM_MODEL = os.environ.get("LLM_MODEL") or (
        "deepseek-flash" if AI_PROVIDER == "deepseek" else "qwen2.5:1.5b"
    )

    # ---- 简历文件上传（PDF / Word）----
    UPLOAD_FOLDER = os.environ.get("UPLOAD_FOLDER", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "uploads"))
    RESUME_UPLOAD_DIR = os.path.join(UPLOAD_FOLDER, "resumes")
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 单文件上限 16MB
