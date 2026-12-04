# 家教信息平台

一个「一套成品、两门课复用」的家教信息平台：**软件工程课**讲面向对象 + 大模型智能体，**数据库课**讲 MySQL 设计与增删改查。

- 家长发布家教需求（支持**自然语言直接发布**，大模型解析成结构化字段）
- 教员注册建档，被**匹配推荐智能体**推荐给匹配的需求单
- 管理员后台：收款确认、审核、编辑、下架、删除、系统设置

---

## 一、技术栈

| 层 | 技术 |
|---|---|
| 后端 | Python + Flask + SQLAlchemy（纯面向对象） |
| 数据库 | MySQL 5.7（phpStudy 自带，兼容 8） |
| 大模型 | Ollama + Qwen2.5（本地开源，OpenAI 兼容接口） |
| 前端 | Bootstrap + 原生 JS |

---

## 二、目录结构

```
家教平台大作业/
├── app/                      # Flask 应用包
│   ├── __init__.py           # 应用工厂 create_app()
│   ├── config.py             # 配置（数据库连接 + Ollama）
│   ├── extensions.py         # db = SQLAlchemy()
│   ├── constants.py          # 业务常量 / 枚举白名单
│   ├── models.py             # 8 张表的 ORM 模型（类图来源）
│   ├── agent/                # 智能体模块（感知-决策-执行闭环）
│   │   ├── llm_client.py     # Ollama 客户端 + 结果缓存
│   │   ├── parser.py         # 需求解析智能体（自然语言 → 结构化）
│   │   ├── matcher.py        # 家长找老师匹配智能体
│   │   ├── order_matcher.py  # 老师找学生反向匹配智能体
│   │   ├── advisor.py        # 通用咨询问答智能体
│   │   ├── assistant.py      # 意图路由 + 编排（统一入口）
│   │   └── logs.py           # 匹配日志落库（决策留痕）
│   ├── routes/               # 路由
│   └── templates/            # 页面
├── sql/schema.sql            # 建表 DDL + 数据字典（数据库课核心）
├── scripts/
│   ├── init_db.py            # 建库建表
│   ├── seed_demo.py          # 写入演示数据
│   └── setup_ollama.bat      # 配置 Ollama 模型目录到 D 盘
├── install.bat               # 一键装依赖
├── 启动.bat                  # 一键启动
└── run.py                    # 入口
```

---

## 三、快速开始（按顺序）

### 第 1 步：装 phpStudy（提供 MySQL + phpMyAdmin）

