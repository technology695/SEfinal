"""初始化数据库：先建库，再用 ORM 建表。

等价于在 phpMyAdmin 里整体执行 sql/schema.sql。
用法：激活 venv 后执行  python scripts/init_db.py
"""
import os
import sys

# 让 scripts/ 下的脚本能 import 到项目根目录的 app 包
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import create_engine, text

from app import create_app
from app.config import Config
from app.extensions import db

# 1) 先确保数据库存在
engine = create_engine(
    f"mysql+pymysql://{Config.DB_USER}:{Config.DB_PASSWORD}@{Config.DB_HOST}:{Config.DB_PORT}/"
    "?charset=utf8mb4"
)
with engine.connect() as conn:
    conn.execute(
        text(
            f"CREATE DATABASE IF NOT EXISTS `{Config.DB_NAME}` "
            "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
        )
    )
    conn.commit()

# 2) 再用 ORM 建表
app = create_app()
with app.app_context():
    db.create_all()
    print(f"数据库 {Config.DB_NAME} 及全部表已创建完成")
