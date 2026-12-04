"""业务常量（与 sql/schema.sql 的枚举取值、数据库白名单保持一致）。"""

# 年级 / 学科 / 性别 / 时薪档位（筛选与输入校验共用）
GRADES = ["小学", "初中", "高中"]
SUBJECTS = ["语文", "数学", "英语", "物理", "化学", "生物", "历史", "政治", "地理", "体育", "音乐", "美术", "艺术", "其他"]
GENDERS = ["男", "女", "不限"]
RATE_BUCKETS = ["80-100", "100-150", "150-200", "200+"]

# 首页筛选：年级细筛（细粒度 → 存储的粗粒度年级）
GRADE_FILTER = [
    ("小学", ["一年级", "二年级", "三年级", "四年级", "五年级", "六年级"]),
    ("初中", ["初一", "初二", "初三"]),
    ("高中", ["高一", "高二", "高三"]),
]
GRADE_TO_CATEGORY = {g: cat for cat, gs in GRADE_FILTER for g in gs}

# 教材版本（首页筛选）
TEXTBOOK_VERSIONS = ["人教版", "部编版", "北师大版", "苏教版", "外研版", "其他"]

# 用户角色
ROLE_PARENT = "parent"      # 家长（发布需求）
ROLE_TEACHER = "teacher"    # 教员（接单）
ROLE_ADMIN = "admin"        # 管理员（审核）
ROLES = [ROLE_PARENT, ROLE_TEACHER, ROLE_ADMIN]

# 家教需求单状态机
ORDER_PENDING_PAYMENT = "pending_payment"  # 待付款
ORDER_PENDING_REVIEW = "pending_review"    # 待审核
ORDER_PUBLISHED = "published"              # 已发布
ORDER_REJECTED = "rejected"                # 已拒绝
ORDER_OFFLINE = "offline"                  # 已下架
ORDER_STATUSES = [
    ORDER_PENDING_PAYMENT,
    ORDER_PENDING_REVIEW,
    ORDER_PUBLISHED,
    ORDER_REJECTED,
    ORDER_OFFLINE,
]

# 接单状态机
APPLICATION_PENDING = "pending"      # 待确认
APPLICATION_ACCEPTED = "accepted"    # 已确认
APPLICATION_COMPLETED = "completed"  # 已完成
APPLICATION_CANCELLED = "cancelled"  # 已取消
APPLICATION_STATUSES = [
    APPLICATION_PENDING,
    APPLICATION_ACCEPTED,
    APPLICATION_COMPLETED,
    APPLICATION_CANCELLED,
]

# 付款状态
PAYMENT_PENDING = "pending"      # 待确认
PAYMENT_CONFIRMED = "confirmed"  # 已确认
PAYMENT_STATUSES = [PAYMENT_PENDING, PAYMENT_CONFIRMED]

# 简历审核状态
RESUME_PENDING = "pending"    # 待审核
RESUME_APPROVED = "approved"  # 已通过
RESUME_REJECTED = "rejected"  # 未通过
RESUME_STATUSES = [RESUME_PENDING, RESUME_APPROVED, RESUME_REJECTED]
