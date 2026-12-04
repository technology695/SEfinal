"""家教需求单 CRUD（数据库课路演核心：增删改查 + 状态流转）。

接入三角色权限：家长发布/编辑自己的单、管理员审核/下架/删除、教员接单。
"""
from datetime import datetime

from flask import Blueprint, flash, g, redirect, render_template, request, url_for

from app import constants
from app.extensions import db
from app.models import Application, TeacherProfile, TutorOrder, User
from app.routes.auth import login_required, role_required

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
APP_BADGE = {
    constants.APPLICATION_PENDING: "warning",
    constants.APPLICATION_ACCEPTED: "success",
    constants.APPLICATION_COMPLETED: "info",
    constants.APPLICATION_CANCELLED: "secondary",
}
RESUME_LABEL = {
    constants.RESUME_PENDING: "待审核",
    constants.RESUME_APPROVED: "已通过",
    constants.RESUME_REJECTED: "未通过",
}
RESUME_BADGE = {
    constants.RESUME_PENDING: "warning",
    constants.RESUME_APPROVED: "success",
    constants.RESUME_REJECTED: "danger",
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


def _users_map():
    return {u.id: u for u in User.query.all()}


def _can_manage(order):
    """管理员，或该需求单的发布人（家长）可管理。"""
    u = getattr(g, "user", None)
    return u is not None and (u.role == constants.ROLE_ADMIN or order.publisher_id == u.id)


def _is_publisher(order):
    """仅发布人本人可编辑内容；管理员只审核/下架/删除，不改内容。"""
    u = getattr(g, "user", None)
    return u is not None and order.publisher_id == u.id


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


REQUIRED_FIELDS = [
    ("location", "上课地点"),
    ("hourly_rate", "时薪"),
    ("student_info", "学生情况"),
]


def _missing_required(form):
    """返回未填写的必填项名称（为空则说明填写完整）。"""
    return [label for key, label in REQUIRED_FIELDS if not (form.get(key) or "").strip()]


def _render_order_form(order):
    return render_template(
        "order_form.html",
        order=order,
        grades=constants.GRADES,
        subjects=constants.SUBJECTS,
        genders=constants.GENDERS,
        rate_buckets=constants.RATE_BUCKETS,
    )


@bp.route("/orders")
def orders():
    q = TutorOrder.query.filter_by(is_deleted=0)
    u = getattr(g, "user", None)
    if u is None:
        q = q.filter_by(status=constants.ORDER_PUBLISHED)          # 游客只看已发布
    elif u.role == constants.ROLE_PARENT:
        q = q.filter_by(publisher_id=u.id)                          # 家长看自己发布的
    elif u.role == constants.ROLE_TEACHER:
        q = q.filter_by(status=constants.ORDER_PUBLISHED)           # 教员看可接的单
    # 管理员看全部
    rows = q.order_by(TutorOrder.id.desc()).all()
    users = _users_map()
    return render_template("orders.html", orders=rows, users=users, label=_label, badge=_badge)


@bp.route("/orders/new", methods=["GET", "POST"])
@role_required(constants.ROLE_PARENT, constants.ROLE_ADMIN)
def order_new():
    if request.method == "POST":
        missing = _missing_required(request.form)
        if missing:
            flash("以下必填项未填写：" + "、".join(missing), "warning")
            draft = TutorOrder()
            _fill_order(draft, request.form)
            return _render_order_form(draft)
        order = TutorOrder()
        _fill_order(order, request.form)
        order.order_no = str(TutorOrder.query.count() + 1)
        if not order.full_no:
            order.full_no = f"YL{datetime.now().strftime('%Y%m%d%H%M%S')}"
        order.publisher_id = g.user.id
        order.status = constants.ORDER_PENDING_REVIEW
        order.is_deleted = 0
        db.session.add(order)
        db.session.commit()
        flash("需求单已提交，待管理员审核，审核通过后才会在首页展示", "success")
        return redirect(url_for("crud.orders"))
    return _render_order_form(None)


@bp.route("/orders/<int:order_id>")
def order_detail(order_id):
    order = db.get_or_404(TutorOrder, order_id)
    users = _users_map()
    applications = Application.query.filter_by(tutor_order_id=order_id).order_by(Application.id.desc()).all()
    teacher_ids = [a.teacher_id for a in applications]
    profiles = (
        {p.user_id: p for p in TeacherProfile.query.filter(TeacherProfile.user_id.in_(teacher_ids)).all()}
        if teacher_ids else {}
    )
    already_applied = False
    u = getattr(g, "user", None)
    if u and u.role == constants.ROLE_TEACHER:
        already_applied = Application.query.filter_by(
            tutor_order_id=order_id, teacher_id=u.id
        ).first() is not None
    return render_template(
        "order_detail.html",
        order=order,
        users=users,
        applications=applications,
        profiles=profiles,
        already_applied=already_applied,
        app_label=APP_LABEL,
        label=_label,
        badge=_badge,
        resume_label=RESUME_LABEL,
        resume_badge=RESUME_BADGE,
    )


@bp.route("/orders/<int:order_id>/edit", methods=["GET", "POST"])
@login_required
def order_edit(order_id):
    order = db.get_or_404(TutorOrder, order_id)
    if not _is_publisher(order):
        flash("只有发布人本人可以修改需求单", "danger")
        return redirect(url_for("crud.order_detail", order_id=order.id))
    if request.method == "POST":
        missing = _missing_required(request.form)
        if missing:
            flash("以下必填项未填写：" + "、".join(missing), "warning")
            draft = TutorOrder()
            _fill_order(draft, request.form)
            return _render_order_form(draft)
        _fill_order(order, request.form)
        db.session.commit()
        flash("需求单已更新", "success")
        return redirect(url_for("crud.order_detail", order_id=order.id))
    return _render_order_form(order)


@bp.route("/orders/<int:order_id>/review", methods=["POST"])
@role_required(constants.ROLE_ADMIN)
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
@login_required
def order_offline(order_id):
    order = db.get_or_404(TutorOrder, order_id)
    if not _can_manage(order):
        flash("没有权限下架该需求单", "danger")
        return redirect(url_for("crud.order_detail", order_id=order.id))
    order.status = constants.ORDER_OFFLINE
    db.session.commit()
    flash("需求单已下架", "warning")
    return redirect(url_for("crud.orders"))


@bp.route("/orders/<int:order_id>/delete", methods=["POST"])
@login_required
def order_delete(order_id):
    order = db.get_or_404(TutorOrder, order_id)
    if not _can_manage(order):
        flash("没有权限删除该需求单", "danger")
        return redirect(url_for("crud.order_detail", order_id=order.id))
    order.is_deleted = 1
    db.session.commit()
    flash("需求单已删除（软删除）", "danger")
    return redirect(url_for("crud.orders"))


@bp.route("/orders/<int:order_id>/apply", methods=["POST"])
@role_required(constants.ROLE_TEACHER)
def order_apply(order_id):
    order = db.get_or_404(TutorOrder, order_id)
    is_ajax = request.is_json or request.headers.get("X-Requested-With") == "XMLHttpRequest"
    if order.status != constants.ORDER_PUBLISHED:
        if is_ajax:
            return {"ok": False, "error": "该需求单当前不可接单"}, 400
        flash("该需求单当前不可接单", "warning")
        return redirect(url_for("crud.order_detail", order_id=order.id))
    teacher_id = g.user.id
    exists = Application.query.filter_by(tutor_order_id=order.id, teacher_id=teacher_id).first()
    if exists:
        if is_ajax:
            return {"ok": False, "error": "你已接单，请勿重复提交"}, 400
        flash("你已接单，请勿重复提交", "warning")
        return redirect(url_for("crud.order_detail", order_id=order.id))
    if request.is_json:
        message = (request.get_json(silent=True) or {}).get("message") or ""
    else:
        message = (request.form.get("message") or "").strip()
    db.session.add(Application(
        tutor_order_id=order.id,
        teacher_id=teacher_id,
        status=constants.APPLICATION_PENDING,
        message=message,
    ))
    db.session.commit()
    if is_ajax:
        return {"ok": True, "message": "接单成功，等待家长确认"}
    flash("接单成功，等待家长确认", "success")
    return redirect(url_for("crud.order_detail", order_id=order.id))


@bp.route("/applications/<int:app_id>/status", methods=["POST"])
@login_required
def application_status(app_id):
    app = db.get_or_404(Application, app_id)
    order = db.get_or_404(TutorOrder, app.tutor_order_id)
    if not _can_manage(order):
        flash("没有权限更新接单状态", "danger")
        return redirect(url_for("crud.order_detail", order_id=order.id))
    status = request.form.get("status")
    if status in constants.APPLICATION_STATUSES:
        app.status = status
        db.session.commit()
        flash("接单状态已更新", "success")
    return redirect(url_for("crud.order_detail", order_id=app.tutor_order_id))


@bp.route("/applications/<int:app_id>/push_resume", methods=["POST"])
@role_required(constants.ROLE_ADMIN)
def application_push_resume(app_id):
    """管理员把教员的简历推送给某条接单请求。"""
    app = db.get_or_404(Application, app_id)
    tp = TeacherProfile.query.filter_by(user_id=app.teacher_id).first()
    if not tp or not tp.resume_filename:
        flash("该教员尚未上传简历", "warning")
        return redirect(url_for("crud.order_detail", order_id=app.tutor_order_id))
    app.resume_pushed = 1
    db.session.commit()
    flash("简历已推送给该需求单", "success")
    return redirect(url_for("crud.order_detail", order_id=app.tutor_order_id))


@bp.route("/applications/<int:app_id>/rate", methods=["POST"])
@login_required
def application_rate(app_id):
    """发布人（家长/管理员）在订单完成后给教员评分 1~5 星，更新教员平均分。"""
    app = db.get_or_404(Application, app_id)
    order = db.get_or_404(TutorOrder, app.tutor_order_id)
    if order.publisher_id != g.user.id:
        flash("只有该需求单的发布人可以评分", "danger")
        return redirect(url_for("crud.order_detail", order_id=order.id))
    if app.status != constants.APPLICATION_COMPLETED:
        flash("订单完成后才能评分", "warning")
        return redirect(url_for("crud.order_detail", order_id=order.id))
    try:
        score = int(request.form.get("score"))
    except (TypeError, ValueError):
        score = 0
    if score < 1 or score > 5:
        flash("评分需为 1~5 星", "warning")
        return redirect(url_for("crud.order_detail", order_id=order.id))
    app.rating = score
    tp = TeacherProfile.query.filter_by(user_id=app.teacher_id).first()
    if tp:
        old = float(tp.rating or 0)
        cnt = tp.rating_count or 0
        tp.rating_count = cnt + 1
        tp.rating = round((old * cnt + score) / (cnt + 1), 1)
    db.session.commit()
    flash("评分成功，感谢反馈", "success")
    return redirect(url_for("crud.order_detail", order_id=order.id))
