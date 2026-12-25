# FishHub · 自托管设备中枢 / Self-Hosted Device Hub

<p align="center">
  <img src="https://cdn.jsdelivr.net/gh/qiqi0126/fishhub@main/assets/icon.png" alt="FishHub icon" width="180" height="180">
</p>

<p align="center">
  <strong>纯 Python 标准库实现的家庭 / 小团队设备中枢：响应式 Web 面板、权限、邀请码、消息与 PWA。</strong><br>
  <strong>A zero-dependency self-hosted device hub for homes and small teams: responsive web panel, permissions, invites, messaging and PWA support.</strong>
</p>

<p align="center">
  <a href="LICENSE"><img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-2563EB.svg"></a>
  <a href="CHANGELOG.md"><img alt="Version: v1.0.0" src="https://img.shields.io/badge/version-v1.0.0-7C3AED.svg"></a>
  <a href="docs/ARCHITECTURE.md"><img alt="Platform: Any OS / Python" src="https://img.shields.io/badge/platform-Any%20OS%20%2F%20Python-0078D6.svg"></a>
  <a href="docs/ARCHITECTURE.md"><img alt="Runtime: Python 3.10+ stdlib" src="https://img.shields.io/badge/runtime-Python%203.10%2B%20stdlib-5391FE.svg"></a>
  <a href="docs/ARCHITECTURE.md"><img alt="Stack: HTTP + PWA + JSON" src="https://img.shields.io/badge/stack-HTTP%20%2B%20PWA%20%2B%20JSON-512BD4.svg"></a>
  <a href="#文档索引"><img alt="Docs: Bilingual 中/EN" src="https://img.shields.io/badge/docs-Bilingual%20%E4%B8%AD%2FEN-10B981.svg"></a>
</p>

<p align="center">
  <a href="#简体中文">简体中文</a> · <a href="#english">English</a> · <a href="docs/ARCHITECTURE.md">架构 ARCHITECTURE.md</a> · <a href="docs/FAQ.md">常见问题 FAQ</a>
</p>

---

## 简体中文

### 项目简介

**FishHub（大肥鱼）** 是一个用纯 Python 标准库实现的自托管设备中枢：一个可运行的 HTTP 服务同时提供响应式管理面板、PWA 入口、邀请码审核、基于分组的权限控制，以及设备状态、命令下发、消息与截图上报等接口。仓库内的 `hub_server.py`、`hub_auth.py` 与 `static/` 前端构成完整可运行系统，不依赖第三方 Python 包。

本仓库仅包含通用代码、抽象界面与应用图标 / 贴纸素材，不包含任何真实部署地址、令牌、账号或个人设备数据。

### 核心特性

- **零第三方依赖**：仅用 Python 3.10+ 标准库提供 HTTP 服务、模板静态文件与 JSON 持久化，开箱即可运行。
- **响应式 Web 面板与 PWA**：`static/index.html`、`app.html`、`get.html`、`manifest.json` 与 Service Worker 覆盖桌面与手机端。
- **权限与邀请审核**：`hub_auth.py` 负责 PBKDF2 口令哈希、会话令牌、分组权限与邀请码注册审核。
- **设备侧接口**：支持状态 / 心跳、命令轮询、消息上报与截图上报；可选 `FISHHUB_BOT_IDS` 过滤机器人消息来源。
- **主题素材**：`static/icons/`（12 个图标）与 `static/stickers/`（24 个贴纸）均为通用卡通资源。
- **便于部署**：全部配置通过环境变量注入（`FISHHUB_PORT`、管理员口令、主令牌等），仓库内无默认真实口令。

### 实测验证摘要

发布前在临时副本中完成冒烟测试（`FISHHUB_PORT=19000`，使用一次性测试口令），详见 [docs/TESTING.md](docs/TESTING.md)：

