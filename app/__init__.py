"""Flask 应用工厂。"""
from flask import Flask

from app.config import Config
from app.extensions import db


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)

    db.init_app(app)

    # 注册模型（保证 db.create_all() 能识别所有表）
    from app import models  # noqa: F401

    from app.routes.main import bp as main_bp
    from app.routes.agent import bp as agent_bp
    from app.routes.crud import bp as crud_bp
    from app.routes.auth import bp as auth_bp
    from app.routes.auth import inject_current_user

    app.register_blueprint(main_bp)
    app.register_blueprint(agent_bp)
    app.register_blueprint(crud_bp)
    app.register_blueprint(auth_bp)

    # 模板里可用 current_user / ROLE_LABEL / ROLE_BADGE
    app.context_processor(inject_current_user)

    return app
