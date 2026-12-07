"""应用配置。

数据库默认指向 phpStudy 自带的 MySQL（root/root，库名 tutor_platform），
可通过环境变量覆盖：DB_HOST / DB_PORT / DB_USER / DB_PASSWORD / DB_NAME。
"""
import os


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "tutor-platform-dev-secret")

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
    LLM_MODEL = os.environ.get("LLM_MODEL", "qwen2.5:1.5b")

    # ---- 简历文件上传（PDF / Word）----
    UPLOAD_FOLDER = os.environ.get("UPLOAD_FOLDER", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "uploads"))
    RESUME_UPLOAD_DIR = os.path.join(UPLOAD_FOLDER, "resumes")
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 单文件上限 16MB