| 检查 | 结果 |
| --- | --- |
| `python -m compileall -q hub_server.py hub_auth.py` | ✅ 通过 |
| `node --check static/sw.js` 与内联脚本语法检查 | ✅ 通过 |
| `GET /`、`GET /get`、`GET /manifest.json`、`GET /sw.js` | ✅ 均返回 200 |
| `GET /static/icons/icon-192.png` | ✅ 返回 200 |
| 管理员登录 `POST /api/login` 与 `GET /api/status` | ✅ 返回令牌 / 状态 JSON |
| 数据持久化与真实设备接入 | ⏸ 使用测试临时目录；未连接真实设备 |

### 系统要求 / Requirements

- **操作系统**：Windows / Linux / macOS
- **Python**：3.10 或更高版本（仅标准库）
- **可选**：Node.js（仅用于校验前端 JS 语法）；现代浏览器（启用 PWA 需 HTTPS 或 localhost）
- **可选设备端**：任何可访问 HTTP 接口的受信设备 / 客户端（APK 未内置，可按 `static/download.html` 说明放置）

### 安装与启用

```bash
git clone https://github.com/qiqi0126/fishhub.git
cd fishhub
export FISHHUB_PORT=9000
export FISHHUB_ADMIN_PASSWORD='change-me'
export FISHHUB_MASTER_TOKEN='change-me-long-random-token'
python hub_server.py
```

Windows PowerShell 可使用 `$env:FISHHUB_PORT="9000"` 形式。默认仅建议在本机或可信内网运行；如需公网访问，请在前方加 HTTPS 反向代理并设置强口令与访问控制。参考 `.env.example` 中的全部变量说明。

### 快速开始

1. 初始化管理员口令与主令牌（不要使用示例值）：

```bash
export FISHHUB_ADMIN_PASSWORD="$(python -c "import secrets;print(secrets.token_urlsafe(18))")"
export FISHHUB_MASTER_TOKEN="$(python -c "import secrets;print(secrets.token_urlsafe(32))")"
```

2. 启动服务并访问面板：

```bash
python hub_server.py
# 浏览器打开 http://127.0.0.1:9000/
```

3. 用主令牌或管理员账号登录后，按面板提示创建邀请码并绑定设备。设备端接口与上报字段见 `static/index.html` / `app.html` 内的调用说明与 [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)。

4. 离线校验：

```bash
python -m compileall -q hub_server.py hub_auth.py
node --check static/sw.js
python tests/smoke_test.py
```

### 命令速览

| 命令 / 变量 | 说明 |
| --- | --- |
| `python hub_server.py` | 启动内置 HTTP 服务（读取环境变量配置） |
| `FISHHUB_PORT` | 监听端口，默认 `9000` |
| `FISHHUB_ADMIN_PASSWORD` | 管理员口令（无默认真实值） |
| `FISHHUB_MASTER_TOKEN` | 主令牌（用于管理员接口与首次初始化） |
| `FISHHUB_BOT_IDS` | 可选的机器人来源 ID 过滤列表 |
| `python tests/smoke_test.py` | 临时目录 + 随机端口启动并检查主要路由 |
| `node --check static/sw.js` | 校验 Service Worker 语法 |

### 架构总览

`hub_server.py` 提供路由、静态资源、设备 API 与 JSON 持久化；`hub_auth.py` 封装口令哈希、令牌、角色 / 分组权限与邀请审核；`static/` 是响应式面板、PWA 资源与素材目录。详细请求流转见 [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)。

### 安全与可靠性

- 首次部署必须设置强 `FISHHUB_ADMIN_PASSWORD` 与 `FISHHUB_MASTER_TOKEN`；不要复用示例值。
- 服务本身不终止 TLS，公网使用请放在 HTTPS 反向代理之后，并限制来源 IP / 访问频率。
- 运行数据（仓库根目录 `data/` 下的 JSON，已被 `.gitignore` 忽略）包含账号与设备状态，请妥善备份并避免强制提交到 Git。
- 设备上报的截图 / 消息可能含敏感信息，请只接入你拥有或获授权的设备。
- 本项目的权限模型面向家庭 / 小团队自托管，不是经过安全审计的多租户公网平台。

