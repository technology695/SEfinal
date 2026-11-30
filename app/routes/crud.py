"""家教需求单 CRUD（数据库课路演核心：增删改查 + 状态流转）。

演示用，无登录鉴权；通过页面操作展示 家长发布 / 管理员审核 / 教员接单。
"""
from datetime import datetime

from flask import Blueprint, flash, redirect, render_template, request, url_for

from app import constants
from app.extensions import db
from app.models import Application, TeacherProfile, TutorOrder, User

bp = Blueprint("crud", __name__)

STATUS_LABEL = {
    constants.ORDER_PENDING_PAYMENT: "待付款",
    constants.ORDER_PENDING_REVIEW: "待审核",
    constants.ORDER_PUBLISHED: "已发布",
    constants.ORDER_REJECTED: "已拒绝",
    constants.ORDER_OFFLINE: "已下架",
}
STATUS_BADGE = {
    constants.ORDER_PENDING_PAYMENT: "secondary",
    constants.ORDER_PENDING_REVIEW: "warning",
    constants.ORDER_PUBLISHED: "success",
    constants.ORDER_REJECTED: "danger",
    constants.ORDER_OFFLINE: "dark",
}
APP_LABEL = {
    constants.APPLICATION_PENDING: "待确认",
    constants.APPLICATION_ACCEPTED: "已确认",
    constants.APPLICATION_COMPLETED: "已完成",
    constants.APPLICATION_CANCELLED: "已取消",
}


def _label(s):
    return STATUS_LABEL.get(s, s)


def _badge(s):
    return STATUS_BADGE.get(s, "secondary")


def _parse_rate(s):
    """时薪字符串 → 数值（范围取中间值）。"""
    s = str(s or "").strip()
    if not s:
        return 0.0
    if "-" in s:
        parts = s.split("-")
        try:
            return (float(parts[0]) + float(parts[1])) / 2
        except ValueError:
            return 0.0
    try:
        return float(s)
    except ValueError:
        return 0.0


def _bucket(v):
    if v < 100:
        return "80-100"
    if v < 150:
        return "100-150"
    if v < 200:
        return "150-200"
    return "200+"


def _demo_parent():
    """演示用发布人：取一个家长账号，否则退回任意用户。"""
    return User.query.filter_by(role=constants.ROLE_PARENT).first() or User.query.first()


def _users_map():
    return {u.id: u for u in User.query.all()}


def _fill_order(order, form):
    order.full_no = (form.get("full_no") or "").strip()
    order.grade = form.get("grade") or "小学"
    order.subject = form.get("subject") or "其他"
    order.location = (form.get("location") or "").strip()
    order.student_gender = form.get("student_gender") or "不限"
    order.teacher_requirement = (form.get("teacher_requirement") or "").strip()
    order.hourly_rate = (form.get("hourly_rate") or "").strip()
    order.rate_value = _parse_rate(order.hourly_rate)
    order.rate_bucket = _bucket(order.rate_value)
    order.textbook_version = (form.get("textbook_version") or "").strip()
    order.student_info = (form.get("student_info") or "").strip()
    order.contact_wechat = (form.get("contact_wechat") or "").strip()


@bp.route("/orders")
def orders():
    rows = TutorOrder.query.filter_by(is_deleted=0).order_by(TutorOrder.id.desc()).all()
    users = _users_map()
    return render_template("orders.html", orders=rows, users=users, label=_label, badge=_badge)


@bp.route("/orders/new", methods=["GET", "POST"])
def order_new():
    if request.method == "POST":
        order = TutorOrder()
        _fill_order(order, request.form)
        order.order_no = str(TutorOrder.query.count() + 1)
        if not order.full_no:
            order.full_no = f"YL{datetime.now().strftime('%Y%m%d%H%M%S')}"
        order.publisher_id = _demo_parent().id
        order.status = constants.ORDER_PENDING_REVIEW
        order.is_deleted = 0
        db.session.add(order)
        db.session.commit()
        flash("需求单发布成功，已进入待审核", "success")
        return redirect(url_for("crud.orders"))
    return render_template(
        "order_form.html",
        order=None,
        grades=constants.GRADES,
        subjects=constants.SUBJECTS,
        genders=constants.GENDERS,
        rate_buckets=constants.RATE_BUCKETS,
    )


