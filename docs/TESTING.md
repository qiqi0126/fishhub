# 测试与验证 / Testing & Verification — FishHub

## 简体中文

发布前在临时副本中完成冒烟测试（`FISHHUB_PORT=19000`，使用一次性测试口令），详见 [docs/TESTING.md](docs/TESTING.md)：

| 检查 | 结果 |
| --- | --- |
| `python -m compileall -q hub_server.py hub_auth.py` | ✅ 通过 |
| `node --check static/sw.js` 与内联脚本语法检查 | ✅ 通过 |
| `GET /`、`GET /get`、`GET /manifest.json`、`GET /sw.js` | ✅ 均返回 200 |
| `GET /static/icons/icon-192.png` | ✅ 返回 200 |
| 管理员登录 `POST /api/login` 与 `GET /api/status` | ✅ 返回令牌 / 状态 JSON |
| 数据持久化与真实设备接入 | ⏸ 使用测试临时目录；未连接真实设备 |

### 测试边界

发布前冒烟测试只在临时副本与临时数据目录运行，使用一次性测试口令；不连接真实设备，不访问公网，不读取或修改用户的既有部署。未包含 APK 与真实截图功能，因此未进行真实设备端联调。

### 复现命令

```bash
python -m compileall -q hub_server.py hub_auth.py tests
node --check static/sw.js
python tests/smoke_test.py
```

## English

A smoke test ran in a temporary copy before release (`FISHHUB_PORT=19000`, one-off test passwords); see [docs/TESTING.md](docs/TESTING.md):

| Check | Result |
| --- | --- |
| `python -m compileall -q hub_server.py hub_auth.py` | ✅ Passed |
| `node --check static/sw.js` and inline-script syntax check | ✅ Passed |
| `GET /`, `GET /get`, `GET /manifest.json`, `GET /sw.js` | ✅ All HTTP 200 |
| `GET /static/icons/icon-192.png` | ✅ HTTP 200 |
| Admin login `POST /api/login` and `GET /api/status` | ✅ Returned token / status JSON |
| Persistence and real device integration | ⏸ Temporary test data dir only; no real device connected |

### Test boundary

Pre-release smoke tests ran only in a temporary copy with a temporary data directory and one-off test passwords. They did not connect real devices, access the public internet or read/modify any existing deployment. No APK or real screenshot capture is bundled, so no real-device integration test was performed.

### Reproduce

```bash
python -m compileall -q hub_server.py hub_auth.py tests
node --check static/sw.js
python tests/smoke_test.py
```