### 目录结构

```text
fishhub/
├── hub_server.py          # HTTP 服务、路由、设备 API 与 JSON 持久化
├── hub_auth.py            # 口令哈希、令牌、分组权限与邀请审核
├── static/
│   ├── index.html · app.html · download.html
│   ├── manifest.json · sw.js
│   ├── icons/             # 12 个应用图标（各尺寸）
│   └── stickers/          # 24 个通用卡通贴纸
├── tests/smoke_test.py    # 临时目录 + 随机端口冒烟测试
├── docs/                  # 架构、测试、FAQ
├── assets/icon.png        # README 图标（jsDelivr 引用）
├── .env.example
├── .gitignore
├── .github/workflows/ci.yml
├── LICENSE · SECURITY.md · CONTRIBUTING.md · CHANGELOG.md · AGENTS.md
└── README.md
```

### 文档索引

| 文档 | 内容 |
| --- | --- |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | 路由分层、认证流、设备 API 与数据模型 |
| [docs/TESTING.md](docs/TESTING.md) | 冒烟测试步骤、结果与测试边界 |
| [docs/FAQ.md](docs/FAQ.md) | 部署、端口、账号与 PWA 问题 |
| [CHANGELOG.md](CHANGELOG.md) | 版本变更记录 |
| [CONTRIBUTING.md](CONTRIBUTING.md) | 贡献流程与双语文档约定 |
| [SECURITY.md](SECURITY.md) | 安全模型与漏洞报告方式 |
| [AGENTS.md](AGENTS.md) | 面向 AI 编程代理的仓库约定 |

### 开发与测试

```bash
python -m compileall -q hub_server.py hub_auth.py tests
node --check static/sw.js
python tests/smoke_test.py
```

- 冒烟测试使用标准库在随机空闲端口启动服务，并临时目录存放数据，不依赖真实环境变量。
- 修改路由或 API 时请同步更新 `docs/ARCHITECTURE.md` 与 `docs/TESTING.md`。
- CI 在 Ubuntu + Python 3.12 + Node 22 上执行 Python 编译、SW 语法检查、前端内联脚本检查与冒烟测试。

### 已知限制与注意事项

- 未内置 APK 安装包；`static/download.html` 仅提供占位说明，请从你自己构建或信任的来源放置安装包。
- 数据存储为本地 JSON 文件，面向个人 / 小团队规模，不适合高并发或多实例共享写入。
- 不内置 TLS、速率限制、验证码或公网防护；公网部署前必须自行加反向代理与访问控制。
- PWA 安装与 Service Worker 需要安全上下文（HTTPS 或 localhost）。
- 不提供对第三方设备客户端的兼容性担保；接入前请先阅读协议实现。

### 贡献与反馈

欢迎提交 Issue 与 Pull Request。请先阅读 [CONTRIBUTING.md](CONTRIBUTING.md) 与 [AGENTS.md](AGENTS.md)，保持中英文文档同步，并确保示例、测试与截图不含真实主机、账号或令牌。

### 许可证

本项目采用 **MIT License** 开源，完整条款见 [LICENSE](LICENSE)。

### 免责声明

FishHub 仅作为自托管设备管理工具提供。请仅在合法授权范围内管理自有设备，遵守所在地法律与网络服务条款；因误配置、公开暴露端口、弱口令或第三方设备接入导致的数据泄露与损失由使用者自行承担。

---

## English

### Overview

**FishHub** is a self-hosted device hub built entirely with the Python standard library. One HTTP service provides a responsive management panel, a PWA entry point, invite-code review, group-based permission control and APIs for device status, commands, messages and screenshot reporting. `hub_server.py`, `hub_auth.py` and the `static/` frontend form a complete runnable system with no third-party Python packages.

The repository contains generic code, abstract UI screens and icon / sticker assets only — no real deployment addresses, tokens, accounts or personal device data.

