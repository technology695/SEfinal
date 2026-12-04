"""登录 / 退出 + 权限装饰器（家长 parent / 教员 teacher / 管理员 admin 三角色）。

- login_required：只要登录即可访问
- role_required(*roles)：必须是指定角色之一才能访问
- 当前登录用户统一放在 g.user，模板里通过 current_user 取用
"""
from functools import wraps

from flask import (Blueprint, flash, g, redirect, render_template, request, session, url_for)
from werkzeug.security import check_password_hash, generate_password_hash

from app import constants
from app.extensions import db
from app.models import TeacherProfile, User

bp = Blueprint("auth", __name__)

ROLE_LABEL = {"parent": "家长", "teacher": "教员", "admin": "管理员"}
ROLE_BADGE = {"parent": "info", "teacher": "success", "admin": "danger"}


def _load_user():
    """把当前登录用户挂到 g.user 上，返回 User 或 None。"""
    g.user = db.session.get(User, session["uid"]) if "uid" in session else None
    return g.user


def _valid_user():
    u = _load_user()
    if u is None or u.status != 1:
        session.clear()
        flash("请先登录", "warning")
        return None
    return u


def login_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if _valid_user() is None:
            return redirect(url_for("auth.login"))
        return f(*args, **kwargs)
    return wrapper


def role_required(*roles):
    def deco(f):
        @wraps(f)
        def wrapper(*args, **kwargs):
            u = _valid_user()
            if u is None:
                return redirect(url_for("auth.login"))
            if u.role not in roles:
                flash("没有权限执行该操作", "danger")
                return redirect(url_for("main.index"))
            return f(*args, **kwargs)
        return wrapper
    return deco


@bp.before_app_request
def load_current_user():
    """所有请求前把登录用户注入 g，供模板的 current_user 使用。"""
    g.user = db.session.get(User, session["uid"]) if "uid" in session else None


def inject_current_user():
    """模板上下文：current_user / 角色显示名 / 角色徽标色。"""
    return {
        "current_user": getattr(g, "user", None),
        "ROLE_LABEL": ROLE_LABEL,
        "ROLE_BADGE": ROLE_BADGE,
    }


@bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = (request.form.get("username") or "").strip()
        password = request.form.get("password") or ""
        u = User.query.filter_by(username=username).first()
        if u and u.status == 1 and check_password_hash(u.password_hash, password):
            session.clear()
            session["uid"] = u.id
            session["role"] = u.role
            flash(f"欢迎回来，{u.nickname or u.username}（{ROLE_LABEL.get(u.role, u.role)}）", "success")
            return redirect(url_for("main.index"))
        flash("账号或密码错误", "danger")
    return render_template("login.html")


@bp.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = (request.form.get("username") or "").strip()
        password = request.form.get("password") or ""
        nickname = (request.form.get("nickname") or "").strip()
        role = request.form.get("role") or constants.ROLE_PARENT
        if role not in (constants.ROLE_PARENT, constants.ROLE_TEACHER):
            role = constants.ROLE_PARENT

        if not username or not password or not nickname:
            flash("请填写用户名、密码和昵称", "warning")
            return render_template("register.html", role=role)
        if User.query.filter_by(username=username).first():
            flash("该用户名已被占用，请换一个", "warning")
            return render_template("register.html", role=role)

        u = User(
            username=username,
            password_hash=generate_password_hash(password),
            role=role,
            nickname=nickname,
            wechat=(request.form.get("wechat") or "").strip(),
        )
        db.session.add(u)
        db.session.flush()

        if role == constants.ROLE_TEACHER:
            profile = TeacherProfile(user_id=u.id, real_name=nickname)
            db.session.add(profile)
            db.session.flush()
            profile.employee_no = f"T{profile.id:03d}"

        db.session.commit()
        session.clear()
        session["uid"] = u.id
        session["role"] = u.role
        flash(f"注册成功，欢迎 {nickname}！已自动登录", "success")
        return redirect(url_for("main.index"))

    return render_template("register.html", role=constants.ROLE_PARENT)


@bp.route("/logout")
def logout():
    session.clear()
    flash("已退出登录", "info")
    return redirect(url_for("main.index"))
