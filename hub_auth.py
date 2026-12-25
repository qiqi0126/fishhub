# -*- coding: utf-8 -*-
"""权限内核 · 纯标准库

设计目标
--------
1. 权限粒度细：每个功能一个 key，可单独授予/收回。
2. 角色只是"权限集合的预设"，真正生效的是 permissions 列表，
   所以管理员可以给某个账号勾出一套前所未有的组合。
3. 注册用"邀请码"：管理员预先创建凭证，可绑定 uid、预设权限、限制次数与期限。
4. 审核流：pending -> approved / rejected；approved 之后仍可随时改权限或停用。
"""
import hashlib
import hmac
import json
import os
import secrets
import time

# ---------------------------------------------------------------- 权限定义
# 分组只是为了前端展示，校验时一律看扁平 key。
PERMISSION_GROUPS = [
    {
        'id': 'view',
        'name': '查看 · 面板',
        'desc': '只读信息，不产生任何动作',
        'items': [
            ('view.status',      '看状态',       '在线状态、CPU、内存、磁盘、开机时长'),
            ('view.log',         '看日志',       '行为日志'),
            ('view.diary',       '看日记',       '设备日记与消息导出'),
            ('view.emotion',     '看状态指标',       '状态指标'),
            ('view.timeline',    '看时间线',     '时间线事件'),
            ('view.shots',       '看截图',       '屏幕截图列表'),
            ('view.soul',        '看灵魂数据',   '动态/梦境/学习'),
            ('view.health',      '看体检报告',   '健康报告汇总'),
            ('view.schedule',    '看日程',       '设备日程表'),
            ('view.messages',    '看聊天内容',   '读取设备收到的消息内容'),
        ],
    },
    {
        'id': 'fish',
        'name': '控制 · 设备',
        'desc': '会触发实际动作的权限',
        'items': [
            ('fish.chat',        '发送消息',     '向指定会话发送一条消息'),
            ('fish.reply',       '回复消息',     '针对某条消息回复'),
            ('fish.read',        '读取消息', '主动拉取消息'),
            ('fish.screenshot',  '截取屏幕',     '截当前屏幕'),
            ('fish.look',        '查看屏幕内容',   'AI 描述屏幕内容'),
            ('fish.open',        '打开白名单应用',   '打开白名单应用'),
            ('fish.click',       '模拟点击',   '模拟点击'),
            ('fish.type',        '模拟输入',   '模拟输入'),
            ('fish.game',        '运行白名单应用',   '白名单应用'),
            ('fish.watch',       '浏览内容',   '浏览白名单内容源'),
            ('fish.post',        '发布动态',   '动态'),
            ('fish.dream',       '生成梦境',     '生成梦境'),
            ('fish.study',       '学习记录',     '学习日记'),
            ('fish.export',      '导出消息', '导出聊天记录'),
        ],
    },
    {
        'id': 'sys',
        'name': '控制 · 电脑',
        'desc': '对系统本身的操作，谨慎授予',
        'items': [
            ('sys.shell',        '执行命令',     '直接运行系统命令，权限极高'),
            ('sys.selfcheck',    '触发自检',     '立即跑一次体检'),
            ('sys.restart',      '重启组件',     '重启消息组件'),
            ('sys.file',         '文件操作',     '读写本机文件'),
        ],
    },
    {
        'id': 'admin',
        'name': '管理',
        'desc': '只管人和权限，不直接控制设备',
        'items': [
            ('admin.users',      '审核用户',     '通过/拒绝注册，停用账号'),
            ('admin.invite',     '创建邀请码',   '发放注册凭证'),
            ('admin.perms',      '授予权限',     '给任何账号加/减权限'),
            ('admin.config',     '改配置',       '管理员密码等'),
        ],
    },
    {
        'id': 'master',
        'name': '最高权限',
        'desc': '等同于管理员',
        'items': [
            ('master.everything', '完整权限',    '等同于管理员，勾选即拥有全部权限'),
        ],
    },
]

ALL_PERMISSIONS = []
for _g in PERMISSION_GROUPS:
    for _k, _n, _d in _g['items']:
        ALL_PERMISSIONS.append(_k)

PERMISSION_LABELS = {}
for _g in PERMISSION_GROUPS:
    for _k, _n, _d in _g['items']:
        PERMISSION_LABELS[_k] = _n

# 常用预设（前端一键勾选，不是限制）
PRESETS = {
    'viewer': ['view.status', 'view.log', 'view.diary', 'view.emotion',
               'view.timeline', 'view.shots', 'view.health', 'view.schedule'],
    'chat_only': ['view.status', 'fish.chat', 'fish.reply'],
    'operator': ['view.status', 'view.log', 'view.shots', 'view.messages',
                 'fish.chat', 'fish.reply', 'fish.read', 'fish.screenshot',
                 'fish.look', 'fish.open'],
    'full': ['master.everything'],
    'none': [],
}