### Key Features

- **Zero third-party dependencies**: Python 3.10+ standard library only for HTTP serving, static files and JSON persistence.
- **Responsive web panel & PWA**: `static/index.html`, `app.html`, `get.html`, `manifest.json` and a service worker cover desktop and mobile.
- **Permissions & invite review**: `hub_auth.py` implements PBKDF2 password hashing, session tokens, group permissions and invite-code registration review.
- **Device-side APIs**: status / heartbeat, command polling, message reporting and screenshot reporting, with optional `FISHHUB_BOT_IDS` filtering for bot-originated messages.
- **Theme assets**: `static/icons/` (12 icons) and `static/stickers/` (24 stickers) are generic cartoon resources.
- **Simple deployment**: configuration is injected through environment variables (`FISHHUB_PORT`, admin password, master token and more); no real default credentials ship in the repository.

### Verified Test Summary

A smoke test ran in a temporary copy before release (`FISHHUB_PORT=19000`, one-off test passwords); see [docs/TESTING.md](docs/TESTING.md):

| Check | Result |
| --- | --- |
| `python -m compileall -q hub_server.py hub_auth.py` | ✅ Passed |
| `node --check static/sw.js` and inline-script syntax check | ✅ Passed |
| `GET /`, `GET /get`, `GET /manifest.json`, `GET /sw.js` | ✅ All HTTP 200 |
| `GET /static/icons/icon-192.png` | ✅ HTTP 200 |
| Admin login `POST /api/login` and `GET /api/status` | ✅ Returned token / status JSON |
| Persistence and real device integration | ⏸ Temporary test data dir only; no real device connected |

### 系统要求 / Requirements

- **OS**: Windows / Linux / macOS
- **Python**: 3.10 or newer (standard library only)
- **Optional**: Node.js (JS syntax checks only); a modern browser (PWA requires HTTPS or localhost)
- **Optional device side**: any trusted device/client that can reach the HTTP API (no APK is bundled; see `static/download.html`)

### Installation

```bash
git clone https://github.com/qiqi0126/fishhub.git
cd fishhub
export FISHHUB_PORT=9000
export FISHHUB_ADMIN_PASSWORD='change-me'
export FISHHUB_MASTER_TOKEN='change-me-long-random-token'
python hub_server.py
```

On Windows PowerShell use `$env:FISHHUB_PORT="9000"` style assignments. Run on localhost or a trusted LAN; for public access, place it behind an HTTPS reverse proxy and use strong secrets. See `.env.example` for every variable.

### Quick Start

1. Initialize an admin password and master token (never use sample values):

```bash
export FISHHUB_ADMIN_PASSWORD="$(python -c "import secrets;print(secrets.token_urlsafe(18))")"
export FISHHUB_MASTER_TOKEN="$(python -c "import secrets;print(secrets.token_urlsafe(32))")"
```

2. Start the service and open the panel:

```bash
python hub_server.py
# open http://127.0.0.1:9000/ in a browser
```

