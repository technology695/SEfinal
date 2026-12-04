"""ORM 模型 —— 与 sql/schema.sql 一一对应。

软件工程课以本文件体现「面向对象 + 类图」设计；
数据库课则以 sql/schema.sql 的 DDL 与数据字典为准。
"""
from app.extensions import db


def _id():
    """主键/外键的整数类型：MySQL 用 BIGINT，SQLite（本地测试）用 INTEGER。

    SQLite 只有 INTEGER PRIMARY KEY 才会自增，故用 with_variant 切换。
    """
    return db.BigInteger().with_variant(db.Integer, "sqlite")


class User(db.Model):
    """用户：家长(parent) / 教员(teacher) / 管理员(admin)。"""
    __tablename__ = "users"

    id = db.Column(_id(), primary_key=True, autoincrement=True)
    username = db.Column(db.String(50), nullable=False, unique=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False, default="parent")
    nickname = db.Column(db.String(50), nullable=False, default="")
    wechat = db.Column(db.String(50), nullable=False, default="")
    phone = db.Column(db.String(20), nullable=False, default="")
    status = db.Column(db.Integer, nullable=False, default=1)  # 1 正常 0 禁用
    created_at = db.Column(db.DateTime, nullable=False, server_default=db.func.now())
    updated_at = db.Column(db.DateTime, nullable=False, server_default=db.func.now(), onupdate=db.func.now())

    profile = db.relationship("TeacherProfile", back_populates="user", uselist=False)


class TeacherProfile(db.Model):
    """教员档案（智能体「感知」输入；一个教员一份）。"""
    __tablename__ = "teacher_profiles"

    id = db.Column(_id(), primary_key=True, autoincrement=True)
    user_id = db.Column(_id(), db.ForeignKey("users.id"), nullable=False, unique=True)
    real_name = db.Column(db.String(50), nullable=False, default="")
    employee_no = db.Column(db.String(20), nullable=False, default="")   # 教员工号，注册时顺序分配，如 T001
    gender = db.Column(db.String(10), nullable=False, default="不限")
    school = db.Column(db.String(100), nullable=False, default="")
    degree = db.Column(db.String(50), nullable=False, default="")
    major = db.Column(db.String(100), nullable=False, default="")
    teach_grades = db.Column(db.JSON, nullable=True)     # 如 ["小学","初中"]
    teach_subjects = db.Column(db.JSON, nullable=True)   # 如 ["数学","物理"]
    region = db.Column(db.String(50), nullable=False, default="")
    expected_rate = db.Column(db.Numeric(10, 2), nullable=False, default=0)
    experience_years = db.Column(db.Integer, nullable=False, default=0)
    free_time = db.Column(db.String(200), nullable=False, default="")
    intro = db.Column(db.Text, nullable=True)
    resume_filename = db.Column(db.String(255), nullable=True)                    # 简历文件（服务器存储名）
    resume_original_name = db.Column(db.String(255), nullable=True)               # 简历原始文件名
    resume_status = db.Column(db.String(20), nullable=False, default="pending")  # 审核：pending/approved/rejected
    resume_reason = db.Column(db.String(200), nullable=False, default="")        # 审核不通过原因
    rating = db.Column(db.Numeric(2, 1), nullable=False, default=5.0)
    rating_count = db.Column(db.Integer, nullable=False, default=0)   # 累计评分次数
    verified = db.Column(db.Integer, nullable=False, default=0)
    created_at = db.Column(db.DateTime, nullable=False, server_default=db.func.now())
    updated_at = db.Column(db.DateTime, nullable=False, server_default=db.func.now(), onupdate=db.func.now())

    user = db.relationship("User", back_populates="profile")


class TutorOrder(db.Model):
    """家教需求单（家长发布的家教信息）。"""
    __tablename__ = "tutor_orders"

    id = db.Column(_id(), primary_key=True, autoincrement=True)
    order_no = db.Column(db.String(30), nullable=False)
    full_no = db.Column(db.String(30), nullable=False, default="")
    publisher_id = db.Column(_id(), db.ForeignKey("users.id"), nullable=False)
    grade = db.Column(db.String(20), nullable=False)
    subject = db.Column(db.String(20), nullable=False)
    location = db.Column(db.String(100), nullable=False)
    student_gender = db.Column(db.String(10), nullable=False, default="不限")
    teacher_requirement = db.Column(db.String(500), nullable=False, default="")
    hourly_rate = db.Column(db.String(30), nullable=False)     # 展示用，如 120 或 90-130
    rate_value = db.Column(db.Numeric(10, 2), nullable=False, default=0)  # 数值，范围取中间值
    rate_bucket = db.Column(db.String(20), nullable=False, default="")
    textbook_version = db.Column(db.String(100), nullable=False, default="")
    student_info = db.Column(db.String(500), nullable=False, default="")
    contact_wechat = db.Column(db.String(50), nullable=False, default="")
    status = db.Column(db.String(20), nullable=False, default="pending_payment")
    reject_reason = db.Column(db.String(200), nullable=False, default="")
    is_deleted = db.Column(db.Integer, nullable=False, default=0)
    created_at = db.Column(db.DateTime, nullable=False, server_default=db.func.now())
    updated_at = db.Column(db.DateTime, nullable=False, server_default=db.func.now(), onupdate=db.func.now())
    published_at = db.Column(db.DateTime, nullable=True)


