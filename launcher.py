"""One-click local demo / container entry point."""
import os
import sys
import threading
import webbrowser
from pathlib import Path

def _default_data_dir() -> Path:
    """默认数据目录：优先 exe 同目录（绿色免安装），不可写时回退到用户本地目录。"""
    if getattr(sys, 'frozen', False):
        base = Path(sys.executable).resolve().parent
    else:
        base = Path(__file__).resolve().parent
    candidate = base / '家教平台运行数据'
    try:
        candidate.mkdir(parents=True, exist_ok=True)
        probe = candidate / '.write_test'
        probe.write_text('ok', encoding='utf-8')
        probe.unlink(missing_ok=True)
        return candidate
    except OSError:
        local = Path(os.environ.get('LOCALAPPDATA') or Path.home())
        return local / '家教平台运行数据'


container = os.environ.get('CONTAINER_MODE') == '1'
port = int(os.environ.get('TUTOR_PORT', '5000'))
host = os.environ.get('TUTOR_HOST') or ('0.0.0.0' if container else '127.0.0.1')
if not container:
    data_dir = os.environ.get('TUTOR_DATA_DIR')
    root = Path(data_dir) if data_dir else _default_data_dir()
    root.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault('TUTOR_DATA_DIR', str(root))
    os.environ.setdefault('DATABASE_URL', 'sqlite:///' + (root / 'tutor.db').as_posix())
    os.environ.setdefault('UPLOAD_FOLDER', str(root / 'uploads'))

from app import create_app
from app.extensions import db
from app.models import User
from scripts.seed_demo import seed
from scripts.expand_demo import expand_demo
from scripts.ensure_teacher1 import ensure_teacher1
from waitress import serve

app = create_app()
with app.app_context():
    db.create_all()
    if not User.query.first():
        seed()
        expand_demo()
        ensure_teacher1()
if not container:
    # 仅本地 Ollama 模式才在后台拉起本地服务；DeepSeek 模式不碰本机 Ollama。
    if str(app.config.get("AI_PROVIDER") or "ollama").lower() == "ollama":
        try:
            from app.agent import runtime as ai_runtime

            threading.Thread(target=ai_runtime.start_if_installed, daemon=True).start()
        except Exception:
            pass
    print(f'家教信息平台：http://127.0.0.1:{port}   关闭此窗口即可停止。', flush=True)
    if not os.environ.get('TUTOR_NO_BROWSER'):
        threading.Timer(1.5, lambda: webbrowser.open(f'http://127.0.0.1:{port}')).start()
serve(app, host=host, port=port)