# ---------------------------------------------------------------- 密码
def hash_password(password, salt=None, iterations=120000):
    salt = salt or secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac('sha256', password.encode('utf-8'),
                             salt.encode('utf-8'), iterations)
    return 'pbkdf2_sha256$%d$%s$%s' % (iterations, salt, dk.hex())


def verify_password(password, stored):
    if not stored:
        return False
    if stored.startswith('pbkdf2_sha256$'):
        try:
            _, iters, salt, _hex = stored.split('$')
            calc = hash_password(password, salt, int(iters))
            return hmac.compare_digest(calc, stored)
        except Exception:
            return False
    # 兼容早期明文
    return hmac.compare_digest(str(stored), str(password))


# ---------------------------------------------------------------- 权限判断
def expand_permissions(perms):
    """master.everything 展开成全部，返回 set。"""
    s = set(perms or [])
    if 'master.everything' in s:
        s |= set(ALL_PERMISSIONS)
    return s


def has_permission(user, perm):
    """user 是 check_token 返回的 dict；None 表示未登录。"""
    if not user:
        return False
    if user.get('role') == 'master':
        return True
    return perm in expand_permissions(user.get('permissions'))


def normalize_permissions(perms):
    """只保留合法 key，去重，保序。"""
    seen = []
    for p in (perms or []):
        if p in ALL_PERMISSIONS and p not in seen:
            seen.append(p)
    return seen


