# 家教信息平台 · ER 图（实体关系图）

> 概念设计。用 Mermaid `erDiagram` 描述，可用 Typora / VS Code / GitHub 直接渲染为实体关系图；
> 转 PDF 时截图插入设计文档第 2 节「概念设计」。

## 关系一览（1:N 为主，唯一 1:1 是「用户—教员档案」）

```mermaid
erDiagram
    USERS ||--o| TEACHER_PROFILES : "拥有(1:0..1)"
    USERS ||--o{ TUTOR_ORDERS : "发布(1:N)"
    TUTOR_ORDERS ||--o{ APPLICATIONS : "被接单(1:N)"
    USERS ||--o{ APPLICATIONS : "报名(1:N)"
    TUTOR_ORDERS ||--o{ PAYMENTS : "产生流水(1:N)"
    USERS ||--o{ PAYMENTS : "付款(1:N)"
    TUTOR_ORDERS ||--o{ MATCH_LOGS : "被推荐(1:N)"
    USERS ||--o{ MATCH_LOGS : "被推荐为教员(1:N)"
    LLM_CACHE ||--o{ MATCH_LOGS : "命中缓存(1:N)"

    USERS {
        bigint id PK
        varchar username UK
        varchar password_hash
        varchar role
        varchar nickname
        varchar wechat
        varchar phone
        tinyint status
    }
    TEACHER_PROFILES {
        bigint id PK
        bigint user_id FK, UK
        varchar real_name
        varchar gender
        varchar school
        varchar degree
        varchar major
        json teach_grades
        json teach_subjects
        varchar region
        decimal expected_rate
        int experience_years
        decimal rating
    }
    TUTOR_ORDERS {
        bigint id PK
        varchar order_no
        varchar full_no
        bigint publisher_id FK
        varchar grade
        varchar subject
        varchar location
        varchar student_gender
        varchar teacher_requirement
        varchar hourly_rate
        varchar status
        tinyint is_deleted
    }
    LLM_CACHE {
        bigint id PK
        char input_hash UK
        varchar model
        text prompt
        text output
        int hit_count
    }
    APPLICATIONS {
        bigint id PK
        bigint tutor_order_id FK
        bigint teacher_id FK
        varchar status
        varchar message
    }
    PAYMENTS {
        bigint id PK
        bigint tutor_order_id FK
        bigint user_id FK
        decimal amount
        varchar status
    }
    MATCH_LOGS {
        bigint id PK
        bigint tutor_order_id FK
        bigint teacher_id FK
        decimal score
        text reason
        json branches
        bigint llm_cache_id FK
    }
    CONFIG {
        bigint id PK
        varchar key_name UK
        text value
    }
```

## 关键设计说明

- **USERS — TEACHER_PROFILES**：`1 : 0..1`（一个用户最多一份教员档案，`user_id` 唯一外键）。
- **USERS — TUTOR_ORDERS / APPLICATIONS / PAYMENTS**：均为 `1 : N`，分别表示「发布需求」「报名接单」「付款」。
- **TUTOR_ORDERS — APPLICATIONS**：`1 : N`，且 `(tutor_order_id, teacher_id)` 唯一，防止同一教员重复接单。
- **TUTOR_ORDERS — PAYMENTS / MATCH_LOGS**：外键可空（`payments.tutor_order_id`、`match_logs.tutor_order_id/teacher_id` 均可为空），故关系为 `0..N` 侧。
- **LLM_CACHE — MATCH_LOGS**：`1 : N`，记录推荐命中哪条缓存（`llm_cache_id`）。
- **CONFIG**：独立键值表，无外键关系。
- 符号约定：`||` 恰一、`o|` 零或一、`o{` 零或多；`PK` 主键、`FK` 外键、`UK` 唯一。