1. 到 [phpStudy 官网](https://www.xp.cn) 下载，**安装目录选 D 盘**（如 `D:\phpstudy_pro`）。
2. 打开 phpStudy，**启动 MySQL**。默认账号 `root`，密码 `root`（如不同，用环境变量覆盖，见下）。
3. 本项目只用到它的 **MySQL 服务**，不涉及 PHP。

### 第 2 步：装 Ollama 并导入模型（大模型智能体用）

1. 到 [ollama.com/download](https://ollama.com/download) 下载 Windows 版，**安装目录改到 D 盘**（官网慢可走 [GitHub Releases](https://github.com/ollama/ollama/releases)）。
2. 双击 `scripts\setup_ollama.bat`：把模型目录 `OLLAMA_MODELS` 指向 D 盘，并从阿里魔搭（ModelScope，国内 CDN）下载 GGUF 后导入为 `qwen2.5:1.5b`。
   > 说明：`ollama pull` 只能走 Ollama 官方仓库（国内很慢），所以本项目改成「手动下 GGUF + `ollama create` 导入」，又快又稳。

### 第 3 步：安装 Python 依赖

双击 `install.bat`（会创建 `venv` 并安装依赖），或手动：

```bash
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

### 第 4 步：建库建表 + 写演示数据

```bash
python scripts\init_db.py      # 建库 + 建 8 张表
python scripts\seed_demo.py    # 写入管理员/教员/需求单
```

> 等价地在 phpMyAdmin 里整体执行 `sql/schema.sql` 也可以（数据库课现场演示用这个）。

### 第 5 步：启动

双击 `启动.bat`，浏览器打开 http://127.0.0.1:5000

---

## 四、数据库连接配置

默认 `root/root@127.0.0.1:3306/tutor_platform`。如需覆盖，设置环境变量后再启动：

```bash
set DB_USER=root
set DB_PASSWORD=你的密码
set DB_NAME=tutor_platform
```

---

## 五、智能体说明（软工课重点）

统一入口 `AssistantAgent` 做意图路由（咨询 / 找老师 / 找学生），分发到五个智能体，全部走「感知 → 决策 → 执行」闭环，属于**大模型型**（本地 Ollama + Qwen2.5，带缓存）：

| 智能体 | 感知 perceive | 决策 decide | 执行 execute |
|---|---|---|---|
| AssistantAgent（意图路由） | 识别 chat / 找老师 / 找学生 | 分发到对应智能体 | 写 match_logs + 补全卡片 |
| ParserAgent（需求解析） | 家长自然语言 | LLM 抽取结构化字段 | 白名单校验 + 序列化 |
| MatcherAgent（找老师） | 结构化需求 + 教员档案 | 规则粗筛 + LLM 精排 + 性别加分 | Top-N + 推荐理由 |
| OrderMatcherAgent（找学生） | 老师授课偏好 + 需求单 | 规则粗筛 + LLM 精排 | 推荐需求单 |
| AdvisorAgent（咨询） | 家教常见问题 | LLM 生成回答 | 规整文本 |

- **缓存**：所有 LLM 输出按「模型+提示词」哈希存入 `llm_cache` 表，命中秒回（CPU 环境下的关键优化，也是软工课「带缓存」的及格点）。
- **可追溯**：匹配结果写入 `match_logs` 表，记录决策分支与打分明细，便于报告「智能体决策正确性验证」。

---

## 六、两份报告的侧重点

- **数据库课（实验17-18，现场路演）**：`sql/schema.sql` 的数据字典、ER 图、三范式、主外键/参照完整性；现场用 phpMyAdmin 演示 `users / teacher_profiles / tutor_orders / applications / payments` 的增删改查与状态流转。
- **软件工程课（只交报告，16 章）**：`models.py` 的面向对象类设计（对应类图）、`agent/` 的智能体设计专章（第 16 章）、UML 用例图/类图/顺序图、一键启动部署（install.bat / 启动.bat）。

## 六点五、文档与导出

| 目录 / 文件 | 内容 |
|---|---|
| `docs/数据库/` | 实验报告、需求文档、设计文档、数据字典、测试用例、**PPT 提纲（14 张）**、ER 图（`.md` + `.png`） |
| `docs/软工/` | 16 章报告、UML 三图、团队贡献量表 |
| `docs/说明文档-板块与作业要求对应.md` | 逐板块对应两门课的评分点 |
| `docs/导出/` | 由 Markdown 生成的 docx / PDF / Excel（不入库） |

```bash
python scripts/build_docs.py --pdf        # 全部报告 → docx + PDF（需 Word）
python scripts/build_contribution_xlsx.py # 团队贡献量表 Excel
python scripts/render_er.py               # ER 图 → docs/数据库/ER图.png
```

---

## 七、常见问题

- **首页点「智能解析」报连接失败？** 确认 Ollama 已启动（默认监听 `http://localhost:11434`），且已导入模型 `qwen2.5:1.5b`（`ollama list` 能看到）。
- **启动报数据库连接错误？** 确认 phpStudy 的 MySQL 已启动、账号密码正确，并已执行 `init_db.py` 建库建表。
- **想换更大的模型？** 设环境变量 `LLM_MODEL=qwen2.5:3b`（或 7b）并导入对应模型即可；CPU 无独显、内存吃紧时建议保持 1.5b。
