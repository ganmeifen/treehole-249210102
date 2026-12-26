"""
树洞 V2.0 · Flask 二次开发版

在课程提供的树洞基础代码上完成：
  1. 留言的查询 / 发布 / 删除（原 TODO 1~3）
  2. 点赞接口 POST /学号/api/messages/<id>/like，数据库新增 likes 字段
  3. 所有功能挂在 /学号 前缀下（选做要求）
  4. 记录留言者 IP，并解析所属省份，前端展示
  5. 昵称 + 内容都必填，前后端双校验

启动：python app.py（云端部署时自动读取 PORT 环境变量）
访问：http://127.0.0.1:3000/249210102/
"""

import ipaddress
import json
import logging
import os
import re
import sqlite3
import urllib.parse
import urllib.request
from contextlib import closing
from datetime import datetime
from pathlib import Path

from flask import Flask, g, jsonify, redirect, request, send_from_directory

import ipdb


STUDENT_ID = "249210102"
# ======================================================================

PROJECT_DIR = Path(__file__).resolve().parent
PUBLIC_DIR = PROJECT_DIR / "public"
DATABASE_PATH = PROJECT_DIR / "treehole.db"

BASE_PATH = f"/{STUDENT_ID}"         
MAX_CONTENT = 200                     # 留言最大长度
MAX_AUTHOR = 12                       # 昵称最大长度

SCHEMA = """
CREATE TABLE IF NOT EXISTS messages (
    id       INTEGER PRIMARY KEY AUTOINCREMENT,
    author   TEXT    NOT NULL DEFAULT '匿名同学',
    content  TEXT    NOT NULL,
    time     TEXT    NOT NULL,
    likes    INTEGER NOT NULL DEFAULT 0,
    ip       TEXT    DEFAULT '',
    province TEXT    DEFAULT ''
)
"""


_PROVINCE_CACHE = {}



def mask_ip(ip: str) -> str:
    """脱敏展示：IPv4 显示前两段，IPv6 显示前 64 位前缀。"""
    if not ip:
        return ""
    try:
        addr = ipaddress.ip_address(ip)
    except ValueError:
        return ip
    if addr.version == 4:
        parts = ip.split(".")
        if len(parts) == 4:
            return f"{parts[0]}.{parts[1]}.*.*"
    else:
        groups = ip.split(":")
        if len(groups) >= 4:
            return ":".join(groups[:4]) + "::*"
    return ip


def is_private_ip(ip: str) -> bool:
    try:
        addr = ipaddress.ip_address(ip)
    except ValueError:
        return True
    return addr.is_private or addr.is_loopback or addr.is_link_local


def _http_get(url: str, timeout: float = 1.8) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (TreeHole/2.0)"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def lookup_province(ip: str) -> str:
    """根据 IP 查省份，接口失败时返回“未知”，绝不阻塞页面。"""
    if not ip:
        return "未知"
    if is_private_ip(ip):
        return "本机/局域网"
    if ip in _PROVINCE_CACHE:
        return _PROVINCE_CACHE[ip]

    # 优先使用项目自带的离线 IP 库（无需外网，云端免费主机也能准确解析省份）
    province = ipdb.lookup_offline(ip)

    # 离线库未命中时再尝试在线接口（兼容 IPv6 与最新 IP 段）
    if not province:
        try:
            url = "https://whois.pconline.com.cn/ipJson.jsp?json=true&ip=" + urllib.parse.quote(ip)
            text = _http_get(url).decode("gbk", errors="ignore")
            match = re.search(r'"pro"\s*:\s*"([^"]*)"', text)
            if match and match.group(1).strip():
                province = match.group(1).strip()
        except Exception:
            pass

    if not province:
        try:
            url = f"http://ip-api.com/json/{ip}?lang=zh-CN&fields=status,regionName"
            data = json.loads(_http_get(url).decode("utf-8", "ignore"))
            if data.get("status") == "success" and data.get("regionName"):
                province = data["regionName"]
        except Exception:
            pass

    _PROVINCE_CACHE[ip] = province or "未知"
    return _PROVINCE_CACHE[ip]


def client_ip() -> str:
    """拿到访问者真实 IP：兼容云平台 / 反向代理 / ngrok 的转发头。"""
    for header in ("CF-Connecting-IP", "X-Forwarded-For", "X-Real-IP"):
        value = request.headers.get(header, "").strip()
        if value:
            return value.split(",")[0].strip()
    return request.remote_addr or ""



