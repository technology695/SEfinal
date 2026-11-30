"""业务常量（与 sql/schema.sql 的枚举取值、数据库白名单保持一致）。"""

# 年级 / 学科 / 性别 / 时薪档位（筛选与输入校验共用）
GRADES = ["小学", "初中", "高中"]
SUBJECTS = ["语文", "数学", "英语", "物理", "历史", "化学", "生物", "政治", "地理", "体育", "音乐", "其他"]
GENDERS = ["男", "女", "不限"]
RATE_BUCKETS = ["80-100", "100-150", "150-200", "200+"]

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