class Application(db.Model):
    """接单记录（教员对某需求单报名）。"""
    __tablename__ = "applications"

    id = db.Column(_id(), primary_key=True, autoincrement=True)
    tutor_order_id = db.Column(_id(), db.ForeignKey("tutor_orders.id"), nullable=False)
    teacher_id = db.Column(_id(), db.ForeignKey("users.id"), nullable=False)
    status = db.Column(db.String(20), nullable=False, default="pending")
    message = db.Column(db.String(500), nullable=False, default="")
    resume_pushed = db.Column(db.Integer, nullable=False, default=0)   # 是否已推送简历 1是 0否
    rating = db.Column(db.Integer, nullable=True)                       # 家长对教员的评分 1~5（完成订单后），null=未评
    created_at = db.Column(db.DateTime, nullable=False, server_default=db.func.now())
    updated_at = db.Column(db.DateTime, nullable=False, server_default=db.func.now(), onupdate=db.func.now())

    __table_args__ = (db.UniqueConstraint("tutor_order_id", "teacher_id", name="uk_application_order_teacher"),)


class Payment(db.Model):
    """收款流水（发布审核费）。"""
    __tablename__ = "payments"

    id = db.Column(_id(), primary_key=True, autoincrement=True)
    tutor_order_id = db.Column(_id(), db.ForeignKey("tutor_orders.id"), nullable=True)
    user_id = db.Column(_id(), db.ForeignKey("users.id"), nullable=False)
    amount = db.Column(db.Numeric(10, 2), nullable=False, default=50.00)
    status = db.Column(db.String(20), nullable=False, default="pending")
    remark = db.Column(db.String(200), nullable=False, default="")
    created_at = db.Column(db.DateTime, nullable=False, server_default=db.func.now())
    updated_at = db.Column(db.DateTime, nullable=False, server_default=db.func.now(), onupdate=db.func.now())


class Config(db.Model):
    """系统配置（客服微信、声明、广告等键值对）。"""
    __tablename__ = "config"

    id = db.Column(_id(), primary_key=True, autoincrement=True)
    key_name = db.Column(db.String(50), nullable=False, unique=True)
    value = db.Column(db.Text, nullable=True)
    updated_at = db.Column(db.DateTime, nullable=False, server_default=db.func.now(), onupdate=db.func.now())


class LlmCache(db.Model):
    """大模型结果缓存（软工课「带缓存」要求；CPU 推理慢时命中秒回）。"""
    __tablename__ = "llm_cache"

    id = db.Column(_id(), primary_key=True, autoincrement=True)
    input_hash = db.Column(db.String(64), nullable=False, unique=True)  # 模型+提示词的 SHA-256
    model = db.Column(db.String(50), nullable=False, default="")
    prompt = db.Column(db.Text, nullable=True)
    output = db.Column(db.Text, nullable=True)
    hit_count = db.Column(db.Integer, nullable=False, default=0)
    created_at = db.Column(db.DateTime, nullable=False, server_default=db.func.now())


class MatchLog(db.Model):
    """智能体匹配日志（决策分支命中 + 打分明细，可追溯）。"""
    __tablename__ = "match_logs"

    id = db.Column(_id(), primary_key=True, autoincrement=True)
    tutor_order_id = db.Column(_id(), db.ForeignKey("tutor_orders.id"), nullable=True)
    teacher_id = db.Column(_id(), db.ForeignKey("users.id"), nullable=True)
    score = db.Column(db.Numeric(5, 2), nullable=False, default=0)
    reason = db.Column(db.Text, nullable=True)             # LLM 生成的推荐理由
    branches = db.Column(db.JSON, nullable=True)           # 决策分支命中与打分明细
    llm_cache_id = db.Column(_id(), db.ForeignKey("llm_cache.id"), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, server_default=db.func.now())
