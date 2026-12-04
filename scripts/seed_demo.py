"""写入演示数据：管理员 + 若干教员档案 + 示例需求单。

用法：激活 venv 后执行  python scripts/seed_demo.py
（需先 python scripts/init_db.py 建好表）
"""
import os
import sys

# 让 scripts/ 下的脚本能 import 到项目根目录的 app 包
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from werkzeug.security import generate_password_hash

from app import create_app
from app.extensions import db
from app.models import Config, TeacherProfile, TutorOrder, User


def _add_teacher(username, nickname, gender, subjects, grades, region, rate, years, school, major, intro, wechat=""):
    u = User(
        username=username,
        password_hash=generate_password_hash("123456"),
        role="teacher",
        nickname=nickname,
        wechat=wechat,
    )
    db.session.add(u)
    db.session.flush()
    tp = TeacherProfile(
        user_id=u.id,
        real_name=nickname,
        gender=gender,
        school=school,
        degree="本科",
        major=major,
        teach_grades=grades,
        teach_subjects=subjects,
        region=region,
        expected_rate=rate,
        experience_years=years,
        free_time="周末 / 工作日晚上",
        intro=intro,
        rating=5.0,
        verified=1,
    )
    db.session.add(tp)
    db.session.flush()
    tp.employee_no = f"T{tp.id:03d}"


def seed():
    # 管理员
    db.session.add(User(
        username="admin",
        password_hash=generate_password_hash("admin123"),
        role="admin",
        nickname="小鱼客服",
    ))

    # 家长（发布需求）
    parent = User(
        username="parent1",
        password_hash=generate_password_hash("123456"),
        role="parent",
        nickname="王女士",
        wechat="wang-parent",
    )
    db.session.add(parent)
    db.session.flush()  # 取到 parent.id

    # 教员 + 档案
    _add_teacher("teacher_math", "林老师", "男", ["数学"], ["初中", "高中"], "南山", 150, 3, "华南师范大学", "数学与应用数学", "有初中数学带教经验，函数与几何是强项", wechat="lin-math2024")
    _add_teacher("teacher_eng", "陈老师", "女", ["英语"], ["初中", "高中"], "南山", 160, 2, "广东外语外贸大学", "英语", "英语专业，雅思 7.5，擅长口语与语法", wechat="chen-eng2024")
    _add_teacher("teacher_phy", "王老师", "男", ["物理"], ["高中"], "福田", 200, 5, "中山大学", "物理学", "理科强，有高考物理辅导经验", wechat="wang-phy2024")
    _add_teacher("teacher_chi", "刘老师", "女", ["语文"], ["小学", "初中"], "罗湖", 100, 1, "深圳大学", "汉语言文学", "有耐心，擅长阅读写作辅导", wechat="liu-chinese2024")
    _add_teacher("teacher_math2", "张老师", "女", ["数学"], ["初中", "高中"], "福田", 140, 4, "华南理工大学", "应用数学", "有初中高中数学辅导经验，耐心细致", wechat="zhang-math2024")

    # 示例需求单（已发布）
    orders = [
        ("小学", "语文", "罗湖区 翠竹站附近", "不限", "有耐心，能辅导阅读写作", "90", "部编版", "三年级，阅读写作偏弱"),
        ("初中", "英语", "南山区 桃园站附近", "女", "英语专业，能补口语语法", "150", "人教版", "初二，想补口语和语法"),
        ("初中", "数学", "南山区 后海站附近", "男", "有初中数学带教经验", "120", "人教版", "初一，函数与几何薄弱"),
    ]
    for i, (grade, subject, loc, sg, req, rate, tb, info) in enumerate(orders, start=1):
        db.session.add(TutorOrder(
            order_no=str(i),
            full_no=f"YL20261124000{i}",
            publisher_id=parent.id,
            grade=grade,
            subject=subject,
            location=loc,
            student_gender=sg,
            teacher_requirement=req,
            hourly_rate=rate,
            rate_value=float(rate),
            rate_bucket="80-100" if float(rate) < 100 else ("100-150" if float(rate) < 150 else "150-200"),
            textbook_version=tb,
            student_info=info,
            status="published",
        ))

    # 一条「待审核」需求单，供演示管理员审核流程
    db.session.add(TutorOrder(
        order_no=str(len(orders) + 1),
        full_no=f"YL20261124000{len(orders) + 1}",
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
        status="pending_review",
    ))

    # 系统配置
    db.session.add_all([
        Config(key_name="admin_name", value="小鱼客服"),
        Config(key_name="admin_wechat", value="xykf19102493652"),
        Config(key_name="fee_rule", value="教员接单后请联系客服获取信息费规则"),
    ])

    db.session.commit()
    print("演示数据写入完成（管理员 admin/admin123，教员密码 123456）")


if __name__ == "__main__":
    app = create_app()
    with app.app_context():
        seed()
