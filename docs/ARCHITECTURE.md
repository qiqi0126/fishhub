# 架构总览 / Architecture Overview — FishHub

## 简体中文

### 组件分层

| 层 / 文件 | 职责 |
| --- | --- |
| `hub_server.py` | 内置 `ThreadingHTTPServer` 风格服务：路由分发、静态资源、设备 / 管理 API、JSON 持久化与配置读取 |
| `hub_auth.py` | 口令哈希与校验、会话令牌签发 / 验证、分组权限表、邀请码创建与审核状态 |
| `static/index.html` · `app.html` | 管理面板、设备列表、命令 / 消息 / 截图视图与登录交互 |
| `static/get.html` · `download.html` | 下载 / 安装引导页（APK 未内置） |
| `static/manifest.json` · `sw.js` | PWA 清单与离线缓存 Service Worker |
| `static/icons/` · `stickers/` | 通用界面图标与表情素材 |

### 请求与鉴权流程

1. 客户端访问 `/` 或 `/app` 获取静态页面；`/manifest.json`、`/sw.js` 与 `/static/*` 作为静态资源返回。
2. 管理员通过 `POST /api/login` 提交口令，服务端验证后返回会话令牌（或客户端通过 `X-Token` 请求头携带主令牌或会话令牌）。
3. 后续 `/api/*` 请求在服务端按会话 / 令牌解析身份与分组，再检查对应权限。
4. 设备通过设备侧接口上报状态、拉取待执行命令、提交消息与截图；服务端校验来源与权限后写入数据目录。
5. 数据以 JSON 文件落盘到仓库根目录下的 `data/`（已被 `.gitignore` 忽略；部署时请做好备份，不要把该目录提交到 Git）。

### 安全边界

- 默认没有真实凭据；若未设置管理员口令或主令牌，服务按启动提示要求配置。
- 仅面向本机 / 可信局域网，不包含公网 TLS、速率限制或防暴力破解机制。
- 素材目录全部为通用图标与贴纸，不含个人头像、真实设备画面或聊天截图。

## English

### Layers

| Layer / file | Responsibility |
| --- | --- |
| `hub_server.py` | Built-in threaded HTTP server: routing, static files, device/admin APIs, JSON persistence and env config |
| `hub_auth.py` | Password hashing/verification, session token issue/verify, group permission table, invite creation and review state |
| `static/index.html` · `app.html` | Admin panel, device list, command/message/screenshot views and sign-in flow |
| `static/get.html` · `download.html` | Download / install landing pages (no APK bundled) |
| `static/manifest.json` · `sw.js` | PWA manifest and offline-cache service worker |
| `static/icons/` · `stickers/` | Generic UI icons and reaction assets |

### Request & auth flow

1. Clients fetch `/` or `/app` for static pages; `/manifest.json`, `/sw.js` and `/static/*` are served as static assets.
2. An admin submits a password to `POST /api/login`; the server verifies it and returns a session token (or the client presents the master token in the `X-Token` header).
3. For `/api/*` requests the server resolves identity and group from the session/token, then checks the required permission.
4. Devices report status, poll pending commands and submit messages/screenshots through device APIs; the server validates source and permission before writing to the data directory.
5. Data persists as JSON files under `data/` at the repo root (ignored by `.gitignore`; back it up and never commit it).

### Security boundaries

- No real credentials are bundled; missing admin password / master token configuration is reported at startup.
- Intended for localhost / trusted LAN only — no public TLS termination, rate limiting or brute-force protection is built in.
- All artwork consists of generic icons and stickers; no personal avatars, real device frames or chat screenshots are included.
