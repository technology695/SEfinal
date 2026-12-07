# 家教信息平台

基于 Flask 和 SQLAlchemy 的家教需求发布与教员匹配演示项目。家长可以发布需求、查看接单；教员可以建档、浏览需求并接单；管理员可以审核和管理需求。项目提供基于 DeepSeek 云端 API 或本地 Ollama 的自然语言解析与智能推荐。

> 课程演示项目。预置账号、密码和密钥仅供本地演示，请勿直接用于公网或生产环境。

## 一键启动（Docker Compose）

**前提：**已安装 Git、Docker Desktop 和 Docker Compose，并已启动 Docker 的 Linux 容器引擎。首次运行需要联网下载镜像及依赖。Windows 用户若要求镜像放在 E 盘，请先在 Docker Desktop 的设置中把磁盘镜像位置迁到 E 盘；请把仓库也克隆到 E 盘。

在 PowerShell 中执行（如已克隆，请跳过第一行并在项目目录执行第二行）：

```powershell
git clone https://github.com/technology695/SEfinal.git
cd SEfinal; docker compose up -d --build
```

打开 <http://127.0.0.1:5000>。首次启动会等待 MySQL 就绪，自动创建表和演示数据；可以用 `docker compose logs -f web` 查看进度。停止服务使用 `docker compose down`。MySQL 数据与上传文件保存在项目的 `docker-data/` 文件夹；删除该文件夹会删除本地容器数据。

已有旧版演示数据库且需要补充新数据时，在项目目录执行：

```powershell
docker compose exec web python scripts/expand_demo.py
docker compose exec web python scripts/ensure_teacher1.py
```

脚本以固定的演示账号和单号识别数据，可重复执行，不会覆盖原有记录。全新演示库包含约 100 条需求、20 个家长和 16 个教员；有原有数据时总数可能更多。若旧库没有 `parent1`，请先确认数据库和备份，脚本不会自动修改非演示账号。已有的 `teacher1` 账号也不会被重置。

### 演示账号

| 角色 | 用户名 | 密码 |
| --- | --- | --- |
| 管理员 | `admin` | `admin123` |
| 家长 | `parent1` | `123456` |
| 教员 | `teacher_math` | `123456` |
| 教员 | `teacher1` | `123456` |
| 新增家长 | `demo_parent_01` 至 `demo_parent_19` | `123456` |
| 新增教员 | `demo_teacher_01` 至 `demo_teacher_10` | `123456` |

所有样例均为虚构演示数据。已有库的账号密码不会被补充脚本重置。

## Linux 服务器（无 Docker）

服务器没有 Docker 权限时，可直接用 Python 虚拟环境 + SQLite：

```bash
python3 -m venv .venv
curl -fsSL https://bootstrap.pypa.io/get-pip.py -o /tmp/get-pip.py
.venv/bin/python /tmp/get-pip.py
.venv/bin/python -m pip install -r requirements.txt
cp .env.example .env   # 填写 DeepSeek 配置
./start-server.sh
```

默认监听 `0.0.0.0:5000`，数据保存在项目下的 `data/`。可用 `TUTOR_HOST`、`TUTOR_PORT`、`TUTOR_DATA_DIR` 覆盖。此模式不需要 MySQL、Ollama 或 GPU，DeepSeek 调用仍走 HTTP API。

如果课程要求必须使用 MySQL，但服务器没有 Docker 权限或 root，可在用户目录运行便携 MySQL，具体步骤见 [DEPLOYMENT.md](DEPLOYMENT.md)。

## Windows 免安装版

如果已取得交付包，双击 `TutorPlatform.exe` 即可（单文件，无需 `_internal` 目录）。程序自动打开浏览器；关闭启动窗口可停止。首次启动会自动建库并写入演示数据（约 100 条需求、20 位家长、16 位教员）。默认数据库与上传文件保存在 exe 同目录的 `家教平台运行数据` 文件夹；若该位置不可写，则回退到 `%LOCALAPPDATA%\家教平台运行数据`。设置环境变量 `TUTOR_DATA_DIR` 可指定其它位置。此版本使用 SQLite，和 Compose 的 MySQL 数据相互独立。EXE 需单独获取交付包，不由 Git 仓库自动提供。

## 智能功能（可选）

基础页面与数据演示无需安装模型。自然语言解析、智能推荐和助手支持两种后端，通过 `AI_PROVIDER` 选择：