@bp.route("/orders/<int:order_id>")
def order_detail(order_id):
    order = db.get_or_404(TutorOrder, order_id)
    users = _users_map()
    applications = Application.query.filter_by(tutor_order_id=order_id).order_by(Application.id.desc()).all()
    teachers = (
        db.session.query(User.id, TeacherProfile.real_name)
        .join(TeacherProfile, TeacherProfile.user_id == User.id)
        .filter(User.role == constants.ROLE_TEACHER, User.status == 1)
        .all()
    )
    return render_template(
        "order_detail.html",
        order=order,
        users=users,
        applications=applications,
        app_label=APP_LABEL,
        teachers=teachers,
        label=_label,
        badge=_badge,
    )


@bp.route("/orders/<int:order_id>/edit", methods=["GET", "POST"])
def order_edit(order_id):
    order = db.get_or_404(TutorOrder, order_id)
    if request.method == "POST":
        _fill_order(order, request.form)
        db.session.commit()
        flash("需求单已更新", "success")
        return redirect(url_for("crud.order_detail", order_id=order.id))
    return render_template(
        "order_form.html",
        order=order,
        grades=constants.GRADES,
        subjects=constants.SUBJECTS,
        genders=constants.GENDERS,
        rate_buckets=constants.RATE_BUCKETS,
    )


@bp.route("/orders/<int:order_id>/review", methods=["POST"])
def order_review(order_id):
    order = db.get_or_404(TutorOrder, order_id)
    action = request.form.get("action")
    if action == "approve":
        order.status = constants.ORDER_PUBLISHED
        order.published_at = datetime.now()
        flash("审核通过，已发布", "success")
    elif action == "reject":
        order.status = constants.ORDER_REJECTED
        order.reject_reason = (request.form.get("reject_reason") or "").strip()
        flash("已拒绝", "warning")
    db.session.commit()
    return redirect(url_for("crud.order_detail", order_id=order.id))


@bp.route("/orders/<int:order_id>/offline", methods=["POST"])
def order_offline(order_id):
    order = db.get_or_404(TutorOrder, order_id)
    order.status = constants.ORDER_OFFLINE
    db.session.commit()
    flash("需求单已下架", "warning")
    return redirect(url_for("crud.orders"))


@bp.route("/orders/<int:order_id>/delete", methods=["POST"])
def order_delete(order_id):
    order = db.get_or_404(TutorOrder, order_id)
    order.is_deleted = 1
    db.session.commit()
    flash("需求单已删除（软删除）", "danger")
    return redirect(url_for("crud.orders"))


@bp.route("/orders/<int:order_id>/apply", methods=["POST"])
def order_apply(order_id):
    order = db.get_or_404(TutorOrder, order_id)
    teacher_id = request.form.get("teacher_id")
    if not teacher_id:
        flash("请选择教员", "warning")
        return redirect(url_for("crud.order_detail", order_id=order.id))
    teacher_id = int(teacher_id)
    exists = Application.query.filter_by(tutor_order_id=order.id, teacher_id=teacher_id).first()
    if exists:
        flash("该教员已接单，请勿重复提交", "warning")
        return redirect(url_for("crud.order_detail", order_id=order.id))
    db.session.add(Application(
        tutor_order_id=order.id,
        teacher_id=teacher_id,
        status=constants.APPLICATION_PENDING,
        message=(request.form.get("message") or "").strip(),
    ))
    db.session.commit()
    flash("接单成功，待确认", "success")
    return redirect(url_for("crud.order_detail", order_id=order.id))


@bp.route("/applications/<int:app_id>/status", methods=["POST"])
def application_status(app_id):
    app = db.get_or_404(Application, app_id)
    status = request.form.get("status")
    if status in constants.APPLICATION_STATUSES:
        app.status = status
        db.session.commit()
        flash("接单状态已更新", "success")
    return redirect(url_for("crud.order_detail", order_id=app.tutor_order_id))
