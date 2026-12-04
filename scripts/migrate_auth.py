"""一次性迁移：接入登录/权限后，给现有库补家长账号 + 修正需求单归属。

用法：激活 venv 后执行  python scripts/migrate_auth.py
幂等：可重复执行，不会产生重复数据。
"""
import os
import sys
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from werkzeug.security import generate_password_hash

from sqlalchemy import inspect, text

from app import constants, create_app
from app.extensions import db
from app.models import TeacherProfile, TutorOrder, User


def migrate():
    # 0) 老库补列：教员工号 employee_no（幂等，列已存在则跳过）
    cols = [c["name"] for c in inspect(db.engine).get_columns("teacher_profiles")]
    if "employee_no" not in cols:
        db.session.execute(text(
            "ALTER TABLE teacher_profiles ADD COLUMN employee_no VARCHAR(20) NOT NULL DEFAULT '' COMMENT '教员工号，如 T001'"
        ))
        print("[0] 已给 teacher_profiles 添加 employee_no 列")
    if "resume_filename" not in cols:
        db.session.execute(text("ALTER TABLE teacher_profiles ADD COLUMN resume_filename VARCHAR(255) NULL"))
    if "resume_original_name" not in cols:
        db.session.execute(text("ALTER TABLE teacher_profiles ADD COLUMN resume_original_name VARCHAR(255) NULL"))
    if "resume_status" not in cols:
        db.session.execute(text("ALTER TABLE teacher_profiles ADD COLUMN resume_status VARCHAR(20) NOT NULL DEFAULT 'pending'"))
    if "resume_reason" not in cols:
        db.session.execute(text("ALTER TABLE teacher_profiles ADD COLUMN resume_reason VARCHAR(200) NOT NULL DEFAULT ''"))
    if "rating_count" not in cols:
        db.session.execute(text("ALTER TABLE teacher_profiles ADD COLUMN rating_count INT NOT NULL DEFAULT 0"))
    acols = [c["name"] for c in inspect(db.engine).get_columns("applications")]
    if "resume_pushed" not in acols:
        db.session.execute(text("ALTER TABLE applications ADD COLUMN resume_pushed TINYINT NOT NULL DEFAULT 0"))
    if "rating" not in acols:
        db.session.execute(text("ALTER TABLE applications ADD COLUMN rating INT NULL COMMENT '家长评分 1~5'"))
        print("[0] 已给 teacher_profiles / applications 添加简历/评分相关列")

    # 1) 家长账号 parent1（不存在才建）
    parent = User.query.filter_by(username="parent1").first()
    if parent is None:
        parent = User(
            username="parent1",
            password_hash=generate_password_hash("123456"),
            role=constants.ROLE_PARENT,
            nickname="王女士",
            wechat="wang-parent",
        )
        db.session.add(parent)
        db.session.flush()
        print("[1] 已创建家长账号 parent1 / 123456")
    else:
        print("[1] 家长账号 parent1 已存在，跳过")

    # 2) 把演示需求单的发布人从管理员改到家长
    admin = User.query.filter_by(username="admin").first()
    n = 0
    if admin:
        for o in TutorOrder.query.filter_by(publisher_id=admin.id, is_deleted=0).all():
            o.publisher_id = parent.id
            n += 1
    print(f"[2] 已把 {n} 条需求单的发布人改为 parent1")

    # 3) 若没有「待审核」需求单，补一条供管理员审核演示
    if TutorOrder.query.filter_by(status=constants.ORDER_PENDING_REVIEW, is_deleted=0).first() is None:
        db.session.add(TutorOrder(
            order_no=str(TutorOrder.query.count() + 1),
            full_no="YL" + datetime.now().strftime("%Y%m%d%H%M%S"),
            publisher_id=parent.id,
            grade="初中",
            subject="数学",
            location="福田区 车公庙站附近",
            student_gender="不限",
            teacher_requirement="有初中数学辅导经验",
            hourly_rate="130",
            rate_value=130.0,
            rate_bucket="100-150",
            textbook_version="人教版",
            student_info="初二，想提高几何成绩",
            status=constants.ORDER_PENDING_REVIEW,
        ))
        print("[3] 已补一条「待审核」需求单，供管理员审核演示")
    else:
        print("[3] 已存在「待审核」需求单，跳过")

    # 4) 给没有微信的教员补一个演示微信（用于管理员「联系教员」弹窗）
    WEIXIN_BY_USERNAME = {
        "teacher_math": "lin-math2024",
        "teacher_eng": "chen-eng2024",
        "teacher_phy": "wang-phy2024",
        "teacher_chi": "liu-chinese2024",
        "teacher_math2": "zhang-math2024",
    }
    n2 = 0
    for uname, wx in WEIXIN_BY_USERNAME.items():
        t = User.query.filter_by(username=uname).first()
        if t and not t.wechat:
            t.wechat = wx
            n2 += 1
    print(f"[4] 已给 {n2} 名教员补充微信")

    # 5) 给没有工号的教员按档案顺序补工号（T001、T002…）
    n3 = 0
    for tp in TeacherProfile.query.order_by(TeacherProfile.id).all():
        if not tp.employee_no:
            tp.employee_no = f"T{tp.id:03d}"
            n3 += 1
    print(f"[5] 已给 {n3} 名教员补齐工号")

    db.session.commit()
    print("迁移完成")


if __name__ == "__main__":
    app = create_app()
    with app.app_context():
        migrate()
