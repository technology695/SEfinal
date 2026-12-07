# SEfinal 服务器部署记录

更新日期：2026-12-07。服务器：`<server-user>@<server-host>`，项目目录：`/home/<server-user>/SEfinal`。

> 为避免公开仓库暴露内网信息，本文档中的服务器地址和账号使用占位符；完整信息见本地交接文档。

## 当前运行方式

| 组件 | 配置 |
| --- | --- |
| Web | Flask + waitress，监听 `0.0.0.0:5000`，访问 `http://<server-host>:5000` |
| Python | 项目内 `.venv`（Python 3.10，pip 通过 `get-pip.py` 引导） |
| 数据库 | 官方 MySQL 8.0.46 便携实例，监听 `127.0.0.1:3307` |
| 数据目录 | `mysql-data/`；undo 目录 `mysql-undo/` |
| MySQL 程序 | `.mysql/`；`libaio` 依赖在 `.deps/` |
| AI | `AI_PROVIDER=deepseek`，由 Flask 后端通过 HTTP 调用 `api.deepseek.com` |
| 密钥 | 项目根目录 `.env`，权限 `600`，不提交 Git |
| 进程 | tmux 会话 `sefinal`，socket 为项目内 `.tmux.sock` |

SQLite 模式不再使用。`launcher.py` 检测到 `.env` 里的 `DATABASE_URL` 后直接连接 MySQL。

## 启动 / 停止

启动 MySQL 和 Web（MySQL 未运行时会先拉起）：

```bash
cd /home/<server-user>/SEfinal
tmux -S "$PWD/.tmux.sock" new-session -d -s sefinal ./start-all.sh
```

查看日志：

```bash
tmux -S "$PWD/.tmux.sock" capture-pane -p -t sefinal
```

停止 Web：

```bash
tmux -S "$PWD/.tmux.sock" kill-session -t sefinal
```

停止 MySQL（密码从 `.env` 读取，不要手打进命令历史）：

```bash
cd /home/<server-user>/SEfinal
set -a; . ./.env; set +a
MYSQL_PWD="$MYSQL_ROOT_PASSWORD" .mysql/bin/mysqladmin \
  --no-defaults --socket="$PWD/.mysql-run/mysql.sock" -u root shutdown
```

## 验证

```bash
curl http://127.0.0.1:5000/api/health
.venv/bin/python -m unittest discover -s tests -v
```

2026-12-07 实测：

- `SELECT VERSION()` 返回 `8.0.46`，数据库 `tutor_platform`，37 个用户、100 条需求单。
- 登录、`/api/agent/parse`、`/api/agent/assistant`、`/api/agent/match` 均返回 200。
- 助手约 1.28 秒，推荐约 1.36 秒；重复解析命中 `llm_cache`，约 0.01–0.02 秒。
- 从本机通过 `http://<server-host>:5000` 访问 `/api/health` 和 `/login` 均为 200。

## 注意事项

1. **没有 systemd/root 自启**。服务器重启后需要重新执行上面的 `start-all.sh`。如果允许，建议申请 docker 组后用 Compose，或申请 systemd user unit。
2. **MySQL 是用户目录下的私有实例**，不是系统服务；不要用 `killall mysqld` 清理，只操作本项目的 socket 和 PID。
3. **端口暴露**：Web 当前绑定 `0.0.0.0:5000`，校园网内可访问；MySQL 只绑定 `127.0.0.1:3307`。公开演示前应修改默认演示账号密码，并限制 DeepSeek 付费调用量。
4. **共用账号**：`.env` 权限 600，但共用 `<server-user>` 账号的其他使用者仍可能读取。长期运行建议独立账号或学校密钥管理。
5. **隐藏目录问题**：MySQL 8.0.46 在 `.mysql-data` 这类隐藏数据目录下会出现 undo tablespace 启动错误；因此数据目录改为非隐藏的 `mysql-data/` 和 `mysql-undo/`。
6. **代码状态**。本轮改动已整理到 Git；以 GitHub `main` 分支为准。

## 本轮代码改动

- `app/config.py`：`AI_PROVIDER`、DeepSeek 配置、模型/超时默认值。
- `app/agent/llm_client.py`：Ollama/DeepSeek 双后端、云端缓存隔离、空响应不缓存、关闭思考模式。
- `app/routes/agent.py`：云端模式登录校验、中文错误、禁用 Ollama 安装入口。
- `app/agent/runtime.py`：云端模式状态快照与空模型处理。
- `launcher.py`：仅 Ollama 模式启动本地运行时，支持 `TUTOR_HOST`/`TUTOR_NO_BROWSER`。
- `docker-compose.yml`、`.dockerignore`、`README.md`、`.env.example`、`start-server.sh`。
- `tests/test_ai_provider.py`：8 个后端单元测试。
