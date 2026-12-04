-- ============================================================
-- 家教信息平台 · 数据库建表脚本（MySQL 5.7/8，JSON 类型 5.7+ 均支持）
-- 用途：数据库课「实验17-18」数据字典 + 软工课「数据库设计」章节
-- 使用：在 phpMyAdmin 或 mysql 命令行整体执行本文件即可
-- ============================================================

CREATE DATABASE IF NOT EXISTS `tutor_platform`
  DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE `tutor_platform`;

-- ------------------------------------------------------------
-- 1. 用户表（三种角色：parent 家长 / teacher 教员 / admin 管理员）
-- ------------------------------------------------------------
CREATE TABLE `users` (
  `id`            BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '用户ID',
  `username`      VARCHAR(50)  NOT NULL COMMENT '登录名',
  `password_hash` VARCHAR(255) NOT NULL COMMENT '密码哈希',
  `role`          VARCHAR(20)  NOT NULL DEFAULT 'parent' COMMENT '角色：parent/teacher/admin',
  `nickname`      VARCHAR(50)  NOT NULL DEFAULT '' COMMENT '昵称',
  `wechat`        VARCHAR(50)  NOT NULL DEFAULT '' COMMENT '微信号',
  `phone`         VARCHAR(20)  NOT NULL DEFAULT '' COMMENT '手机号',
  `status`        TINYINT      NOT NULL DEFAULT 1 COMMENT '状态：1正常 0禁用',
  `created_at`    DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at`    DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_users_username` (`username`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='用户表';

-- ------------------------------------------------------------
-- 2. 教员档案表（智能体「感知」输入；一个教员一份）
-- ------------------------------------------------------------
CREATE TABLE `teacher_profiles` (
  `id`               BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '档案ID',
  `user_id`          BIGINT UNSIGNED NOT NULL COMMENT '关联用户ID（教员）',
  `real_name`        VARCHAR(50)  NOT NULL DEFAULT '' COMMENT '真实姓名',
  `employee_no`      VARCHAR(20)  NOT NULL DEFAULT '' COMMENT '教员工号，注册时顺序分配，如 T001',
  `gender`           VARCHAR(10)  NOT NULL DEFAULT '不限' COMMENT '教员性别：男/女/不限',
  `school`           VARCHAR(100) NOT NULL DEFAULT '' COMMENT '院校',
  `degree`           VARCHAR(50)  NOT NULL DEFAULT '' COMMENT '学历',
  `major`            VARCHAR(100) NOT NULL DEFAULT '' COMMENT '专业',
  `teach_grades`     JSON NULL COMMENT '可教年级，如 ["小学","初中"]',
  `teach_subjects`   JSON NULL COMMENT '可教科目，如 ["数学","物理"]',
  `region`           VARCHAR(50)  NOT NULL DEFAULT '' COMMENT '所在区域/地铁沿线',
  `expected_rate`    DECIMAL(10,2) NOT NULL DEFAULT 0 COMMENT '期望时薪',
  `experience_years` INT          NOT NULL DEFAULT 0 COMMENT '教龄（年）',
  `free_time`        VARCHAR(200) NOT NULL DEFAULT '' COMMENT '空闲时间',
  `intro`            TEXT COMMENT '简历简介',
  `resume_filename`      VARCHAR(255) NULL COMMENT '简历文件（服务器存储名）',
  `resume_original_name` VARCHAR(255) NULL COMMENT '简历原始文件名',
  `resume_status`    VARCHAR(20)  NOT NULL DEFAULT 'pending' COMMENT '简历审核状态：pending/approved/rejected',
  `resume_reason`    VARCHAR(200) NOT NULL DEFAULT '' COMMENT '简历审核不通过原因',
  `rating`           DECIMAL(2,1) NOT NULL DEFAULT 5.0 COMMENT '评价分（平均值）',
  `rating_count`     INT          NOT NULL DEFAULT 0 COMMENT '累计评分次数',
  `verified`         TINYINT      NOT NULL DEFAULT 0 COMMENT '是否认证：1是 0否',
  `created_at`       DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at`       DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_teacher_user` (`user_id`),
  CONSTRAINT `fk_teacher_user` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='教员档案表';

-- ------------------------------------------------------------
-- 3. 家教需求单表（家长发布的家教信息）
-- ------------------------------------------------------------
CREATE TABLE `tutor_orders` (
  `id`                  BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '需求单ID',
  `order_no`            VARCHAR(30)  NOT NULL COMMENT '短单号（顺序递增）',
  `full_no`             VARCHAR(30)  NOT NULL DEFAULT '' COMMENT '长单号 YL+日期+序号',
  `publisher_id`        BIGINT UNSIGNED NOT NULL COMMENT '发布家长ID',
  `grade`               VARCHAR(20)  NOT NULL COMMENT '年级：小学/初中/高中',
  `subject`             VARCHAR(20)  NOT NULL COMMENT '学科',
  `location`            VARCHAR(100) NOT NULL COMMENT '上课地点（至少到地铁站）',
  `student_gender`      VARCHAR(10)  NOT NULL DEFAULT '不限' COMMENT '学生性别',
  `teacher_requirement` VARCHAR(500) NOT NULL DEFAULT '' COMMENT '教员要求',
  `hourly_rate`         VARCHAR(30)  NOT NULL COMMENT '时薪展示值，如 120 或 90-130',
  `rate_value`          DECIMAL(10,2) NOT NULL DEFAULT 0 COMMENT '时薪数值（范围取中间值）',
  `rate_bucket`         VARCHAR(20)  NOT NULL DEFAULT '' COMMENT '时薪档位：80-100/100-150/150-200/200+',
  `textbook_version`    VARCHAR(100) NOT NULL DEFAULT '' COMMENT '教材版本',
  `student_info`        VARCHAR(500) NOT NULL DEFAULT '' COMMENT '学生基本情况',
  `contact_wechat`      VARCHAR(50)  NOT NULL DEFAULT '' COMMENT '家长微信（仅管理员可见）',
  `status`              VARCHAR(20)  NOT NULL DEFAULT 'pending_payment' COMMENT '状态：pending_payment/pending_review/published/rejected/offline',
  `reject_reason`       VARCHAR(200) NOT NULL DEFAULT '' COMMENT '拒绝原因',
  `is_deleted`          TINYINT      NOT NULL DEFAULT 0 COMMENT '软删除标记',
  `created_at`          DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at`          DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  `published_at`        DATETIME     NULL COMMENT '发布时间',
  PRIMARY KEY (`id`),
  KEY `idx_orders_status` (`status`),
  KEY `idx_orders_grade_subject` (`grade`, `subject`),
  KEY `idx_orders_rate_bucket` (`rate_bucket`),
  CONSTRAINT `fk_order_publisher` FOREIGN KEY (`publisher_id`) REFERENCES `users` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='家教需求单表';

-- ------------------------------------------------------------
-- 4. 大模型结果缓存表（软工课「带缓存」要求）
-- ------------------------------------------------------------
CREATE TABLE `llm_cache` (
  `id`         BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '缓存ID',
  `input_hash` CHAR(64)     NOT NULL COMMENT '模型+提示词的 SHA-256',
  `model`      VARCHAR(50)  NOT NULL DEFAULT '' COMMENT '模型名',
  `prompt`     TEXT COMMENT '输入提示词',
  `output`     TEXT COMMENT '输出结果',
  `hit_count`  INT          NOT NULL DEFAULT 0 COMMENT '缓存命中次数',
  `created_at` DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_llm_cache_hash` (`input_hash`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='大模型结果缓存表';

-- ------------------------------------------------------------
-- 5. 接单记录表（教员对某需求单报名）
-- ------------------------------------------------------------
CREATE TABLE `applications` (
  `id`             BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '接单记录ID',
  `tutor_order_id` BIGINT UNSIGNED NOT NULL COMMENT '需求单ID',
  `teacher_id`     BIGINT UNSIGNED NOT NULL COMMENT '接单教员ID',
  `status`         VARCHAR(20)  NOT NULL DEFAULT 'pending' COMMENT '状态：pending/accepted/completed/cancelled',
  `message`        VARCHAR(500) NOT NULL DEFAULT '' COMMENT '教员留言',
  `resume_pushed`  TINYINT      NOT NULL DEFAULT 0 COMMENT '是否已推送简历：1是 0否',
  `rating`         INT          NULL COMMENT '家长对教员的评分 1~5（完成订单后），null=未评',
  `created_at`     DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at`     DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_application_order_teacher` (`tutor_order_id`, `teacher_id`),
  CONSTRAINT `fk_application_order` FOREIGN KEY (`tutor_order_id`) REFERENCES `tutor_orders` (`id`),
  CONSTRAINT `fk_application_teacher` FOREIGN KEY (`teacher_id`) REFERENCES `users` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='接单记录表';

-- ------------------------------------------------------------
-- 6. 收款流水表（发布审核费）
-- ------------------------------------------------------------
CREATE TABLE `payments` (
  `id`             BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '流水ID',
  `tutor_order_id` BIGINT UNSIGNED NULL COMMENT '关联需求单ID',
  `user_id`        BIGINT UNSIGNED NOT NULL COMMENT '付款人ID',
  `amount`         DECIMAL(10,2) NOT NULL DEFAULT 50.00 COMMENT '金额',
  `status`         VARCHAR(20)  NOT NULL DEFAULT 'pending' COMMENT '状态：pending/confirmed',
  `remark`         VARCHAR(200) NOT NULL DEFAULT '' COMMENT '备注',
  `created_at`     DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  `updated_at`     DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  PRIMARY KEY (`id`),
  CONSTRAINT `fk_payment_order` FOREIGN KEY (`tutor_order_id`) REFERENCES `tutor_orders` (`id`),
  CONSTRAINT `fk_payment_user` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='收款流水表';

-- ------------------------------------------------------------
-- 7. 智能体匹配日志表（决策分支命中 + 打分明细，可追溯）
-- ------------------------------------------------------------
CREATE TABLE `match_logs` (
  `id`             BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '日志ID',
  `tutor_order_id` BIGINT UNSIGNED NULL COMMENT '需求单ID（老师自由文本找老师时为空）',
  `teacher_id`     BIGINT UNSIGNED NULL COMMENT '被推荐教员ID',
  `score`          DECIMAL(5,2)  NOT NULL DEFAULT 0 COMMENT '匹配分',
  `reason`         TEXT COMMENT 'LLM 生成的推荐理由',
  `branches`       JSON NULL COMMENT '决策分支命中与打分明细',
  `llm_cache_id`   BIGINT UNSIGNED NULL COMMENT '命中的缓存ID',
  `created_at`     DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  PRIMARY KEY (`id`),
  KEY `idx_match_log_order` (`tutor_order_id`),
  CONSTRAINT `fk_match_log_order` FOREIGN KEY (`tutor_order_id`) REFERENCES `tutor_orders` (`id`),
  CONSTRAINT `fk_match_log_teacher` FOREIGN KEY (`teacher_id`) REFERENCES `users` (`id`),
  CONSTRAINT `fk_match_log_cache` FOREIGN KEY (`llm_cache_id`) REFERENCES `llm_cache` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='智能体匹配日志表';

-- ------------------------------------------------------------
-- 8. 系统配置表（客服微信、声明、广告等键值对）
-- ------------------------------------------------------------
CREATE TABLE `config` (
  `id`         BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '配置ID',
  `key_name`   VARCHAR(50) NOT NULL COMMENT '配置键',
  `value`      TEXT COMMENT '配置值',
  `updated_at` DATETIME    NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_config_key` (`key_name`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='系统配置表';
