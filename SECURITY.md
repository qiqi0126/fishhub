# Security Policy · 安全策略

## 支持范围 / Supported versions

| 版本 / Version | 支持 / Supported |
| --- | --- |
| 1.0.0（最新 / latest） | ✅ |
| 更早版本 / Older versions | ❌ |

## 安全模型 / Security model

FishHub 不内置真实账号、令牌或默认口令，所有敏感配置均通过环境变量注入；口令采用 PBKDF2 哈希，接口按分组权限与邀请码审核控制访问，运行时数据写入仓库根目录下的 `data/`（已被 `.gitignore` 忽略）且不随仓库分发。服务默认设计为内网 / 本机使用，不包含 TLS 终止或公网防护，暴露公网前必须放在受控反向代理之后并启用强密钥。

FishHub bundles no real accounts, tokens or default passwords; all secrets come from environment variables. Passwords are PBKDF2-hashed, access is controlled by group permissions and invite-code review, and runtime data is written to the ignored `data/` directory at the repo root and is not shipped. It targets localhost / trusted-LAN use and does not terminate TLS or harden the public internet; place it behind a controlled reverse proxy with strong secrets before exposing it.

## 报告漏洞 / Reporting a vulnerability

请使用 GitHub 的私密漏洞报告渠道（Security → Report a vulnerability），不要为安全问题开公开 Issue，也不要在 Issue 中粘贴真实凭据、主机地址、个人路径或私有数据。

Please use GitHub private vulnerability reporting (Security → Report a vulnerability). Do not open a public issue for security problems and never paste real credentials, host addresses, personal paths or private data into an issue.

请尽量包含：受影响版本、复现步骤、影响范围、最小化脱敏后的证据，以及你希望的修复方向。

Include the affected version, reproduction steps, impact, minimized redacted evidence and any suggested fix.

## 不在范围内的内容 / Out of scope

- 需要已失陷的本机、管理员权限或恶意第三方组件才能触发的场景 / Scenarios that require an already-compromised machine, admin access or malicious third-party components
- 社会工程、物理访问或第三方软件自身漏洞 / Social engineering, physical access or vulnerabilities in third-party software
- 未按 README 提示配置或未备份导致的误操作 / Misuse caused by ignoring README guidance or skipping backups
