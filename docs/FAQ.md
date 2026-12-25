# 常见问题 / FAQ — FishHub

## 简体中文

### Q：启动后提示缺少管理员口令 / 主令牌？

FishHub 不提供默认真实口令。请设置 `FISHHUB_ADMIN_PASSWORD` 与 `FISHHUB_MASTER_TOKEN` 后再启动，并把它们保存在安全的密码管理器中。

### Q：端口被占用怎么办？

设置 `FISHHUB_PORT` 为其他空闲端口；测试脚本 `tests/smoke_test.py` 会自动选择随机空闲端口。

### Q：为什么没有 APK 下载？

仓库不内置 APK，避免捆绑来源不明的二进制文件。`static/download.html` 是安装说明占位页，请放置你自己构建或信任的安装包。

### Q：PWA 为什么无法安装？

Service Worker 与安装提示要求 HTTPS 或 localhost；请在本地 `http://127.0.0.1` 测试，或为公网配置 HTTPS 反向代理。

### Q：数据保存在哪里？

运行时 JSON 数据保存在仓库根目录的 `data/` 目录（已被 `.gitignore` 忽略）。请做好备份，切勿强制提交到 Git。

### Q：能否直接暴露到公网？

不建议。项目定位为家庭 / 小团队自托管，未内置 TLS、限速和公网加固；公网部署必须自行配置 HTTPS 反向代理、强口令与访问控制。

## English

### Q: Startup says the admin password / master token is missing.

FishHub ships no real default credentials. Set `FISHHUB_ADMIN_PASSWORD` and `FISHHUB_MASTER_TOKEN` before starting, and store them in a password manager.

### Q: The port is already in use.

Set `FISHHUB_PORT` to another free port. `tests/smoke_test.py` automatically picks a random free port.

### Q: Why is there no APK download?

The repo does not bundle an APK to avoid shipping unverified binaries. `static/download.html` is an install landing placeholder; use an APK you built yourself or trust.

### Q: Why can't I install the PWA?

Service workers and install prompts require HTTPS or localhost. Test at `http://127.0.0.1` or put an HTTPS reverse proxy in front for public use.

### Q: Where is data stored?

Runtime JSON files live under `data/` at the repo root (ignored by `.gitignore`). Back it up and never force-commit it.

### Q: Can I expose it directly to the public internet?

Not recommended. It targets home / small-team self-hosting without built-in TLS, rate limiting or internet hardening. Use an HTTPS reverse proxy, strong secrets and access controls first.
