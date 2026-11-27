"""Administrator accounts, sessions, and balance adjustments."""
import sqlite3
import hmac
import re
import secrets
import time
from decimal import Decimal

SCHEMA = """
CREATE TABLE IF NOT EXISTS feature_settings(
 route TEXT PRIMARY KEY, enabled INTEGER NOT NULL, notice TEXT NOT NULL, revision INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS monthly_products(
 id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE, days INTEGER NOT NULL,
 description TEXT NOT NULL, published INTEGER NOT NULL DEFAULT 0, revision INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS admin_identity (
    id INTEGER PRIMARY KEY CHECK(id=1), salt BLOB NOT NULL, verifier BLOB NOT NULL
);
CREATE TABLE IF NOT EXISTS admin_sessions (digest TEXT PRIMARY KEY, expires INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS admin_adjustments (
    id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id),
    wallet TEXT NOT NULL, delta INTEGER NOT NULL, balance INTEGER NOT NULL,
    reason TEXT NOT NULL, created INTEGER NOT NULL, request_id TEXT NOT NULL UNIQUE
);
"""
FEATURES = {'/': '首页', '/credit_center/:id': '信用中心', '/login': '登录', '/amemberSubordinates': '核心成员', '/team/:id': '团队详情', '/name': '实名资料', '/bank': '银行卡', '/memberUsdt': '数字钱包', '/userInfo': '账户资料', '/bill_log': '财务记录', '/day_report': '每日报表', '/homePromotion_of_rewards': '推广奖励', '/company_profile': '公司介绍', '/my': '个人中心', '/power-reward': '用量奖励', '/power-detail': '电量明细', '/income': '收益', '/vip': '会员等级', '/vipAgreement': '会员协议', '/recharge': '充值', '/rechargeTutorial': '充值教程', '/register': '注册', '/recharge_withdraw_record': '充提记录', '/purchase-records': '购买记录', '/app_download': '应用下载', '/withdraw': '提现', '/wallet': '钱包', '/earn_money': '收益项目', '/buy_list': '购买清单', '/message_list': '站内消息', '/help': '帮助中心', '/help-detail': '帮助详情', '/news': '新闻', '/news-type': '新闻分类', '/meetingReview': '会议回顾', '/meetingReview-detail': '会议详情', '/news-detail': '新闻详情', '/lucky_list': '活动列表', '/lucky_record': '中奖记录', '/lucky-number': '幸运号码', '/member_position': '会员职位', '/position_salary': '职位薪酬', '/questionnaire': '月任务', '/incomeCode': '收益码', '/points': '积分', '/agent': '代理', '/scrollWheel': '转盘', '/scrollWheel/records': '转盘记录', '/goldenEgg': '金蛋', '/golden-egg-records': '金蛋记录', '/language': '语言', '/privacy-policy': '隐私政策', '/userGuide': '用户指南', '/user-guide/detail': '指南详情', '/invitationReward': '邀请奖励', '/settlement-withdraw': '结算提现', '/invite': '邀请成员', '/invite/reward': '邀请奖励明细', '/invite/core-members': '核心成员管理', '/platform-rules': '平台规则', '/buy-power': '购买电量', '/question-records': '提问记录', '/power-records': '电量记录', '/power-buy-records': '购电记录', '/AIQuestion': 'AI问答', '/identity-verification': '身份验证', '/extra-training': '额外训练', '/sign-in-activity': '签到活动', '/extra-training/returns': '训练回报', '/ai-chat': 'AI聊天', '/scratchCard': '刮刮卡', '/giftBox': '礼盒', '/giftBoxRecord': '礼盒记录', '/monthly-products': '月产品目录'}
USERNAME = "admin"
WALLETS = {"main": "balance", "income": "income_balance", "reward": "reward_balance"}
LIMIT = 100_000_000_000


def settings(db):
    stored = {r["route"]: dict(r) for r in db.execute("SELECT * FROM feature_settings")}
    return [dict(route=route, title=title, **{key: stored.get(route, {}).get(key, default)
            for key, default in (("enabled",1),("notice",""),("revision",0))}) for route,title in FEATURES.items()]


