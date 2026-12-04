"""主页 / 教员列表 / 智能解析 Demo 入口。"""
import os
import uuid

from flask import Blueprint, current_app, flash, g, redirect, render_template, request, send_from_directory, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from app import constants
from app.extensions import db
from app.models import Application, TeacherProfile, TutorOrder, User
from app.routes.auth import login_required, role_required
from app.routes.crud import APP_BADGE, APP_LABEL, RESUME_BADGE, RESUME_LABEL, STATUS_BADGE, STATUS_LABEL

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


def _districts():
    """从已有需求单的地点字段提取区名（如「南山区」），用于首页地区筛选。"""
    ds = set()
    for (loc,) in db.session.query(TutorOrder.location).filter(TutorOrder.is_deleted == 0).all():
        loc = (loc or "").strip()
        idx = loc.find("区")
        if 0 < idx <= 6:
            ds.add(loc[: idx + 1])
    return sorted(ds)


@bp.route("/")
def index():
    u = getattr(g, "user", None)
    is_admin = bool(u and u.role == constants.ROLE_ADMIN)
    base = TutorOrder.query.filter_by(is_deleted=0)

    # 首页分类筛选：年级（细粒度 → 粗粒度）/ 学科 / 教材版本 / 时薪档位 / 地区
    grade = (request.args.get("grade") or "").strip()
    subject = (request.args.get("subject") or "").strip()
    textbook = (request.args.get("textbook") or "").strip()
    rate = (request.args.get("rate") or "").strip()
    region = (request.args.get("region") or "").strip()

    q = base if is_admin else base.filter_by(status=constants.ORDER_PUBLISHED)
    if grade:
        q = q.filter_by(grade=constants.GRADE_TO_CATEGORY.get(grade, grade))
    if subject:
        q = q.filter_by(subject=subject)
    if textbook:
        q = q.filter_by(textbook_version=textbook)
    if rate:
        q = q.filter_by(rate_bucket=rate)
    if region:
        q = q.filter(TutorOrder.location.like(f"%{region}%"))

    orders = q.order_by(TutorOrder.id.desc()).limit(8).all()
    teachers = _teachers()
    published_count = base.filter_by(status=constants.ORDER_PUBLISHED).count()
    order_count = base.count() if is_admin else published_count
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
        grade_filter=constants.GRADE_FILTER,
        subjects=constants.SUBJECTS,
        textbooks=constants.TEXTBOOK_VERSIONS,
        rate_buckets=constants.RATE_BUCKETS,
        districts=_districts(),
        selected_grade=grade,
        selected_subject=subject,
        selected_textbook=textbook,
        selected_rate=rate,
        selected_region=region,
    )


@bp.route("/teachers")
def teachers():
    """教员列表：按 授课年级 / 擅长学科 / 性别 / 区域 筛选。"""
    grade = (request.args.get("grade") or "").strip()
    subject = (request.args.get("subject") or "").strip()
    gender = (request.args.get("gender") or "").strip()
    region = (request.args.get("region") or "").strip()

    rows = _teachers()
    if grade:
        rows = [(u, p) for u, p in rows if grade in (p.teach_grades or [])]
    if subject:
        rows = [(u, p) for u, p in rows if subject in (p.teach_subjects or [])]
    if gender:
        rows = [(u, p) for u, p in rows if p.gender == gender]
    if region:
        rows = [(u, p) for u, p in rows if p.region == region]

    regions = sorted({p.region for _, p in _teachers() if p.region})
    return render_template(
        "teachers.html",
        teachers=rows,
        grades=constants.GRADES,
        subjects=constants.SUBJECTS,
        genders=["男", "女"],
        regions=regions,
        selected_grade=grade,
        selected_subject=subject,
        selected_gender=gender,
        selected_region=region,
    )


@bp.route("/profile")
@login_required
def profile():
    """用户中心：按角色展示「我发布的单 / 我的接单记录」。"""
    u = g.user
    my_orders = []
    my_applications = []
    orders_map = {}
    if u.role == constants.ROLE_PARENT:
        my_orders = (
            TutorOrder.query.filter_by(publisher_id=u.id, is_deleted=0)
            .order_by(TutorOrder.id.desc())
            .all()
        )
    elif u.role == constants.ROLE_TEACHER:
        my_applications = (
            Application.query.filter_by(teacher_id=u.id)
            .order_by(Application.id.desc())
            .all()
        )
        if my_applications:
            oids = [a.tutor_order_id for a in my_applications]
            orders_map = {
                o.id: o for o in TutorOrder.query.filter(TutorOrder.id.in_(oids)).all()
            }
    return render_template(
        "profile.html",
        my_orders=my_orders,
        my_applications=my_applications,
        orders_map=orders_map,
        status_label=STATUS_LABEL,
        status_badge=STATUS_BADGE,
        app_label=APP_LABEL,
        app_badge=APP_BADGE,
        resume_label=RESUME_LABEL,
        resume_badge=RESUME_BADGE,
    )


def _password_risk(pw):
    """仅一种字符类型（纯数字 / 纯字母）→ 返回 True（高风险）。"""
    kinds = sum([
        any(c.isdigit() for c in pw),
        any(c.islower() for c in pw),
        any(c.isupper() for c in pw),
        any(not c.isalnum() for c in pw),
    ])
    return kinds <= 1


