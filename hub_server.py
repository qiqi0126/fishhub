# -*- coding: utf-8 -*-
"""
FishHub · 自托管设备中枢 Web 服务
纯标准库实现，零第三方依赖，Windows/Linux 均可跑。
"""
import os
import sys
import json
import time
import uuid
import base64
import mimetypes
import threading
import urllib.parse
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from datetime import datetime, timedelta

import hub_auth
from hub_auth import (PERMISSION_GROUPS, ALL_PERMISSIONS, PERMISSION_LABELS,
                      PRESETS, has_permission, normalize_permissions,
                      expand_permissions)

ROOT = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(ROOT, 'data')
SHOTS = os.path.join(DATA, 'shots')
DIARY = os.path.join(DATA, 'diary')
STATIC = os.path.join(ROOT, 'static')
for _d in (DATA, SHOTS, DIARY, STATIC):
    os.makedirs(_d, exist_ok=True)

PORT = int(os.environ.get('FISHHUB_PORT', '9000'))
MASTER_TOKEN = os.environ.get('FISHHUB_MASTER_TOKEN', '').strip()
INITIAL_PASSWORD = os.environ.get('FISHHUB_ADMIN_PASSWORD', '').strip()

_lock = threading.Lock()
USERS = hub_auth.UserStore(DATA, _lock)


# ---------- 工具 ----------
def now_iso():
    return datetime.now().strftime('%Y-%m-%d %H:%M:%S')


