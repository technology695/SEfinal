# UML 三图（Mermaid）

> 用 Typora / VS Code / GitHub 直接渲染；转 PDF 时截图插入报告第 5、16.5 章。

## 1. 用例图

```mermaid
graph LR
    P((家长)) --> UC1[发布/编辑需求单]
    P --> UC2[查看教员列表]
    P --> UC3[智能找老师]
    P --> UC4[智能咨询]
    T((教员)) --> UC5[查看需求单]
    T --> UC6[接单/改接单状态]
    T --> UC7[智能找学生]
    T --> UC4
    A((管理员)) --> UC8[审核需求单]
    A --> UC9[上架/下架]
    AG((智能体)) --> UC10[自然语言解析]
    AG --> UC11[匹配推荐]
    AG --> UC12[问答生成]
    UC3 -.依赖.-> UC10
    UC3 -.依赖.-> UC11
    UC7 -.依赖.-> UC11
    UC4 -.依赖.-> UC12
```

## 2. 类图

```mermaid
classDiagram
    class User {
      +id
      +username
      +password_hash
      +role
      +nickname
      +wechat
      +phone
      +status
    }
    class TeacherProfile {
      +user_id
      +real_name
      +gender
      +school
      +degree
      +major
      +teach_grades
      +teach_subjects
      +region
      +expected_rate
      +experience_years
      +intro
      +rating
    }
    class TutorOrder {
      +order_no
      +full_no
      +publisher_id
      +grade
      +subject
      +location
      +student_gender
      +teacher_requirement
      +hourly_rate
      +status
      +is_deleted
    }
    class Application {
      +tutor_order_id
      +teacher_id
      +status
      +message
    }
    class MatchLog {
      +tutor_order_id
      +teacher_id
      +score
      +reason
      +branches
      +llm_cache_id
    }
    class LlmCache {
      +input_hash
      +model
      +prompt
      +output
      +hit_count
    }
    User "1" --> "0..1" TeacherProfile : profile
    User "1" --> "*" TutorOrder : 发布
    TutorOrder "1" --> "*" Application : 被接单
    User "1" --> "*" Application : 接单
    TutorOrder "1" --> "*" MatchLog : 被推荐
    LlmCache "1" --> "*" MatchLog : 命中

    class ParserAgent {
      +perceive(text)
      +decide(text)
      +execute(data)
      +run(text)
    }
    class MatcherAgent {
      +perceive(teachers)
      +decide(req, teachers, top_n)
      +execute(data, top_n)
      +run(req, teachers, top_n)
    }
    class OrderMatcherAgent {
      +decide(req, orders, top_n)
      +execute(data, top_n)
      +run(req, orders, top_n)
    }
    class AdvisorAgent {
      +perceive(q)
      +decide(q)
      +execute(text)
      +run(q)
    }
    class AssistantAgent {
      +perceive(text)
      +decide(intent, text)
      +execute(decision)
      +run(text)
    }
    AssistantAgent --> ParserAgent
    AssistantAgent --> MatcherAgent
    AssistantAgent --> OrderMatcherAgent
    AssistantAgent --> AdvisorAgent
    AssistantAgent --> MatchLog
```

## 3. 顺序图（智能助手一次问答）

```mermaid
sequenceDiagram
    participant U as 用户
    participant FE as assistant.html
    participant R as /api/agent/assistant
    participant A as AssistantAgent
    participant P as ParserAgent
    participant M as MatcherAgent
    participant DB as MySQL
    U->>FE: 输入「找初中数学女老师」
    FE->>R: POST {text}
    R->>A: run(text)
    A->>A: perceive() → intent=match_teacher
    A->>P: run(text) 抽取结构化需求
    P->>DB: llm_cache 查/写
    P-->>A: requirement{subject:数学,grade:初中,teacher_gender:女}
    A->>A: _query_teachers() 读 ORM 教员
    A->>M: run(requirement, teachers)
    M->>M: coarse_ok 粗筛 + LLM 精排 + 性别加分
    M-->>A: recommendations[张老师…]
    A->>DB: log_match() 写 match_logs
    A-->>R: {intent, recommendations}
    R-->>FE: JSON
    FE-->>U: 渲染教员卡片（可跳转接单）
```