# ---------------------------------------------------------------- 用户存储
class UserStore(object):
    """auth.json 的读写封装，所有变更在锁内完成。"""

    def __init__(self, data_dir, lock):
        self.path = os.path.join(data_dir, 'auth.json')
        self.lock = lock

    # ---- 基础读写 ----
    def _load(self):
        if not os.path.exists(self.path):
            return {'password': None, 'users': [], 'invites': [], 'tokens': {}}
        try:
            with open(self.path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception:
            return {'password': None, 'users': [], 'invites': [], 'tokens': {}}

    def _save(self, cfg):
        tmp = self.path + '.tmp'
        with open(tmp, 'w', encoding='utf-8') as f:
            json.dump(cfg, f, ensure_ascii=False, indent=1)
        os.replace(tmp, self.path)

    def load(self):
        with self.lock:
            return self._load()

    # ---- 用户查询 ----
    def find_by_username(self, username):
        cfg = self._load()
        for u in cfg.get('users', []):
            if u.get('username', '').lower() == (username or '').lower():
                return u
        return None

    def find_by_id(self, uid_):
        cfg = self._load()
        for u in cfg.get('users', []):
            if u.get('id') == uid_:
                return u
        return None

    def list_users(self):
        return self._load().get('users', [])

    # ---- 邀请码 ----
    def list_invites(self):
        return self._load().get('invites', [])

    def find_invite(self, code):
        cfg = self._load()
        for inv in cfg.get('invites', []):
            if inv.get('code') == code:
                return inv
        return None

    def create_invite(self, code, uid='', preset=None, max_uses=1,
                      expire_days=7, note='', created_by='master'):
        with self.lock:
            cfg = self._load()
            if not code:
                code = 'inv_' + secrets.token_hex(6)
            for inv in cfg.setdefault('invites', []):
                if inv.get('code') == code:
                    return None, '邀请码已存在'
            inv = {
                'code': code,
                'uid': str(uid or ''),
                'preset_permissions': normalize_permissions(preset or []),
                'max_uses': int(max_uses or 1),
                'used': 0,
                'expire': (time.time() + float(expire_days) * 86400)
                          if expire_days else 0,
                'note': note or '',
                'created_at': int(time.time()),
                'created_by': created_by,
                'claimed_by': [],
            }
            cfg['invites'].append(inv)
            self._save(cfg)
            return inv, None

    def delete_invite(self, code):
        with self.lock:
            cfg = self._load()
            before = len(cfg.get('invites', []))
            cfg['invites'] = [i for i in cfg.get('invites', [])
                              if i.get('code') != code]
            if len(cfg['invites']) == before:
                return False
            self._save(cfg)
            return True

    # ---- 注册 ----
    def register(self, invite_code, username, password, uid='', note=''):
        """成功返回 (user, None)，失败返回 (None, 错误信息)。"""
        username = (username or '').strip()
        if len(username) < 2:
            return None, '账号名至少 2 个字符'
        if len(username) > 32:
            return None, '账号名过长'
        if len(password or '') < 6:
            return None, '密码至少 6 位'

        with self.lock:
            cfg = self._load()
            users = cfg.setdefault('users', [])

            for u in users:
                if u.get('username', '').lower() == username.lower():
                    return None, '账号名已被占用'

            invites = cfg.setdefault('invites', [])
            inv = None
            for i in invites:
                if i.get('code') == invite_code:
                    inv = i
                    break
            if inv is None:
                return None, '邀请码无效'

            if inv.get('expire') and inv['expire'] < time.time():
                return None, '邀请码已过期'
            if int(inv.get('used', 0)) >= int(inv.get('max_uses', 1)):
                return None, '邀请码已用尽'

            final_uid = str(uid or inv.get('uid') or '').strip()
            if not final_uid:
                return None, '需要填写用户标识（uid）'

            user = {
                'id': 'u_' + secrets.token_hex(8),
                'username': username,
                'uid': final_uid,
                'password_hash': hash_password(password),
                'role': 'user',
                'status': 'pending',
                'permissions': list(inv.get('preset_permissions') or []),
                'invite_used': invite_code,
                'note': note or '',
                'created_at': int(time.time()),
                'reviewed_at': 0,
                'reviewed_by': '',
            }
            users.append(user)

            inv['used'] = int(inv.get('used', 0)) + 1
            inv.setdefault('claimed_by', []).append(username)

            self._save(cfg)
            return user, None

    # ---- 审核 / 改权限 / 停用 ----
    def review(self, user_id, approve, reviewer='master', note=''):
        with self.lock:
            cfg = self._load()
            for u in cfg.get('users', []):
                if u.get('id') == user_id:
                    u['status'] = 'approved' if approve else 'rejected'
                    u['reviewed_at'] = int(time.time())
                    u['reviewed_by'] = reviewer
                    if note:
                        u['review_note'] = note
                    self._save(cfg)
                    return u
            return None

    def set_status(self, user_id, status):
        with self.lock:
            cfg = self._load()
            for u in cfg.get('users', []):
                if u.get('id') == user_id:
                    u['status'] = status
                    self._save(cfg)
                    return u
            return None

    def set_permissions(self, user_id, perms):
        with self.lock:
            cfg = self._load()
            for u in cfg.get('users', []):
                if u.get('id') == user_id:
                    u['permissions'] = normalize_permissions(perms)
                    self._save(cfg)
                    return u
            return None

    def add_permission(self, user_id, perm):
        if perm not in ALL_PERMISSIONS:
            return None
        with self.lock:
            cfg = self._load()
            for u in cfg.get('users', []):
                if u.get('id') == user_id:
                    cur = set(u.get('permissions') or [])
                    cur.add(perm)
                    u['permissions'] = normalize_permissions(list(cur))
                    self._save(cfg)
                    return u
            return None

    def remove_permission(self, user_id, perm):
        with self.lock:
            cfg = self._load()
            for u in cfg.get('users', []):
                if u.get('id') == user_id:
                    cur = [p for p in (u.get('permissions') or []) if p != perm]
                    u['permissions'] = normalize_permissions(cur)
                    self._save(cfg)
                    return u
            return None

    def set_role(self, user_id, role):
        if role not in ('user', 'admin', 'master'):
            return None
        with self.lock:
            cfg = self._load()
            for u in cfg.get('users', []):
                if u.get('id') == user_id:
                    u['role'] = role
                    self._save(cfg)
                    return u
            return None

    def delete_user(self, user_id):
        with self.lock:
            cfg = self._load()
            before = len(cfg.get('users', []))
            cfg['users'] = [u for u in cfg.get('users', []) if u.get('id') != user_id]
            if len(cfg['users']) == before:
                return False
            self._save(cfg)
            return True

    # ---- token ----
    def issue_token(self, user, days=30):
        with self.lock:
            cfg = self._load()
            tok = secrets.token_hex(24)
            cfg.setdefault('tokens', {})[tok] = {
                'user_id': user.get('id'),
                'username': user.get('username'),
                'role': user.get('role'),
                'permissions': list(user.get('permissions') or []),
                'expire': time.time() + days * 86400,
            }
            self._save(cfg)
            return tok

    def revoke_token(self, tok):
        with self.lock:
            cfg = self._load()
            if tok in cfg.get('tokens', {}):
                del cfg['tokens'][tok]
                self._save(cfg)
                return True
            return False

    def revoke_user_tokens(self, user_id):
        with self.lock:
            cfg = self._load()
            toks = cfg.get('tokens', {})
            drop = [t for t, v in toks.items() if v.get('user_id') == user_id]
            for t in drop:
                del toks[t]
            if drop:
                self._save(cfg)
            return len(drop)

    def resolve_token(self, tok):
        cfg = self._load()
        rec = cfg.get('tokens', {}).get(tok)
        if not rec:
            return None
        if rec.get('expire', 0) < time.time():
            return None
        # 权限以用户当前记录为准（改了权限立刻生效）
        user = None
        for u in cfg.get('users', []):
            if u.get('id') == rec.get('user_id'):
                user = u
                break
        if user:
            if user.get('status') != 'approved':
                return None
            return {
                'user_id': user.get('id'),
                'username': user.get('username'),
                'uid': user.get('uid'),
                'role': user.get('role'),
                'permissions': list(user.get('permissions') or []),
                'name': user.get('username'),
                'source': 'user',
            }
        return {
            'user_id': rec.get('user_id'),
            'username': rec.get('username'),
            'role': rec.get('role'),
            'permissions': list(rec.get('permissions') or []),
            'name': rec.get('username'),
            'source': 'token',
        }

    # ---- 管理员密码 ----
    def get_master_password(self):
        return self._load().get('password')

    def set_master_password(self, password):
        with self.lock:
            cfg = self._load()
            cfg['password'] = password
            self._save(cfg)