def initialize(db):
    with db:
        db.execute("INSERT OR IGNORE INTO admin_identity VALUES(1,?,?)",
                   (bytes.fromhex("3f10ad04a53d5ba5e8152a664433942e"), bytes.fromhex("035b656687d4c2b306a69722988d4c708e3cadb73970e6007b033e6621c10b152790cb2752fa2844679ee805380244631f0720d0b94e5408b70f27a01c74a6d4")))


def configure(db, password, verifier):
    if not 12 <= len(password) <= 128:
        raise ValueError("管理员密码长度须为 12–128 个字符。")
    salt = secrets.token_bytes(16)
    with db:
        db.execute("INSERT OR REPLACE INTO admin_identity VALUES(1,?,?)", (salt, verifier(password, salt)))
        db.execute("DELETE FROM admin_sessions")


def dispatch(db, path, body, token, verifier, digest, envelope):
    action = path.removeprefix("/api/admin/").removesuffix(".do")
    now = int(time.time())
    if action == "login":
        identity = db.execute("SELECT salt,verifier FROM admin_identity WHERE id=1").fetchone()
        username, password = body.get("username"), body.get("password")
        if identity is None:
            return envelope(403, msg="请先在终端运行 python server.py --set-admin。")
        if username != USERNAME or not isinstance(password, str) or not 12 <= len(password) <= 128 or not hmac.compare_digest(
            verifier(password, identity["salt"]), identity["verifier"]
        ):
            return envelope(401, msg="管理员账号或密码错误。")
        token = secrets.token_urlsafe(32)
        with db:
            db.execute("DELETE FROM admin_sessions WHERE expires<=?", (now,))
            db.execute("INSERT INTO admin_sessions VALUES(?,?)", (digest(token), now + 14400))
        return envelope(200, {"token": token})
    if not re.fullmatch(r"[A-Za-z0-9_-]{43}", token) or not db.execute(
        "SELECT 1 FROM admin_sessions WHERE digest=? AND expires>?", (digest(token), now)
    ).fetchone():
        return envelope(401, msg="请登录管理员后台。")
    if action == "logout":
        with db:
            db.execute("DELETE FROM admin_sessions WHERE digest=?", (digest(token),))
        return envelope(200, {})
    if action == "features":
        return envelope(200, settings(db))
    if action == "save-feature":
        route, enabled, notice, rev = (body.get(k) for k in ("route","enabled","notice","revision"))
        if (not isinstance(route,str) or route not in FEATURES or type(enabled) is not bool or
            not isinstance(notice,str) or len(notice)>500 or type(rev) is not int or not 0<=rev<2**63-1):
            return envelope(400,msg="页面设置无效。")
        with db:
            db.execute("BEGIN IMMEDIATE")
            old = db.execute("SELECT revision FROM feature_settings WHERE route=?",(route,)).fetchone()
            if rev != (old[0] if old else 0):
                return envelope(409,msg="设置已变更，请重新加载。")
            db.execute("INSERT OR REPLACE INTO feature_settings VALUES(?,?,?,?)",(route,enabled,notice.strip(),rev+1))
        return envelope(200,{})
    if action == "products":
        return envelope(200, [dict(row) for row in db.execute("SELECT * FROM monthly_products ORDER BY id DESC")])
    if action == "save-product":
        name, days, description = body.get("name"), body.get("days"), body.get("description")
        published, item, revision = body.get("published"), body.get("id"), body.get("revision")
        if (not isinstance(name,str) or not 1 <= len(name.strip()) <= 80 or type(days) is not int
            or not 1 <= days <= 366 or not isinstance(description,str) or len(description)>2000
            or type(published) is not bool):
            return envelope(400,msg="请检查名称、周期和说明。")
        fields = (name.strip(),days,description.strip(),int(published))
        try:
            with db:
                if item is None:
                    db.execute("INSERT INTO monthly_products(name,days,description,published) VALUES(?,?,?,?)", fields)
                else:
                    if type(item) is not int or type(revision) is not int or not 0 < item < 2**63 or not 0 < revision < 2**63:
                        return envelope(400,msg="产品编号无效。")
                    updated = db.execute("UPDATE monthly_products SET name=?,days=?,description=?,published=?,revision=revision+1 WHERE id=? AND revision=?", (*fields,item,revision))
                    if not updated.rowcount:
                        return envelope(409,msg="产品已变更，请刷新后重试。")
        except sqlite3.IntegrityError:
            return envelope(409,msg="该产品名称已存在。")
        return envelope(200,{})
    if action == "overview":
        summary = db.execute(
            "SELECT COUNT(*) AS members, COALESCE(SUM(balance),0) AS main, "
            "COALESCE(SUM(income_balance),0) AS income, COALESCE(SUM(reward_balance),0) AS reward FROM users"
        ).fetchone()
        daily = db.execute(
            "SELECT COUNT(CASE WHEN date(registered_at,'unixepoch','localtime')=date('now','localtime') THEN 1 END), "
            "COUNT(CASE WHEN date(registered_at,'unixepoch','localtime')=date('now','localtime','-1 day') THEN 1 END) FROM users"
        ).fetchone()
        return envelope(200, dict(summary, today=daily[0], yesterday=daily[1]))
    if action == "users":
        search = body.get("search", "")
        page = body.get("page", 1)
        if not isinstance(search, str) or not re.fullmatch(r"[0-9]{0,9}", search) or type(page) is not int or not 1 <= page <= 1000000:
            return envelope(400, msg="请输入手机号数字。")
        pattern = "%" + search + "%"
        total = db.execute("SELECT COUNT(*) FROM users WHERE mobile LIKE ?", (pattern,)).fetchone()[0]
        rows = db.execute(
            "SELECT id,mobile,balance,income_balance,reward_balance,current_power FROM users "
            "WHERE mobile LIKE ? ORDER BY id DESC LIMIT 25 OFFSET ?", (pattern, (page-1)*25)
        )
        return envelope(200, {"total": total, "users": [dict(row) for row in rows]})
    if action == "audit":
        rows = db.execute(
            "SELECT users.mobile,wallet,delta,admin_adjustments.balance,reason,created "
            "FROM admin_adjustments JOIN users ON users.id=user_id ORDER BY admin_adjustments.id DESC LIMIT 50"
        )
        return envelope(200, {"records": [dict(row) for row in rows]})
    if action != "adjust":
        return envelope(404, msg="操作不存在。")
    user_id, wallet = body.get("userId"), body.get("wallet")
    amount, reason, request_id = body.get("amount"), body.get("reason"), body.get("requestId")
    if (type(user_id) is not int or not 0 < user_id <= 2**63-1 or not isinstance(wallet,str) or wallet not in WALLETS
        or not isinstance(amount,str) or not re.fullmatch(r"-?[0-9]{1,9}(\.[0-9]{1,2})?", amount)
        or not isinstance(reason,str) or not 1 <= len(reason.strip()) <= 200
        or not isinstance(request_id,str) or not re.fullmatch(r"[a-f0-9-]{36}",request_id)):
        return envelope(400, msg="请填写账户、有效金额和调整原因。")
    delta = int(Decimal(amount) * 100)
    if not delta:
        return envelope(400, msg="调整金额须大于或小于零。")
    column = WALLETS[wallet]
    with db:
        db.execute("BEGIN IMMEDIATE")
        prior = db.execute("SELECT * FROM admin_adjustments WHERE request_id=?", (request_id,)).fetchone()
        if prior:
            if (prior["user_id"],prior["wallet"],prior["delta"],prior["reason"]) != (user_id,wallet,delta,reason.strip()):
                return envelope(409, msg="该操作编号已用于其他调整。")
            return envelope(200, {"balance": prior["balance"]})
        row = db.execute(f"SELECT {column} FROM users WHERE id=?", (user_id,)).fetchone()
        if row is None:
            return envelope(404, msg="用户不存在。")
        result = row[0] + delta
        if not 0 <= result <= LIMIT:
            return envelope(400, msg="调整后的余额超出范围。")
        db.execute(f"UPDATE users SET {column}=? WHERE id=?", (result,user_id))
        db.execute(
            "INSERT INTO admin_adjustments(user_id,wallet,delta,balance,reason,created,request_id) VALUES(?,?,?,?,?,?,?)",
            (user_id,wallet,delta,result,reason.strip(),now,request_id),
        )
    return envelope(200, {"balance": result})