def create_app(test_config=None):
    # static_url_path=BASE_PATH：静态资源随学号前缀一起走，避免 CSS 404
    app = Flask(
        __name__,
        static_folder=str(PUBLIC_DIR),
        static_url_path=BASE_PATH,
    )
    app.config.from_mapping(DATABASE=str(DATABASE_PATH))
    app.json.ensure_ascii = False          # 返回中文而不是 \uXXXX
    if test_config:
        app.config.update(test_config)

    def get_db():
        if "db" not in g:
            db = sqlite3.connect(app.config["DATABASE"])
            db.row_factory = sqlite3.Row
            g.db = db
        return g.db

    @app.teardown_appcontext
    def close_db(exception=None):
        db = g.pop("db", None)
        if db is not None:
            db.close()

    def initialize_database():
        with closing(sqlite3.connect(app.config["DATABASE"])) as db:
            db.execute(SCHEMA)
            # 兼容旧数据库：缺哪个字段就补哪个（旧库没有 likes 时也能直接用）
            exist = {row[1] for row in db.execute("PRAGMA table_info(messages)")}
            additions = {
                "author": "TEXT NOT NULL DEFAULT '匿名同学'",
                "likes": "INTEGER NOT NULL DEFAULT 0",
                "ip": "TEXT DEFAULT ''",
                "province": "TEXT DEFAULT ''",
            }
            for column, ddl in additions.items():
                if column not in exist:
                    db.execute(f"ALTER TABLE messages ADD COLUMN {column} {ddl}")
            db.commit()

    initialize_database()

    def message_to_dict(row):
        return {
            "id": row["id"],
            "author": row["author"] or "匿名同学",
            "content": row["content"],
            "time": row["time"],
            "likes": row["likes"] or 0,
            "province": row["province"] or "未知",
            "ip": mask_ip(row["ip"] or ""),
        }

   
    @app.get("/")
    def root():
        return redirect(f"{BASE_PATH}/", code=302)

    @app.get(BASE_PATH + "/")
    def index():
        return send_from_directory(PUBLIC_DIR, "index.html")

    @app.get(BASE_PATH + "/api/messages")
    def get_messages():
        rows = get_db().execute(
            "SELECT * FROM messages ORDER BY id DESC"
        ).fetchall()
        return jsonify([message_to_dict(row) for row in rows])

    @app.post(BASE_PATH + "/api/messages")
    def create_message():
        data = request.get_json(silent=True) or {}
        author = (data.get("author") or "").strip()
        content = (data.get("content") or "").strip()

        if not author:
            return jsonify(error="昵称不能为空"), 400
        if not content:
            return jsonify(error="留言内容不能为空"), 400
        if len(author) > MAX_AUTHOR:
            return jsonify(error=f"昵称最多 {MAX_AUTHOR} 个字"), 400
        if len(content) > MAX_CONTENT:
            return jsonify(error=f"留言最多 {MAX_CONTENT} 个字"), 400

        ip = client_ip()
        province = lookup_province(ip)
        now = datetime.now().strftime("%Y-%m-%d %H:%M")

        db = get_db()
        cursor = db.execute(
            "INSERT INTO messages (author, content, time, likes, ip, province) VALUES (?, ?, ?, 0, ?, ?)",
            (author, content, now, ip, province),
        )
        db.commit()

        row = db.execute("SELECT * FROM messages WHERE id = ?", (cursor.lastrowid,)).fetchone()
        return jsonify(message_to_dict(row)), 201

    @app.post(BASE_PATH + "/api/messages/<int:message_id>/like")
    def like_message(message_id):
        db = get_db()
        cursor = db.execute(
            "UPDATE messages SET likes = likes + 1 WHERE id = ?", (message_id,)
        )
        db.commit()
        if cursor.rowcount == 0:
            return jsonify(error="留言不存在"), 404
        likes = db.execute(
            "SELECT likes FROM messages WHERE id = ?", (message_id,)
        ).fetchone()["likes"]
        return jsonify(id=message_id, likes=likes)

    @app.delete(BASE_PATH + "/api/messages/<int:message_id>")
    def delete_message(message_id):
        db = get_db()
        cursor = db.execute("DELETE FROM messages WHERE id = ?", (message_id,))
        db.commit()
        if cursor.rowcount == 0:
            return jsonify(error="留言不存在"), 404
        return jsonify(success=True)

    return app


app = create_app()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    # 云平台通过 PORT 注入端口；本机直接运行默认 3000
    port = int(os.environ.get("PORT", "3000"))
    app.run(host="0.0.0.0", port=port, debug=False)
