"""主页 / 教员列表 / 智能解析 Demo 入口。"""
from flask import Blueprint, render_template

from app import constants
from app.extensions import db
from app.models import TeacherProfile, TutorOrder, User
from app.routes.crud import STATUS_BADGE, STATUS_LABEL

bp = Blueprint("main", __name__)


def _teachers():
    """注册在册的教员（User + TeacherProfile 联表）。"""
    return (
        db.session.query(User, TeacherProfile)
        .join(TeacherProfile, TeacherProfile.user_id == User.id)
        .filter(User.role == constants.ROLE_TEACHER, User.status == 1)
        .order_by(TeacherProfile.id)
        .all()
    )


@bp.route("/")
def index():
    orders = (
        TutorOrder.query.filter_by(is_deleted=0)
        .order_by(TutorOrder.id.desc())
        .limit(8)
        .all()
    )
    teachers = _teachers()
    order_count = TutorOrder.query.filter_by(is_deleted=0).count()
    published_count = TutorOrder.query.filter_by(is_deleted=0, status=constants.ORDER_PUBLISHED).count()
    users = {u.id: u for u in User.query.all()}
    return render_template(
        "dashboard.html",
        orders=orders,
        teachers=teachers,
        order_count=order_count,
        published_count=published_count,
        users=users,
        STATUS_LABEL=STATUS_LABEL,
        STATUS_BADGE=STATUS_BADGE,
    )


@bp.route("/teachers")
def teachers():
    return render_template("teachers.html", teachers=_teachers())


@bp.route("/assistant")
def assistant_page():
    return render_template("assistant.html")


@bp.route("/demo")
def demo():
    return render_template("index.html")


@bp.route("/api/health")
def health():
    return {"ok": True}
