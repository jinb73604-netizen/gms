"""Run the GMS development frontend and SQLite API on the local computer."""
import argparse
import getpass
import hashlib
import admin
import hmac
import json
import re
import secrets
import sqlite3
import time
import threading
import webbrowser
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent
CONFIG = {"currency": "LKR", "areas": ["+94"], "realNameMode": 0}
EMPTY = {"list": [], "rows": [], "records": [], "total": 0, "totalCount": 0, "pages": 0}
READ_ACTIONS = frozenset("""
get list info detail config home summary stat statistics query status record records
balance options report total data setting settings count availableCoupons listV2 wallet_statistics
""".split())
SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY, mobile TEXT NOT NULL UNIQUE, salt BLOB NOT NULL, verifier BLOB NOT NULL,
    balance INTEGER NOT NULL DEFAULT 0, income_balance INTEGER NOT NULL DEFAULT 0,
    reward_balance INTEGER NOT NULL DEFAULT 0, current_power INTEGER NOT NULL DEFAULT 0,
    total_power INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS sessions (
    digest TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    expires INTEGER NOT NULL
);
"""


def connect(path):
    db = sqlite3.connect(path, timeout=5)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    return db


def verifier(password, salt):
    return hashlib.scrypt(password.encode(), salt=salt, n=2**15, r=8, p=2, maxmem=64 * 1024**2)


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


def envelope(code, data=None, msg=""):
    return {"code": str(code), "data": data, "msg": msg}


def profile(user):
    return {
        "username": user["mobile"], "mobile": user["mobile"], "nickname": "", "level": 0,
        "levelName": "", "shareCode": "", "balance": user["balance"] / 100,
        "incomeBalance": user["income_balance"] / 100, "rewardBalance": user["reward_balance"] / 100,
        "currentPower": user["current_power"], "totalPower": user["total_power"],
    }


def credentials(body):
    mobile, password = body.get("mobile"), body.get("password")
    if not isinstance(mobile, str) or not re.fullmatch(r"[0-9]{9}", mobile):
        return None
    if not isinstance(password, str) or not 6 <= len(password) <= 128 or any(c.isspace() for c in password):
        return None
    return mobile, password


def register(db, mobile, password):
    salt = secrets.token_bytes(16)
    try:
        with db:
            db.execute("INSERT INTO users(mobile,salt,verifier,registered_at) VALUES(?,?,?,?)",
                       (mobile, salt, verifier(password, salt), int(time.time())))
    except sqlite3.IntegrityError:
        return envelope(409, msg="This phone number is already registered.")
    return envelope(200, {})


def login(db, mobile, password):
    user = db.execute("SELECT * FROM users WHERE mobile=?", (mobile,)).fetchone()
    candidate = verifier(password, user["salt"] if user else b"\x00" * 16)
    if user is None or not hmac.compare_digest(candidate, user["verifier"]):
        return envelope(401, msg="Phone number or password is incorrect.")
    token = secrets.token_urlsafe(32)
    now = int(time.time())
    with db:
        db.execute("DELETE FROM sessions WHERE expires<=?", (now,))
        db.execute("INSERT INTO sessions VALUES(?,?,?)", (digest(token), user["id"], now + 86400))
    return envelope(200, {"token": token, "memberDetail": profile(user)})


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        path = urlsplit(self.path).path
        if path == "/":
            self.send_bytes(self.server.html, "text/html; charset=utf-8")
        elif path == "/admin":
            self.send_bytes(self.server.admin_html, "text/html; charset=utf-8")
        else:
            self.send_error(404)

    def send_bytes(self, body, kind):
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def send_json(self, payload):
        self.send_bytes(json.dumps(payload).encode(), "application/json; charset=utf-8")

    def do_POST(self):
        path = urlsplit(self.path).path
        if not path.startswith("/api/"):
            self.send_error(404)
            return
        expected = f"http://127.0.0.1:{self.server.server_port}"
        if self.headers.get("Host") != expected.removeprefix("http://") or self.headers.get("Origin", expected) != expected:
            self.send_error(403)
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 <= length <= 65536:
                self.close_connection = True
                self.send_error(413)
                return
            body = json.loads(self.rfile.read(length)) if length else {}
            if not isinstance(body, dict):
                raise ValueError
        except (ValueError, UnicodeError):
            self.send_json(envelope(400, msg="Invalid request."))
            return
        with closing(connect(self.server.database)) as db:
            self.send_json(self.dispatch(db, path, body))

    def dispatch(self, db, path, body):
        if path.startswith("/api/admin/"):
            token = self.headers.get("Authorization", "").removeprefix("Bearer ")
            return admin.dispatch(db, path, body, token, verifier, digest, envelope)
        if path == "/api/config/features.do":
            return envelope(200, admin.settings(db))
        protected = {"/api/security/register.do":"/register", "/api/security/login.do":"/login",
                     "/api/member/monthly-products/list.do":"/monthly-products"}
        if path in protected:
            flag = db.execute("SELECT enabled,notice FROM feature_settings WHERE route=?", (protected[path],)).fetchone()
            if flag and not flag["enabled"]:
                return envelope(403,msg=flag["notice"] or "该功能暂未开放。")
        if path == "/api/config/base/config.do":
            return envelope(200, CONFIG)
        if path in {"/api/security/register.do", "/api/security/login.do"}:
            values = credentials(body)
            if values is None:
                return envelope(400, msg="Use a 9-digit phone number and a password of 6–128 characters.")
            action = register if path.endswith("/register.do") else login
            return action(db, *values)
        token = self.headers.get("Authorization", "").removeprefix("Bearer ")
        if not re.fullmatch(r"[A-Za-z0-9_-]{43}", token):
            return envelope(401, msg="Please sign in.")
        user = db.execute(
            "SELECT users.* FROM sessions JOIN users ON users.id=sessions.user_id WHERE digest=? AND expires>?",
            (digest(token), int(time.time())),
        ).fetchone()
        if user is None:
            return envelope(401, msg="Please sign in again.")
        if path == "/api/security/logout.do":
            with db:
                db.execute("DELETE FROM sessions WHERE digest=?", (digest(token),))
            return envelope(200, {})
        if path == "/api/member/monthly-products/list.do":
            rows = db.execute("SELECT name,days,description FROM monthly_products WHERE published=1 ORDER BY id DESC")
            return envelope(200, {"list": [dict(row) for row in rows]})
        if path == "/api/member/base/info.do":
            return envelope(200, profile(user))
        if path == "/api/member/fund/info.do":
            return envelope(200, {"todayIncome": 0, "yesterdayIncome": 0, "monthIncome": 0, "totalIncome": 0})
        if path == "/api/config/base/home.do":
            return envelope(200, CONFIG)
        if path.rsplit("/", 1)[-1].removesuffix(".do") in READ_ACTIONS:
            return envelope(200, EMPTY)
        return envelope(501, msg="This business operation is not available in the local backend.")


def make_server(port, database):
    with closing(connect(database)) as db:
        db.executescript(SCHEMA + admin.SCHEMA)
        if "registered_at" not in {row[1] for row in db.execute("PRAGMA table_info(users)")}:
            db.execute("ALTER TABLE users ADD COLUMN registered_at INTEGER")
        admin.initialize(db)
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.database = database
    server.html = (ROOT / "index.html").read_bytes()
    server.admin_html = (ROOT / "admin.html").read_bytes()
    return server


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--set-admin", action="store_true")
    parser.add_argument("--open-admin", action="store_true", help="Open the admin page after the server binds")
    args = parser.parse_args()
    database = ROOT / "gms.sqlite3"
    if args.set_admin:
        password = getpass.getpass("管理员密码（至少 12 个字符）: ")
        if password != getpass.getpass("确认管理员密码: "):
            raise SystemExit("两次密码不一致。")
        with closing(connect(database)) as db:
            db.executescript(SCHEMA + admin.SCHEMA)
            try:
                admin.configure(db, password, verifier)
            except ValueError as error:
                raise SystemExit(str(error))
        raise SystemExit("管理员密码已设置。")
    with make_server(args.port, ROOT / "gms.sqlite3") as http:
        print(f"http://127.0.0.1:{http.server_port}/", flush=True)
        if args.open_admin:
            url = f"http://127.0.0.1:{http.server_port}/admin"
            print(f"Admin: {url}", flush=True)
            threading.Thread(target=webbrowser.open, args=(url,), daemon=True).start()
        try:
            http.serve_forever()
        except KeyboardInterrupt:
            pass