3. Sign in with the master token or admin account, create invite codes and bind devices from the panel. Device API fields are visible in `static/index.html` / `app.html` and [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

4. Run offline checks:

```bash
python -m compileall -q hub_server.py hub_auth.py
node --check static/sw.js
python tests/smoke_test.py
```

### Command Overview

| Command / variable | Description |
| --- | --- |
| `python hub_server.py` | Start the built-in HTTP server (reads environment variables) |
| `FISHHUB_PORT` | Listen port, default `9000` |
| `FISHHUB_ADMIN_PASSWORD` | Admin password (no real default value) |
| `FISHHUB_MASTER_TOKEN` | Master token for admin APIs and bootstrap |
| `FISHHUB_BOT_IDS` | Optional comma-separated bot source IDs to filter |
| `python tests/smoke_test.py` | Start on a random free port with temp data and check core routes |
| `node --check static/sw.js` | Validate service-worker syntax |

### Architecture Overview

`hub_server.py` provides routing, static assets, device APIs and JSON persistence; `hub_auth.py` encapsulates password hashing, tokens, role/group permissions and invite review; `static/` holds the responsive panel, PWA assets and artwork. See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for request flows.

### Security & Reliability

- Set strong `FISHHUB_ADMIN_PASSWORD` and `FISHHUB_MASTER_TOKEN` on first deployment; never reuse sample values.
- The server does not terminate TLS; place it behind an HTTPS reverse proxy for public use and restrict source IPs / request rates.
- Runtime data (JSON under the ignored `data/` directory) holds accounts and device state; back it up and never force-commit it.
- Screenshots / messages reported by devices may be sensitive — only connect devices you own or are authorized to manage.
- The permission model targets home / small-team self-hosting, not an audited multi-tenant public platform.

### Repository Layout

```text
fishhub/
├── hub_server.py          # HTTP server, routing, device APIs and JSON persistence
├── hub_auth.py            # Password hashing, tokens, group permissions and invite review
├── static/
│   ├── index.html · app.html · download.html
│   ├── manifest.json · sw.js
│   ├── icons/             # 12 app icons in multiple sizes
│   └── stickers/          # 24 generic cartoon stickers
├── tests/smoke_test.py    # Temp-dir + random-port smoke test
├── docs/                  # Architecture, testing, FAQ
├── assets/icon.png        # README icon (served via jsDelivr)
├── .env.example
├── .gitignore
├── .github/workflows/ci.yml
├── LICENSE · SECURITY.md · CONTRIBUTING.md · CHANGELOG.md · AGENTS.md
└── README.md
```

### Documentation Index

| Document | Contents |
| --- | --- |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Route layers, auth flow, device APIs and data model |
| [docs/TESTING.md](docs/TESTING.md) | Smoke-test steps, results and boundaries |
| [docs/FAQ.md](docs/FAQ.md) | Deployment, ports, accounts and PWA questions |
| [CHANGELOG.md](CHANGELOG.md) | Release history |
| [CONTRIBUTING.md](CONTRIBUTING.md) | Contribution workflow and bilingual docs rules |
| [SECURITY.md](SECURITY.md) | Security model and vulnerability reporting |
| [AGENTS.md](AGENTS.md) | Repository conventions for AI coding agents |

### Development & Testing

```bash
python -m compileall -q hub_server.py hub_auth.py tests
node --check static/sw.js
python tests/smoke_test.py
```

- The smoke test starts the server on a random free port with a temporary data directory and needs no production environment variables.
- Update `docs/ARCHITECTURE.md` and `docs/TESTING.md` when routes or APIs change.
- CI runs Python compile checks, service-worker syntax checks, inline-script checks and the smoke test on Ubuntu with Python 3.12 and Node 22.

### Known Limitations

- No APK installer is bundled; `static/download.html` is a placeholder page. Use an installer you built yourself or trust.
- Persistence uses local JSON files intended for personal / small-team scale, not high concurrency or multi-instance shared writes.
- TLS, rate limiting, CAPTCHA and public-internet hardening are not built in; add a reverse proxy and access controls before public deployment.
- PWA installation and service workers require a secure context (HTTPS or localhost).
- No compatibility guarantee is made for third-party device clients; review the protocol implementation before connecting them.

### Contributing & Feedback

Issues and Pull Requests are welcome. Read [CONTRIBUTING.md](CONTRIBUTING.md) and [AGENTS.md](AGENTS.md) first, keep Chinese and English docs in sync, and ensure examples, tests and screenshots contain no real hosts, accounts or tokens.

### License

This project is released under the **MIT License**. See [LICENSE](LICENSE) for the full text.

### Disclaimer

FishHub is provided as a self-hosted device management tool. Manage only devices you own or are authorized to control and follow applicable laws and service terms. The user is responsible for data leaks or loss caused by misconfiguration, exposed ports, weak secrets or third-party device connections.