@bp.route("/profile/edit", methods=["POST"])
@login_required
def profile_edit():
    """编辑个人资料（昵称/用户名/微信/手机号；教员再加姓名、性别）。"""
    u = g.user
    nickname = (request.form.get("nickname") or "").strip()
    username = (request.form.get("username") or "").strip()
    wechat = (request.form.get("wechat") or "").strip()
    phone = (request.form.get("phone") or "").strip()
    if not nickname or not username:
        flash("昵称和用户名不能为空", "warning")
        return redirect(url_for("main.profile"))
    if username != u.username and User.query.filter_by(username=username).first():
        flash("该用户名已被占用，请换一个", "warning")
        return redirect(url_for("main.profile"))
    u.username = username
    u.nickname = nickname
    u.wechat = wechat
    u.phone = phone
    if u.role == constants.ROLE_TEACHER and u.profile:
        real_name = (request.form.get("real_name") or "").strip()
        if real_name:
            u.profile.real_name = real_name
        gender = request.form.get("gender")
        if gender in ("男", "女", "不限"):
            u.profile.gender = gender
    db.session.commit()
    flash("资料已更新", "success")
    return redirect(url_for("main.profile"))


@bp.route("/profile/password", methods=["POST"])
@login_required
def profile_password():
    """修改密码：先验原始密码 → 新密码≥6位 → 两次一致 → 弱密码提示。"""
    u = g.user
    old = request.form.get("old_password") or ""
    new = request.form.get("new_password") or ""
    confirm = request.form.get("confirm_password") or ""
    if not check_password_hash(u.password_hash, old):
        flash("原始密码不正确", "danger")
        return redirect(url_for("main.profile"))
    if len(new) < 6:
        flash("新密码至少 6 位", "warning")
        return redirect(url_for("main.profile"))
    if new != confirm:
        flash("两次输入的新密码不一致", "warning")
        return redirect(url_for("main.profile"))
    u.password_hash = generate_password_hash(new)
    db.session.commit()
    if _password_risk(new):
        flash("密码已修改，但当前密码仅一种字符类型，风险较高，建议改为「字母+数字」组合", "warning")
    else:
        flash("密码修改成功", "success")
    return redirect(url_for("main.profile"))


@bp.route("/profile/resume", methods=["POST"])
@login_required
def profile_resume():
    """教员上传简历（仅 PDF / Word），提交后回到待审核。"""
    u = g.user
    if u.role != constants.ROLE_TEACHER or not u.profile:
        flash("只有教员可以上传简历", "warning")
        return redirect(url_for("main.profile"))
    f = request.files.get("resume_file")
    if f is None or not f.filename:
        flash("请选择要上传的简历文件", "warning")
        return redirect(url_for("main.profile"))
    ext = os.path.splitext(f.filename)[1].lower()
    if ext not in (".pdf", ".doc", ".docx"):
        flash("仅支持 PDF / Word（.pdf / .doc / .docx）格式", "warning")
        return redirect(url_for("main.profile"))
    upload_dir = current_app.config["RESUME_UPLOAD_DIR"]
    os.makedirs(upload_dir, exist_ok=True)
    stored = f"resume_{u.id}_{uuid.uuid4().hex}{ext}"
    f.save(os.path.join(upload_dir, stored))
    old = u.profile.resume_filename
    u.profile.resume_filename = stored
    u.profile.resume_original_name = os.path.basename(f.filename)
    u.profile.resume_status = constants.RESUME_PENDING
    u.profile.resume_reason = ""
    db.session.commit()
    if old:
        try:
            os.remove(os.path.join(upload_dir, old))
        except OSError:
            pass
    flash("简历已上传，等待管理员审核", "success")
    return redirect(url_for("main.profile"))


@bp.route("/resume/<int:profile_id>/review", methods=["POST"])
@role_required(constants.ROLE_ADMIN)
def resume_review(profile_id):
    """管理员审核简历：通过 / 不通过。"""
    tp = db.get_or_404(TeacherProfile, profile_id)
    action = request.form.get("action")
    if action == "approve":
        tp.resume_status = constants.RESUME_APPROVED
        tp.resume_reason = ""
        flash("简历已审核通过", "success")
    elif action == "reject":
        tp.resume_status = constants.RESUME_REJECTED
        tp.resume_reason = (request.form.get("reason") or "").strip()
        flash("简历已标记为未通过", "warning")
    db.session.commit()
    return redirect(request.referrer or url_for("main.index"))


@bp.route("/resume/<int:profile_id>/file")
@login_required
def resume_view(profile_id):
    """查看简历文件：仅本人（该教员）与管理员可查看。"""
    tp = db.get_or_404(TeacherProfile, profile_id)
    if not (g.user.role == constants.ROLE_ADMIN or g.user.id == tp.user_id):
        flash("无权查看该简历", "danger")
        return redirect(url_for("main.index"))
    if not tp.resume_filename:
        flash("该教员尚未上传简历", "warning")
        return redirect(url_for("main.index"))
    return send_from_directory(
        current_app.config["RESUME_UPLOAD_DIR"],
        tp.resume_filename,
        as_attachment=False,
        download_name=tp.resume_original_name or tp.resume_filename,
    )


@bp.route("/assistant")
def assistant_page():
    return render_template("assistant.html")


@bp.route("/demo")
def demo():
    return render_template("index.html")


@bp.route("/api/health")
def health():
    return {"ok": True}