def read_json(name, default):
    p = os.path.join(DATA, name)
    if not os.path.exists(p):
        return default
    try:
        with open(p, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return default


def write_json(name, obj):
    p = os.path.join(DATA, name)
    tmp = p + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(obj, f, ensure_ascii=False)
    os.replace(tmp, p)


def append_jsonl(name, obj):
    p = os.path.join(DATA, name)
    with open(p, 'a', encoding='utf-8') as f:
        f.write(json.dumps(obj, ensure_ascii=False) + '\n')


def read_jsonl(name, limit=200):
    p = os.path.join(DATA, name)
    if not os.path.exists(p):
        return []
    out = []
    try:
        with open(p, 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    out.append(json.loads(line))
                except Exception:
                    pass
    except Exception:
        return []
    return out[-limit:]


def auth_config():
    cfg = read_json('auth.json', {})
    if 'password' not in cfg:
        cfg['users'] = cfg.get('users', [])
        cfg['tokens'] = cfg.get('tokens', {})
        cfg['password'] = hub_auth.hash_password(INITIAL_PASSWORD) if INITIAL_PASSWORD else None
        write_json('auth.json', cfg)
    return cfg


def check_token(tok):
    if not tok:
        return None
    # 服务器主控（fish_agent 也用这个）——拥有全部权限
    if MASTER_TOKEN and tok == MASTER_TOKEN:
        return {
            'role': 'master',
            'name': '管理员',
            'username': 'root',
            'permissions': list(ALL_PERMISSIONS),
            'source': 'master',
        }
    # 正式用户 token
    user = USERS.resolve_token(tok)
    if user:
        return user
    # 兼容早期 auth.json 里的 token
    cfg = auth_config()
    t = cfg.get('tokens', {}).get(tok)
    if t and t.get('expire', 0) > time.time():
        t = dict(t)
        t.setdefault('permissions', list(ALL_PERMISSIONS))
        t['source'] = 'legacy'
        return t
    return None


def require(who, perm):
    """返回 True 表示有权；调用方负责发 403。"""
    return has_permission(who, perm)


# ---------- 状态 / 数据层 ----------
def get_status():
    st = read_json('status.json', {})
    last = st.get('last_seen', 0)
    st['online'] = bool(last and (time.time() - last) < 45)
    st['last_seen_ago'] = int(time.time() - last) if last else -1
    return st


def queue_command(cmd, by='web'):
    with _lock:
        items = read_json('commands.json', {'seq': 0, 'items': []})
        items['seq'] = items.get('seq', 0) + 1
        cid = 'c%04d' % items['seq']
        items['items'].append({
            'id': cid,
            'cmd': cmd,
            'by': by,
            'created': now_iso(),
            'status': 'pending',
            'result': '',
        })
        # 只保留最近 500 条
        items['items'] = items['items'][-500:]
        write_json('commands.json', items)
        return cid


def poll_commands():
    with _lock:
        items = read_json('commands.json', {'seq': 0, 'items': []})
        out = []
        for it in items['items']:
            if it['status'] == 'pending':
                it['status'] = 'running'
                it['picked'] = now_iso()
                out.append(it)
        if out:
            write_json('commands.json', items)
        return out


def finish_command(cid, status, result):
    with _lock:
        items = read_json('commands.json', {'seq': 0, 'items': []})
        for it in items['items']:
            if it['id'] == cid:
                it['status'] = status
                it['result'] = result[:2000]
                it['done'] = now_iso()
                break
        write_json('commands.json', items)


def merge_messages(new_msgs):
    with _lock:
        cur = read_json('messages.json', {'items': []})
        seen = set()
        for m in cur['items']:
            seen.add(str(m.get('id')))
        added = 0
        for m in new_msgs:
            mid = str(m.get('id'))
            if mid in seen:
                continue
            cur['items'].append(m)
            seen.add(mid)
            added += 1
        cur['items'] = cur['items'][-3000:]
        write_json('messages.json', cur)
        return added


# ---------- HTTP ----------
class Handler(BaseHTTPRequestHandler):
    server_version = 'FishHub/1.0'
    protocol_version = 'HTTP/1.1'

    def log_message(self, fmt, *args):
        pass

    # ---- 响应助手 ----
    def _send(self, code, body=b'', ctype='text/plain; charset=utf-8', extra=None):
        if isinstance(body, str):
            body = body.encode('utf-8')
        self.send_response(code)
        self.send_header('Content-Type', ctype)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type, X-Token')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
        if extra:
            for k, v in extra.items():
                self.send_header(k, v)
        self.end_headers()
        if self.command != 'HEAD':
            try:
                self.wfile.write(body)
            except Exception:
                pass

    def _json(self, obj, code=200):
        self._send(code, json.dumps(obj, ensure_ascii=False), 'application/json; charset=utf-8')

    def _read_body(self):
        try:
            n = int(self.headers.get('Content-Length', 0) or 0)
        except Exception:
            n = 0
        if n <= 0:
            return b''
        return self.rfile.read(n)

    def _body_json(self):
        raw = self._read_body()
        if not raw:
            return {}
        try:
            return json.loads(raw.decode('utf-8'))
        except Exception:
            return {}

    def _token(self):
        q = urllib.parse.urlparse(self.path).query
        params = urllib.parse.parse_qs(q)
        tok = (params.get('t') or [None])[0]
        if not tok:
            tok = self.headers.get('X-Token')
        return tok

    def do_OPTIONS(self):
        self._send(204)

    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        u = urllib.parse.urlparse(self.path)
        path = u.path
        params = urllib.parse.parse_qs(u.query)

        # 静态首页（无需鉴权）
        if path in ('/', '/index.html'):
            return self._serve_static('index.html')
        if path == '/get':
            return self._serve_static('download.html')
        if path.startswith('/static/'):
            return self._serve_static(path[len('/static/'):])
        if path in ('/manifest.json', '/sw.js'):
            return self._serve_static(path.lstrip('/'))

        # APK 下载（正确 MIME，浏览器会直接调起安装）
        if path in ('/download/fishhub.apk', '/app.apk'):
            fp = os.path.join(STATIC, 'download', 'fishhub.apk')
            if os.path.exists(fp):
                with open(fp, 'rb') as f:
                    data = f.read()
                return self._send(200, data, 'application/vnd.android.package-archive', {
                    'Content-Disposition': 'attachment; filename="fishhub.apk"',
                    'Cache-Control': 'no-cache',
                })
            return self._send(404, 'apk not found')

        # 截图直接可看（文件名不可猜 + 只读）
        if path.startswith('/shots/'):
            fn = os.path.basename(path)
            p = os.path.join(SHOTS, fn)
            if os.path.exists(p):
                mt, _ = mimetypes.guess_type(p)
                with open(p, 'rb') as f:
                    return self._send(200, f.read(), mt or 'image/png')
            return self._send(404, 'not found')

        # ---- 消息组件登录二维码：公开可访问（扫码页无需登录）----
        if path in ('/qr', '/qr.html'):
            return self._serve_qr_page()

        if path == '/api/bot/qr.png':
            fp = os.path.join(DATA, 'bot_qr.png')
            if os.path.exists(fp):
                with open(fp, 'rb') as f:
                    return self._send(200, f.read(), 'image/png', {
                        'Cache-Control': 'no-store'})
            return self._send(404, 'no qr')

        if path == '/api/bot/qrinfo':
            info = read_json('bot_qr.json', {})
            ts = info.get('ts') or 0
            info['age_sec'] = int(time.time() - ts) if ts else -1
            fp2 = os.path.join(DATA, 'bot_qr.png')
            info['has_image'] = os.path.exists(fp2)
            return self._json({'ok': True, 'info': info})

        # 登录
        if path == '/api/login':
            return self._send(405, 'use POST')

        # 以下需要鉴权
        tok = self._token()
        who = check_token(tok)
        if not who:
            return self._json({'ok': False, 'error': 'unauthorized'}, 401)

        if path == '/api/health':
            return self._json({'ok': True, 'time': now_iso(), 'who': who.get('name')})

        if path == '/api/status':
            if not require(who, 'view.status'):
                return self._json({'ok': False, 'error': 'forbidden', 'need': 'view.status'}, 403)
            return self._json({'ok': True, 'status': get_status()})

        if path == '/api/cmd/poll':
            # 仅供设备端主控拉取指令
            if who.get('role') != 'master':
                return self._json({'ok': False, 'error': 'forbidden'}, 403)
            return self._json({'ok': True, 'commands': poll_commands()})

        if path == '/api/cmd/list':
            if not require(who, 'view.log'):
                return self._json({'ok': False, 'error': 'forbidden', 'need': 'view.log'}, 403)
            items = read_json('commands.json', {'seq': 0, 'items': []})
            return self._json({'ok': True, 'commands': items['items'][-60:]})

        if path == '/api/msg':
            if not require(who, 'view.messages'):
                return self._json({'ok': False, 'error': 'forbidden', 'need': 'view.messages'}, 403)
            items = read_json('messages.json', {'items': []})
            limit = int((params.get('limit') or ['200'])[0])
            # 只保留"收到的消息"：设备自己发出去的内容一律不出现在 App 里
            BOT_IDS = {x.strip() for x in os.environ.get('FISHHUB_BOT_IDS', '').split(',') if x.strip()}
            kept = []
            for m in items['items']:
                if str(m.get('sender')) in BOT_IDS:
                    continue
                if m.get('role') in ('assistant', 'bot') or m.get('is_bot'):
                    continue
                kept.append(m)
            return self._json({'ok': True, 'messages': kept[-limit:]})

        if path == '/api/diary':
            if not require(who, 'view.diary'):
                return self._json({'ok': False, 'error': 'forbidden', 'need': 'view.diary'}, 403)
            files = []
            for fn in sorted(os.listdir(DIARY), reverse=True):
                if fn.endswith('.txt'):
                    fp = os.path.join(DIARY, fn)
                    files.append({'name': fn, 'size': os.path.getsize(fp)})
            return self._json({'ok': True, 'files': files[:60]})

        if path == '/api/diary/get':
            if not require(who, 'view.diary'):
                return self._json({'ok': False, 'error': 'forbidden', 'need': 'view.diary'}, 403)
            fn = os.path.basename((params.get('name') or [''])[0])
            fp = os.path.join(DIARY, fn)
            if os.path.exists(fp):
                with open(fp, 'r', encoding='utf-8', errors='replace') as f:
                    return self._json({'ok': True, 'name': fn, 'text': f.read()})
            return self._json({'ok': False, 'error': 'not found'}, 404)

        if path == '/api/emotion':
            if not require(who, 'view.emotion'):
                return self._json({'ok': False, 'error': 'forbidden', 'need': 'view.emotion'}, 403)
            return self._json({'ok': True, 'emotion': read_json('emotion.json', {})})

        if path == '/api/log':
            if not require(who, 'view.log'):
                return self._json({'ok': False, 'error': 'forbidden', 'need': 'view.log'}, 403)
            return self._json({'ok': True, 'logs': read_jsonl('behavior.jsonl', 200)[::-1]})

        if path == '/api/schedule':
            if not require(who, 'view.schedule'):
                return self._json({'ok': False, 'error': 'forbidden', 'need': 'view.schedule'}, 403)
            return self._json({'ok': True, 'schedule': read_json('schedule.json', {})})

        if path == '/api/timeline':
            if not require(who, 'view.timeline'):
                return self._json({'ok': False, 'error': 'forbidden', 'need': 'view.timeline'}, 403)
            tc = read_jsonl('timeline.jsonl', 300)
            return self._json({'ok': True, 'items': tc[::-1]})

        if path == '/api/shots':
            if not require(who, 'view.shots'):
                return self._json({'ok': False, 'error': 'forbidden', 'need': 'view.shots'}, 403)
            files = []
            for fn in sorted(os.listdir(SHOTS), reverse=True)[:40]:
                files.append({'name': fn, 'url': '/shots/' + fn})
            return self._json({'ok': True, 'files': files})

        if path == '/api/soul':
            if not require(who, 'view.soul'):
                return self._json({'ok': False, 'error': 'forbidden', 'need': 'view.soul'}, 403)
            return self._json({'ok': True, 'soul': read_json('soul.json', {})})

        if path == '/api/kv':
            if not require(who, 'view.status'):
                return self._json({'ok': False, 'error': 'forbidden', 'need': 'view.status'}, 403)
            key = (params.get('key') or [''])[0]
            store = read_json('kv.json', {})
            if key:
                return self._json({'ok': True, 'key': key, 'value': store.get(key)})
            return self._json({'ok': True, 'store': store})

        if path == '/api/report/health':
            if not require(who, 'view.health'):
                return self._json({'ok': False, 'error': 'forbidden', 'need': 'view.health'}, 403)
            st = get_status()
            emo = read_json('emotion.json', {})
            cmds = read_json('commands.json', {'items': []})['items']
            logs = read_jsonl('behavior.jsonl', 500)
            done = [c for c in cmds if c.get('status') == 'done']
            err = [c for c in cmds if c.get('status') == 'error']
            report = {
                'time': now_iso(),
                'online': st.get('online'),
                'host': st.get('host'),
                'uptime_h': st.get('uptime_h'),
                'cpu': st.get('cpu'),
                'mem': st.get('mem'),
                'disk': st.get('disk'),
                'mood': emo.get('mood'),
                'dopamine': emo.get('dopamine'),
                'cortisol': emo.get('cortisol'),
                'energy': emo.get('energy'),
                'cmd_total': len(cmds),
                'cmd_done': len(done),
                'cmd_error': len(err),
                'log_total': len(logs),
            }
            return self._json({'ok': True, 'report': report})

        if path == '/api/whoami':
            return self._json({'ok': True, 'who': who})

        if path == '/api/me':
            return self._json({
                'ok': True,
                'user': {
                    'username': who.get('username') or who.get('name'),
                    'uid': who.get('uid'),
                    'role': who.get('role'),
                    'source': who.get('source'),
                },
                'permissions': sorted(expand_permissions(who.get('permissions'))),
            })

        if path == '/api/permissions':
            return self._json({
                'ok': True,
                'groups': [
                    {'id': g['id'], 'name': g['name'], 'desc': g['desc'],
                     'items': [{'key': k, 'name': n, 'desc': d}
                               for k, n, d in g['items']]}
                    for g in PERMISSION_GROUPS
                ],
                'presets': PRESETS,
                'total': len(ALL_PERMISSIONS),
            })

        if path == '/api/admin/users':
            if not require(who, 'admin.users'):
                return self._json({'ok': False, 'error': 'forbidden', 'need': 'admin.users'}, 403)
            out = []
            for u in USERS.list_users():
                out.append({
                    'id': u.get('id'),
                    'username': u.get('username'),
                    'uid': u.get('uid'),
                    'role': u.get('role'),
                    'status': u.get('status'),
                    'permissions': u.get('permissions') or [],
                    'created_at': u.get('created_at'),
                    'reviewed_at': u.get('reviewed_at'),
                    'reviewed_by': u.get('reviewed_by'),
                    'note': u.get('note') or '',
                })
            return self._json({'ok': True, 'users': out})

        if path == '/api/admin/invites':
            if not require(who, 'admin.invite'):
                return self._json({'ok': False, 'error': 'forbidden', 'need': 'admin.invite'}, 403)
            return self._json({'ok': True, 'invites': USERS.list_invites()})

        return self._json({'ok': False, 'error': 'not found', 'path': path}, 404)

    def do_POST(self):
        u = urllib.parse.urlparse(self.path)
        path = u.path
        body = self._body_json()

        if path == '/api/login':
            # 两种登录：管理员密码（无 username）/ 普通账号（username + password）
            username = str(body.get('username', '') or '').strip()
            pwd = str(body.get('password', ''))

            if username:
                user = USERS.find_by_username(username)
                if not user or not hub_auth.verify_password(pwd, user.get('password_hash')):
                    return self._json({'ok': False, 'error': '账号或密码错误'}, 403)
                status = user.get('status')
                if status == 'pending':
                    return self._json({'ok': False, 'error': '账号待审核，请等待管理员处理',
                                       'status': 'pending'}, 403)
                if status != 'approved':
                    return self._json({'ok': False, 'error': '账号不可用（%s）' % status,
                                       'status': status}, 403)
                tok = USERS.issue_token(user)
                return self._json({
                    'ok': True, 'token': tok,
                    'user': {'username': user.get('username'),
                             'role': user.get('role'),
                             'permissions': user.get('permissions') or []},
                })

            # 管理员密码登录
            cfg = auth_config()
            stored = cfg.get('password')
            if not stored:
                return self._json({'ok': False, 'error': '管理员密码尚未设置'}, 403)
            if not hub_auth.verify_password(pwd, stored):
                return self._json({'ok': False, 'error': '密码错误'}, 403)
            tok = uuid.uuid4().hex
            cfg.setdefault('tokens', {})[tok] = {
                'role': 'master',
                'name': body.get('name') or '管理员',
                'username': 'master',
                'permissions': list(ALL_PERMISSIONS),
                'expire': time.time() + 30 * 86400,
            }
            write_json('auth.json', cfg)
            return self._json({'ok': True, 'token': tok,
                               'user': {'username': 'master', 'role': 'master'}})

        if path == '/api/register':
            # 用邀请码自助注册，注册后为 pending，等管理员审核
            user, err = USERS.register(
                invite_code=str(body.get('invite') or '').strip(),
                username=str(body.get('username') or '').strip(),
                password=str(body.get('password') or ''),
                uid=str(body.get('uid') or '').strip(),
                note=str(body.get('note') or ''),
            )
            if err:
                return self._json({'ok': False, 'error': err}, 400)
            return self._json({
                'ok': True,
                'message': '注册成功，等待管理员审核',
                'user': {'username': user.get('username'), 'uid': user.get('uid'),
                         'status': user.get('status')},
            })

        tok = self._token()
        who = check_token(tok)
        if not who:
            return self._json({'ok': False, 'error': 'unauthorized'}, 401)

        if path == '/api/report':
            # 只允许设备端主控上报
            if who.get('role') != 'master':
                return self._json({'ok': False, 'error': 'forbidden'}, 403)
            st = body.get('status') or {}
            st['last_seen'] = time.time()
            st['reported_at'] = now_iso()
            write_json('status.json', st)
            return self._json({'ok': True})

        if path == '/api/cmd':
            cmd = body.get('cmd') or ''
            if not cmd.strip():
                return self._json({'ok': False, 'error': 'empty cmd'}, 400)
            # 前端可声明本操作需要的权限；不声明则按最基础的"让她说话"校验
            need = str(body.get('perm') or 'fish.chat')
            if need not in ALL_PERMISSIONS:
                need = 'fish.chat'
            if not require(who, need):
                return self._json({'ok': False, 'error': 'forbidden', 'need': need}, 403)
            cid = queue_command(cmd, who.get('username') or who.get('name', 'web'))
            append_jsonl('timeline.jsonl', {
                'time': now_iso(), 'type': 'command',
                'by': who.get('username') or who.get('name'),
                'text': cmd, 'id': cid,
            })
            return self._json({'ok': True, 'id': cid})

        if path == '/api/cmd/done':
            if who.get('role') != 'master':
                return self._json({'ok': False, 'error': 'forbidden'}, 403)
            finish_command(body.get('id'), body.get('status', 'done'), body.get('result', ''))
            return self._json({'ok': True})

        if path == '/api/msg':
            # 设备端回传收到/发出的消息
            if who.get('role') != 'master':
                return self._json({'ok': False, 'error': 'forbidden'}, 403)
            n = merge_messages(body.get('messages') or [])
            return self._json({'ok': True, 'added': n})

        if path == '/api/shot':
            if not require(who, 'fish.screenshot'):
                return self._json({'ok': False, 'error': 'forbidden', 'need': 'fish.screenshot'}, 403)
            data = body.get('image') or ''
            name = body.get('name') or ('shot_%d.png' % int(time.time()))
            name = os.path.basename(name)
            if ',' in data:
                data = data.split(',', 1)[1]
            try:
                raw = base64.b64decode(data)
            except Exception:
                return self._json({'ok': False, 'error': 'bad base64'}, 400)
            fp = os.path.join(SHOTS, name)
            with open(fp, 'wb') as f:
                f.write(raw)
            # 清理旧图，最多 100 张
            try:
                allf = sorted(os.listdir(SHOTS), key=lambda x: os.path.getmtime(os.path.join(SHOTS, x)))
                for old in allf[:-100]:
                    os.remove(os.path.join(SHOTS, old))
            except Exception:
                pass
            return self._json({'ok': True, 'url': '/shots/' + name})

        if path == '/api/diary':
            if who.get('role') != 'master' and not require(who, 'fish.export'):
                return self._json({'ok': False, 'error': 'forbidden', 'need': 'fish.export'}, 403)
            name = os.path.basename(body.get('name') or ('%s.txt' % datetime.now().strftime('%Y-%m-%d')))
            text = body.get('text') or ''
            with open(os.path.join(DIARY, name), 'w', encoding='utf-8') as f:
                f.write(text)
            return self._json({'ok': True})

        if path in ('/api/emotion', '/api/log', '/api/schedule',
                    '/api/timeline', '/api/soul'):
            # 这些是 fish_agent 的状态上报通道
            if who.get('role') != 'master':
                return self._json({'ok': False, 'error': 'forbidden'}, 403)
            if path == '/api/emotion':
                write_json('emotion.json', body.get('emotion') or {})
            elif path == '/api/log':
                append_jsonl('behavior.jsonl', body.get('log') or {})
            elif path == '/api/schedule':
                write_json('schedule.json', body.get('schedule') or {})
            elif path == '/api/timeline':
                append_jsonl('timeline.jsonl', body.get('item') or {})
            else:
                write_json('soul.json', body.get('soul') or {})
            return self._json({'ok': True})

        if path == '/api/kv':
            if not require(who, 'view.status'):
                return self._json({'ok': False, 'error': 'forbidden', 'need': 'view.status'}, 403)
            key = str(body.get('key') or '')
            if not key:
                return self._json({'ok': False, 'error': 'no key'}, 400)
            with _lock:
                store = read_json('kv.json', {})
                if body.get('delete'):
                    store.pop(key, None)
                else:
                    store[key] = body.get('value')
                write_json('kv.json', store)
            return self._json({'ok': True})

        # ---------------- 管理：用户 / 权限 / 邀请码 ----------------
        if path == '/api/admin/review':
            if not require(who, 'admin.users'):
                return self._json({'ok': False, 'error': 'forbidden', 'need': 'admin.users'}, 403)
            u = USERS.review(body.get('user_id'), bool(body.get('approve')),
                             who.get('username') or 'master',
                             str(body.get('note') or ''))
            if not u:
                return self._json({'ok': False, 'error': 'user not found'}, 404)
            return self._json({'ok': True, 'user': {'id': u.get('id'),
                                                    'username': u.get('username'),
                                                    'status': u.get('status')}})

        if path == '/api/admin/permissions':
            if not require(who, 'admin.perms'):
                return self._json({'ok': False, 'error': 'forbidden', 'need': 'admin.perms'}, 403)
            user_id = body.get('user_id')
            if not user_id:
                return self._json({'ok': False, 'error': 'no user_id'}, 400)
            if 'permissions' in body:
                u = USERS.set_permissions(user_id, body.get('permissions') or [])
            elif body.get('add'):
                u = USERS.add_permission(user_id, str(body.get('add')))
            elif body.get('remove'):
                u = USERS.remove_permission(user_id, str(body.get('remove')))
            else:
                return self._json({'ok': False, 'error': 'nothing to change'}, 400)
            if not u:
                return self._json({'ok': False, 'error': 'user not found'}, 404)
            return self._json({'ok': True, 'user_id': user_id,
                               'permissions': u.get('permissions') or []})

        if path == '/api/admin/role':
            if not require(who, 'admin.perms'):
                return self._json({'ok': False, 'error': 'forbidden', 'need': 'admin.perms'}, 403)
            u = USERS.set_role(body.get('user_id'), str(body.get('role') or 'user'))
            if not u:
                return self._json({'ok': False, 'error': 'invalid role or user'}, 400)
            return self._json({'ok': True, 'role': u.get('role')})

        if path == '/api/admin/status':
            if not require(who, 'admin.users'):
                return self._json({'ok': False, 'error': 'forbidden', 'need': 'admin.users'}, 403)
            u = USERS.set_status(body.get('user_id'), str(body.get('status') or 'approved'))
            if not u:
                return self._json({'ok': False, 'error': 'user not found'}, 404)
            if u.get('status') != 'approved':
                USERS.revoke_user_tokens(u.get('id'))
            return self._json({'ok': True, 'status': u.get('status')})

        if path == '/api/admin/invite/create':
            if not require(who, 'admin.invite'):
                return self._json({'ok': False, 'error': 'forbidden', 'need': 'admin.invite'}, 403)
            inv, err = USERS.create_invite(
                code=str(body.get('code') or '').strip(),
                uid=str(body.get('uid') or '').strip(),
                preset=body.get('permissions') or [],
                max_uses=int(body.get('max_uses') or 1),
                expire_days=float(body.get('expire_days') or 7),
                note=str(body.get('note') or ''),
                created_by=who.get('username') or 'master',
            )
            if err:
                return self._json({'ok': False, 'error': err}, 400)
            return self._json({'ok': True, 'invite': inv})

        if path == '/api/admin/invite/delete':
            if not require(who, 'admin.invite'):
                return self._json({'ok': False, 'error': 'forbidden', 'need': 'admin.invite'}, 403)
            ok = USERS.delete_invite(str(body.get('code') or ''))
            return self._json({'ok': ok})

        if path == '/api/admin/user/delete':
            if not require(who, 'admin.users'):
                return self._json({'ok': False, 'error': 'forbidden', 'need': 'admin.users'}, 403)
            ok = USERS.delete_user(str(body.get('user_id') or ''))
            return self._json({'ok': ok})

        # ---- 消息组件登录二维码：由设备端程序上传 ----
        if path == '/api/bot/qr':
            if who.get('role') != 'master':
                return self._json({'ok': False, 'error': 'forbidden'}, 403)
            data = body.get('image') or ''
            if ',' in data:
                data = data.split(',', 1)[1]
            try:
                raw = base64.b64decode(data)
            except Exception:
                return self._json({'ok': False, 'error': 'bad base64'}, 400)
            if len(raw) < 100:
                return self._json({'ok': False, 'error': 'too small'}, 400)
            fp = os.path.join(DATA, 'bot_qr.png')
            tmp = fp + '.tmp'
            with open(tmp, 'wb') as f:
                f.write(raw)
            os.replace(tmp, fp)
            write_json('bot_qr.json', {
                'ts': time.time(),
                'server_time': now_iso(),
                'source_mtime': body.get('mtime') or 0,
                'decode_url': body.get('url') or '',
                'size': len(raw),
                'bot': body.get('bot') or '',
            })
            return self._json({'ok': True, 'size': len(raw)})

        if path == '/api/password':
            if not require(who, 'admin.config'):
                return self._json({'ok': False, 'error': 'forbidden', 'need': 'admin.config'}, 403)
            new_pwd = str(body.get('password') or '')
            if len(new_pwd) < 6:
                return self._json({'ok': False, 'error': '密码至少 6 位'}, 400)
            cfg = auth_config()
            cfg['password'] = hub_auth.hash_password(new_pwd)
            cfg['tokens'] = {}
            write_json('auth.json', cfg)
            return self._json({'ok': True})

        return self._json({'ok': False, 'error': 'not found', 'path': path}, 404)

    def _serve_qr_page(self):
        html = """<!doctype html><html lang="zh"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>消息组件 · 登录二维码</title>
<style>
:root{--bg:#0b0f14;--card:#141b24;--fg:#e8eef6;--mut:#8b9bb0;--acc:#4ea8ff}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--fg);font:15px/1.6 -apple-system,"Segoe UI",Roboto,sans-serif;
display:flex;flex-direction:column;align-items:center;padding:22px 16px 40px}
h1{font-size:19px;margin:6px 0 4px}
.sub{color:var(--mut);font-size:13px;margin-bottom:18px;text-align:center}
.card{background:var(--card);border-radius:16px;padding:18px;width:min(420px,100%);
box-shadow:0 8px 30px rgba(0,0,0,.35)}
#box{width:100%;aspect-ratio:1;background:#fff;border-radius:12px;display:flex;
align-items:center;justify-content:center;overflow:hidden}
#box img{width:100%;height:100%;object-fit:contain;image-rendering:pixelated}
#box .ph{color:#9aa7b5;font-size:14px;text-align:center;padding:20px}
.meta{margin-top:14px;font-size:13px;color:var(--mut);word-break:break-all}
.row{display:flex;justify-content:space-between;padding:3px 0}
.row b{color:var(--fg);font-weight:600}
a{color:var(--acc)}
.tag{display:inline-block;padding:2px 8px;border-radius:999px;font-size:12px;
background:#1d2a3a;color:var(--acc);margin-left:6px}
.warn{background:#3a2418;color:#ffb27a;padding:10px 12px;border-radius:10px;
font-size:13px;margin-top:12px;display:none}
</style></head><body>
<h1>🐟 让消息组件重新上线</h1>
<div class="sub">用对应的消息客户端扫描二维码完成登录</div>
<div class="card">
  <div id="box"><div class="ph">正在获取二维码…</div></div>
  <div class="meta">
    <div class="row"><span>二维码新鲜度</span><b id="age">—</b></div>
    <div class="row"><span>消息组件</span><b id="bot">—</b></div>
    <div class="row"><span>刷新</span><b>每 5 秒自动</b></div>
  </div>
  <div class="warn" id="warn"></div>
</div>
<script>
let lastSize = 0, lastTs = 0;
async function tick(){
  try{
    const j = await (await fetch('/api/bot/qrinfo', {cache:'no-store'})).json();
    const i = j.info || {};
    const box = document.getElementById('box');
    const age = document.getElementById('age');
    const bot = document.getElementById('bot');
    const warn = document.getElementById('warn');

    if(!i.has_image){
      box.innerHTML = '<div class="ph">还没有收到二维码<br>说明 消息组件 没有在等待登录<br>（可能已经登录了）</div>';
      age.textContent = '—';
      bot.textContent = i.bot || '未知';
      return;
    }
    const a = i.age_sec || 0;
    age.textContent = a < 0 ? '—' : (a + ' 秒前');
    bot.textContent = i.bot || '运行中';

    // 过期提示
    if(a > 150){
      warn.style.display = 'block';
      warn.textContent = '这个码可能已过期。消息组件 会定期刷新；如果一直不更新，说明它已经退出了，需要重新拉起。';
    } else {
      warn.style.display = 'none';
    }

    // 只有内容变了才重载图片，避免闪烁
    if(i.ts !== lastTs || i.size !== lastSize){
      lastTs = i.ts; lastSize = i.size;
      const img = new Image();
      img.onload = ()=>{ box.innerHTML=''; box.appendChild(img); };
      img.onerror = ()=>{ box.innerHTML='<div class="ph">图片加载失败</div>'; };
      img.src = '/api/bot/qr.png?v=' + (i.ts || Date.now());
    }
  }catch(e){}
}
tick(); setInterval(tick, 5000);
</script></body></html>"""
        body = html.encode('utf-8')
        return self._send(200, body, 'text/html; charset=utf-8',
                          {'Cache-Control': 'no-store'})

    def _serve_static(self, rel):
        rel = os.path.basename(rel) if '..' in rel else rel
        p = os.path.join(STATIC, rel.replace('/', os.sep))
        if not os.path.exists(p):
            return self._send(404, 'not found')
        mt, _ = mimetypes.guess_type(p)
        with open(p, 'rb') as f:
            data = f.read()
        extra = {'Cache-Control': 'no-cache'}
        self._send(200, data, mt or 'application/octet-stream', extra)


def main():
    srv = ThreadingHTTPServer(('0.0.0.0', PORT), Handler)
    print('FishHub listening on 0.0.0.0:%d' % PORT)
    print('ROOT =', ROOT)
    print('FishHub listening on port', PORT)
    if not MASTER_TOKEN: print('HINT: set FISHHUB_MASTER_TOKEN to enable master API token')
    if not auth_config().get('password'): print('HINT: set FISHHUB_ADMIN_PASSWORD for first run or set password via admin API')
    srv.serve_forever()


if __name__ == '__main__':
    main()