- `AI_PROVIDER=deepseek`：Compose 的默认值。由 Flask 后端读取 `DEEPSEEK_API_KEY` 调用云端 API，不需要 Ollama、模型或 GPU。云端接口按量计费，**要求登录后才能调用**。
- `AI_PROVIDER=ollama`：本机 Ollama + `qwen2.5:1.5b`，不需要 API Key，适合 Windows 免安装版离线演示。

### DeepSeek 云端模式

在项目目录创建 `.env`（不要提交到 Git）：

```dotenv
AI_PROVIDER=deepseek
DEEPSEEK_API_KEY=你的密钥
DEEPSEEK_BASE_URL=https://api.deepseek.com
LLM_MODEL=deepseek-flash
SECRET_KEY=一个稳定的随机值
MYSQL_PASSWORD=独立的数据库密码
MYSQL_ROOT_PASSWORD=独立的数据库 root 密码
```

启动：

```powershell
docker compose -p sefinal-z up -d --build
```

`DEEPSEEK_BASE_URL` 使用中转服务时改成对应地址；`LLM_MODEL` 以该服务支持的模型名为准。云端模式下页面不会显示 Ollama 安装入口，`/api/agent/runtime/provision` 也会被禁用。密钥错误、余额不足、限流和连接失败只返回中文提示，不回传 API 原始错误。

### 本地 Ollama 模式

Windows 免安装版内置了自动安装：打开任意 AI 页面（智能助手 / 发布需求 / 需求详情推荐）时，程序会检测本机是否已有可用的 Ollama 和模型：

- 已安装 Ollama 且模型已就绪：直接使用，无提示。
- 已安装 Ollama 但缺模型：页面提示点击「一键安装 AI 组件」，自动下载模型（约 1GB）。
- 未安装 Ollama：页面提示点击「一键安装 AI 组件」，程序自动下载安装包（约 1.8GB）、静默安装（无需管理员权限）、启动服务并下载模型，全程有进度条。
- 安装失败或未联网：页面显示原因，基础功能不受影响，可稍后重试。

源码方式运行时可手动配置。若要把模型放在 E 盘，在启动 Ollama 服务前将 `OLLAMA_MODELS` 设置到 E 盘的目录，然后执行：

```powershell
ollama pull qwen2.5:1.5b
```

默认本机服务地址为 `http://localhost:11434`，Compose 从容器访问 `http://host.docker.internal:11434`。可使用 `OLLAMA_BASE_URL` 和 `LLM_MODEL` 配置模型服务和名称。Ollama 未运行或模型未安装时，智能功能不可用，但网页基础功能不依赖模型。

## 配置与数据

Compose 默认使用本地演示密码。可在启动前通过环境变量 `MYSQL_ROOT_PASSWORD`、`MYSQL_PASSWORD` 和 `SECRET_KEY` 指定值。MySQL 首次初始化后，仅修改环境变量不会自动更新已有数据库账号密码。默认只将网页端口绑定到本机 `127.0.0.1`。`AI_PROVIDER`、`DEEPSEEK_API_KEY`、`DEEPSEEK_BASE_URL` 和 `LLM_MODEL` 用于选择 AI 后端。

源码本地运行也可设置 `DATABASE_URL` 指定数据库；未设置时原配置使用 MySQL（见 `app/config.py`）。数据库课程用建表文件位于 `sql/schema.sql`，演示数据脚本位于 `scripts/seed_demo.py` 和 `scripts/expand_demo.py`。

## 项目结构

```text
app/                 Flask 应用、模型、路由、智能体与模板
scripts/             初始化、样例数据和文档脚本
sql/schema.sql       MySQL 建表脚本
docs/                课程设计资料
tests/               后端单元测试
launcher.py          本地免安装版及容器入口
start-server.sh      Linux venv + SQLite 启动脚本
.env.example         配置模板（复制为 .env）
Dockerfile           Web 镜像构建文件
docker-compose.yml   Web 与 MySQL 编排
```

## 常见问题

- **网页打不开：**先检查 Docker 引擎、`docker compose ps` 和 `docker compose logs web`，确认本机 5000 端口未被其他程序占用。
- **智能功能请求失败：**确认 Ollama 服务和模型已启动，并检查容器能访问的模型服务地址。
- **想保留数据：**备份 `docker-data/`，Windows 免安装版则备份 exe 同目录的 `家教平台运行数据` 文件夹（或 `%LOCALAPPDATA%\家教平台运行数据`）。两种部署的数据不会自动同步。
