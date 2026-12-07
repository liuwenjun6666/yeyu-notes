#!/usr/bin/env python3
"""Yeyu Notes - an independent, dependency-free personal note website."""

from __future__ import annotations

import base64
import cgi
import hashlib
import hmac
import html
import json
import mimetypes
import os
import re
import secrets
import sqlite3
import sys
import threading
import time
import traceback
import urllib.parse
import uuid
from datetime import datetime, timedelta, timezone
from http import cookies
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from export_utils import (
    clean_html,
    note_docx,
    note_html,
    note_markdown,
    note_pdf,
    note_text,
)


ROOT = Path(__file__).resolve().parent
STATIC_DIR = ROOT / "static"
DATA_DIR = Path(os.environ.get("YEYU_DATA_DIR", ROOT / "data")).resolve()
FILES_DIR = DATA_DIR / "files"
DB_PATH = DATA_DIR / "yeyu.db"

HOST = os.environ.get("YEYU_HOST", "127.0.0.1")
PORT = int(os.environ.get("YEYU_PORT", "8790"))
SESSION_DAYS = 7
PASSWORD_ROUNDS = 310_000
MAX_UPLOAD_BYTES = int(os.environ.get("YEYU_MAX_UPLOAD_MB", "150")) * 1024 * 1024

ALLOWED_FILES = {
    ".pdf", ".doc", ".docx", ".ppt", ".pptx", ".xls", ".xlsx",
    ".txt", ".md", ".rtf", ".odt", ".odp", ".ods", ".csv", ".epub",
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".svg", ".zip",
}
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp"}
DB_LOCK = threading.RLock()


class AppError(Exception):
    def __init__(self, message: str, status: int = 400, code: str = "bad_request"):
        super().__init__(message)
        self.message = message
        self.status = status
        self.code = code


def now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def db_connect() -> sqlite3.Connection:
    connection = sqlite3.connect(str(DB_PATH), timeout=20)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA journal_mode = WAL")
    return connection


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PASSWORD_ROUNDS)
    return "pbkdf2_sha256${}${}${}".format(
        PASSWORD_ROUNDS,
        base64.urlsafe_b64encode(salt).decode("ascii"),
        base64.urlsafe_b64encode(digest).decode("ascii"),
    )


def check_password(password: str, stored: str) -> bool:
    try:
        method, rounds, salt_text, digest_text = stored.split("$", 3)
        if method != "pbkdf2_sha256":
            return False
        salt = base64.urlsafe_b64decode(salt_text.encode("ascii"))
        expected = base64.urlsafe_b64decode(digest_text.encode("ascii"))
        actual = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), salt, int(rounds)
        )
        return hmac.compare_digest(actual, expected)
    except (ValueError, TypeError):
        return False


def text(value: Any, limit: int = 2000) -> str:
    if value is None:
        return ""
    return str(value).strip()[:limit]


def email_text(value: Any) -> str:
    return text(value, 180).lower()


def valid_email(value: str) -> bool:
    return bool(re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", value))


def initialize() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    FILES_DIR.mkdir(parents=True, exist_ok=True)
    with DB_LOCK, db_connect() as db:
        db.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE COLLATE NOCASE,
                password_hash TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS sessions (
                token TEXT PRIMARY KEY,
                user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                expires_at TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS notes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                title TEXT NOT NULL,
                content_html TEXT NOT NULL DEFAULT '',
                tag TEXT NOT NULL DEFAULT '',
                color TEXT NOT NULL DEFAULT 'blue',
                is_pinned INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS files (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                note_id INTEGER REFERENCES notes(id) ON DELETE SET NULL,
                original_name TEXT NOT NULL,
                stored_name TEXT NOT NULL UNIQUE,
                extension TEXT NOT NULL,
                mime_type TEXT NOT NULL,
                size INTEGER NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE INDEX IF NOT EXISTS idx_notes_user ON notes(user_id, is_pinned DESC, updated_at DESC);
            CREATE INDEX IF NOT EXISTS idx_files_user ON files(user_id, created_at DESC);
            CREATE INDEX IF NOT EXISTS idx_files_note ON files(note_id, created_at);
            CREATE INDEX IF NOT EXISTS idx_sessions_expiry ON sessions(expires_at);
            """
        )


class Handler(BaseHTTPRequestHandler):
    server_version = "YeyuNotes/1.0"

    def log_message(self, template: str, *args: Any) -> None:
        sys.stdout.write(
            "[{}] {} {}\n".format(
                datetime.now().strftime("%H:%M:%S"),
                self.address_string(),
                template % args,
            )
        )

    def do_GET(self) -> None:
        try:
            parsed = urllib.parse.urlparse(self.path)
            query = urllib.parse.parse_qs(parsed.query)
            if parsed.path.startswith("/api/"):
                self.api_get(parsed.path, query)
            else:
                self.static_file(parsed.path)
        except (BrokenPipeError, ConnectionResetError):
            pass
        except AppError as error:
            self.json_response(
                {"error": error.message, "code": error.code}, status=error.status
            )
        except Exception:
            traceback.print_exc()
            self.json_response(
                {"error": "服务器处理请求时发生错误", "code": "server_error"},
                status=500,
            )

    def do_POST(self) -> None:
        try:
            path = urllib.parse.urlparse(self.path).path
            self.api_post(path)
        except (BrokenPipeError, ConnectionResetError):
            pass
        except AppError as error:
            self.json_response(
                {"error": error.message, "code": error.code}, status=error.status
            )
        except Exception:
            traceback.print_exc()
            self.json_response(
                {"error": "服务器处理请求时发生错误", "code": "server_error"},
                status=500,
            )

    def do_PATCH(self) -> None:
        try:
            path = urllib.parse.urlparse(self.path).path
            self.api_patch(path)
        except AppError as error:
            self.json_response(
                {"error": error.message, "code": error.code}, status=error.status
            )
        except Exception:
            traceback.print_exc()
            self.json_response(
                {"error": "服务器处理请求时发生错误", "code": "server_error"},
                status=500,
            )

    def do_DELETE(self) -> None:
        try:
            path = urllib.parse.urlparse(self.path).path
            self.api_delete(path)
        except AppError as error:
            self.json_response(
                {"error": error.message, "code": error.code}, status=error.status
            )
        except Exception:
            traceback.print_exc()
            self.json_response(
                {"error": "服务器处理请求时发生错误", "code": "server_error"},
                status=500,
            )

    def do_OPTIONS(self) -> None:
        self.send_response(204)
        self.send_header("Allow", "GET, POST, PATCH, DELETE, OPTIONS")
        self.send_header("Content-Length", "0")
        self.end_headers()

    def security_headers(self, frame: bool = False) -> None:
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; "
            "script-src 'self'; connect-src 'self'; frame-ancestors 'none';",
        )
        if not frame:
            self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "strict-origin-when-cross-origin")

    def json_response(
        self,
        payload: Dict[str, Any],
        status: int = 200,
        headers: Optional[Dict[str, str]] = None,
    ) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.security_headers()
        for key, value in (headers or {}).items():
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(body)

    def read_json(self) -> Dict[str, Any]:
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            raise AppError("请求长度无效")
        if length > 2 * 1024 * 1024:
            raise AppError("请求内容过大", 413)
        try:
            payload = json.loads(self.rfile.read(length).decode("utf-8") if length else "{}")
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise AppError("请求内容不是有效的 JSON")
        if not isinstance(payload, dict):
            raise AppError("请求内容格式错误")
        return payload

    def cookie_values(self) -> Dict[str, str]:
        jar = cookies.SimpleCookie()
        try:
            jar.load(self.headers.get("Cookie", ""))
        except cookies.CookieError:
            return {}
        return {key: value.value for key, value in jar.items()}

    def current_user(self) -> Optional[Dict[str, Any]]:
        token = self.cookie_values().get("yeyu_session")
        if not token:
            return None
        with DB_LOCK, db_connect() as db:
            row = db.execute(
                """
                SELECT u.id, u.name, u.email, u.created_at
                FROM sessions s JOIN users u ON u.id = s.user_id
                WHERE s.token = ? AND s.expires_at > ?
                """,
                (token, now_iso()),
            ).fetchone()
            return dict(row) if row else None

    def require_user(self) -> Dict[str, Any]:
        user = self.current_user()
        if not user:
            raise AppError("请先登录", 401, "unauthorized")
        return user

    def session_cookie(self, token: str, max_age: int) -> str:
        secure = self.headers.get("X-Forwarded-Proto", "").lower() == "https"
        parts = [
            "yeyu_session=" + token,
            "Path=/",
            "HttpOnly",
            "SameSite=Lax",
            "Max-Age={}".format(max_age),
        ]
        if secure:
            parts.append("Secure")
        return "; ".join(parts)

    def static_file(self, path: str) -> None:
        relative = "" if path in ("", "/") else urllib.parse.unquote(path.lstrip("/"))
        target = (STATIC_DIR / (relative or "index.html")).resolve()
        try:
            target.relative_to(STATIC_DIR.resolve())
        except ValueError:
            raise AppError("Not found", 404, "not_found")
        if not target.is_file():
            raise AppError("Not found", 404, "not_found")
        content_type = mimetypes.guess_type(str(target))[0] or "application/octet-stream"
        if content_type.startswith("text/") or content_type in {
            "application/javascript", "image/svg+xml"
        }:
            content_type += "; charset=utf-8"
        body = target.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header(
            "Cache-Control",
            "no-cache" if target.name == "index.html" else "public, max-age=3600",
        )
        self.security_headers()
        self.end_headers()
        self.wfile.write(body)

    # ---------- Routing ----------

    def api_get(self, path: str, query: Dict[str, List[str]]) -> None:
        if path == "/api/health":
            self.json_response({"ok": True, "time": now_iso()})
            return
        if path == "/api/setup-status":
            with DB_LOCK, db_connect() as db:
                count = db.execute("SELECT COUNT(*) FROM users").fetchone()[0]
            self.json_response({"needsSetup": count == 0})
            return
        if path == "/api/me":
            self.json_response({"user": self.require_user()})
            return
        if path == "/api/notes":
            self.list_notes(self.require_user(), query)
            return
        if path == "/api/files":
            self.list_files(self.require_user(), query)
            return

        match = re.fullmatch(r"/api/notes/(\d+)", path)
        if match:
            self.get_note(self.require_user(), int(match.group(1)))
            return

        match = re.fullmatch(r"/api/notes/(\d+)/export", path)
        if match:
            export_format = text((query.get("format") or ["txt"])[0], 20).lower()
            self.export_note(self.require_user(), int(match.group(1)), export_format)
            return

        match = re.fullmatch(r"/api/files/(\d+)/(download|preview)", path)
        if match:
            self.serve_file(
                self.require_user(), int(match.group(1)), match.group(2)
            )
            return

        raise AppError("Not found", 404, "not_found")

    def api_post(self, path: str) -> None:
        if path == "/api/setup":
            self.handle_setup()
            return
        if path == "/api/login":
            self.login()
            return
        if path == "/api/logout":
            self.logout()
            return
        if path == "/api/notes":
            self.create_note(self.require_user())
            return
        if path == "/api/files":
            self.upload_file(self.require_user(), None)
            return

        match = re.fullmatch(r"/api/notes/(\d+)/files", path)
        if match:
            self.upload_file(self.require_user(), int(match.group(1)))
            return

        raise AppError("Not found", 404, "not_found")

    def api_patch(self, path: str) -> None:
        match = re.fullmatch(r"/api/notes/(\d+)", path)
        if match:
            self.update_note(self.require_user(), int(match.group(1)))
            return
        raise AppError("Not found", 404, "not_found")

    def api_delete(self, path: str) -> None:
        match = re.fullmatch(r"/api/notes/(\d+)", path)
        if match:
            self.delete_note(self.require_user(), int(match.group(1)))
            return
        match = re.fullmatch(r"/api/files/(\d+)", path)
        if match:
            self.delete_file(self.require_user(), int(match.group(1)))
            return
        raise AppError("Not found", 404, "not_found")

    # ---------- Account ----------

    def handle_setup(self) -> None:
        data = self.read_json()
        name = text(data.get("name"), 80)
        email = email_text(data.get("email"))
        password = str(data.get("password", ""))
        if len(name) < 2:
            raise AppError("请填写至少 2 个字符的称呼")
        if not valid_email(email):
            raise AppError("请输入有效的邮箱地址")
        if len(password) < 8:
            raise AppError("密码至少需要 8 个字符")
        with DB_LOCK, db_connect() as db:
            count = db.execute("SELECT COUNT(*) FROM users").fetchone()[0]
            if count:
                raise AppError("笔记空间已经初始化，请直接登录", 409, "already_setup")
            cursor = db.execute(
                "INSERT INTO users (name, email, password_hash, created_at) VALUES (?, ?, ?, ?)",
                (name, email, hash_password(password), now_iso()),
            )
            user_id = cursor.lastrowid
            token = secrets.token_urlsafe(32)
            expires = (datetime.now(timezone.utc) + timedelta(days=SESSION_DAYS)).replace(
                microsecond=0
            )
            db.execute(
                "INSERT INTO sessions (token, user_id, expires_at, created_at) VALUES (?, ?, ?, ?)",
                (token, user_id, expires.isoformat(), now_iso()),
            )
            db.commit()
        self.json_response(
            {"user": {"id": user_id, "name": name, "email": email}},
            status=201,
            headers={"Set-Cookie": self.session_cookie(token, SESSION_DAYS * 86400)},
        )

    def login(self) -> None:
        data = self.read_json()
        email = email_text(data.get("email"))
        password = str(data.get("password", ""))
        with DB_LOCK, db_connect() as db:
            user = db.execute(
                "SELECT * FROM users WHERE email = ? COLLATE NOCASE", (email,)
            ).fetchone()
            if not user or not check_password(password, user["password_hash"]):
                time.sleep(0.12)
                raise AppError("邮箱或密码不正确", 401, "invalid_credentials")
            token = secrets.token_urlsafe(32)
            expires = (datetime.now(timezone.utc) + timedelta(days=SESSION_DAYS)).replace(
                microsecond=0
            )
            db.execute("DELETE FROM sessions WHERE expires_at <= ?", (now_iso(),))
            db.execute(
                "INSERT INTO sessions (token, user_id, expires_at, created_at) VALUES (?, ?, ?, ?)",
                (token, user["id"], expires.isoformat(), now_iso()),
            )
            db.commit()
            safe_user = {
                "id": user["id"],
                "name": user["name"],
                "email": user["email"],
                "created_at": user["created_at"],
            }
        self.json_response(
            {"user": safe_user},
            headers={"Set-Cookie": self.session_cookie(token, SESSION_DAYS * 86400)},
        )

    def logout(self) -> None:
        token = self.cookie_values().get("yeyu_session")
        if token:
            with DB_LOCK, db_connect() as db:
                db.execute("DELETE FROM sessions WHERE token = ?", (token,))
                db.commit()
        self.json_response(
            {"message": "已退出"}, headers={"Set-Cookie": self.session_cookie("", 0)}
        )

    # ---------- Notes ----------

    def owned_note(
        self, db: sqlite3.Connection, user: Dict[str, Any], note_id: int
    ) -> sqlite3.Row:
        note = db.execute(
            "SELECT * FROM notes WHERE id = ? AND user_id = ?",
            (note_id, user["id"]),
        ).fetchone()
        if not note:
            raise AppError("笔记不存在", 404, "not_found")
        return note

    def note_files(
        self, db: sqlite3.Connection, note_id: int
    ) -> List[Dict[str, Any]]:
        rows = db.execute(
            """
            SELECT id, note_id, original_name, extension, mime_type, size, created_at
            FROM files WHERE note_id = ? ORDER BY created_at
            """,
            (note_id,),
        ).fetchall()
        result = []
        for row in rows:
            item = dict(row)
            self.decorate_file(item)
            result.append(item)
        return result

    def note_detail(
        self, db: sqlite3.Connection, note: sqlite3.Row
    ) -> Dict[str, Any]:
        payload = dict(note)
        payload["files"] = self.note_files(db, note["id"])
        return payload

    def list_notes(
        self, user: Dict[str, Any], query: Dict[str, List[str]]
    ) -> None:
        search = text((query.get("search") or [""])[0], 120)
        tag = text((query.get("tag") or [""])[0], 80)
        pinned = (query.get("pinned") or [""])[0] == "1"
        where = ["n.user_id = ?"]
        params: List[Any] = [user["id"]]
        if search:
            pattern = "%" + search + "%"
            where.append("(n.title LIKE ? OR n.content_html LIKE ? OR n.tag LIKE ?)")
            params.extend([pattern, pattern, pattern])
        if tag:
            where.append("n.tag = ?")
            params.append(tag)
        if pinned:
            where.append("n.is_pinned = 1")
        with DB_LOCK, db_connect() as db:
            rows = db.execute(
                """
                SELECT n.id, n.title, n.content_html, n.tag, n.color, n.is_pinned,
                       n.created_at, n.updated_at,
                       (SELECT COUNT(*) FROM files f WHERE f.note_id = n.id) AS file_count
                FROM notes n WHERE {}
                ORDER BY n.is_pinned DESC, n.updated_at DESC
                """.format(" AND ".join(where)),
                params,
            ).fetchall()
            tags = [
                row[0]
                for row in db.execute(
                    "SELECT DISTINCT tag FROM notes WHERE user_id = ? AND tag <> '' ORDER BY tag",
                    (user["id"],),
                ).fetchall()
            ]
            totals = {
                "notes": db.execute(
                    "SELECT COUNT(*) FROM notes WHERE user_id = ?", (user["id"],)
                ).fetchone()[0],
                "files": db.execute(
                    "SELECT COUNT(*) FROM files WHERE user_id = ?", (user["id"],)
                ).fetchone()[0],
                "pinned": db.execute(
                    "SELECT COUNT(*) FROM notes WHERE user_id = ? AND is_pinned = 1",
                    (user["id"],),
                ).fetchone()[0],
            }
        notes = []
        for row in rows:
            item = dict(row)
            raw = re.sub(r"<[^>]+>", " ", item.pop("content_html", ""))
            item["excerpt"] = re.sub(r"\s+", " ", html.unescape(raw)).strip()[:150]
            notes.append(item)
        self.json_response(
            {
                "notes": notes,
                "tags": tags,
                "totals": totals,
                "filtered": len(notes),
            }
        )

    def get_note(self, user: Dict[str, Any], note_id: int) -> None:
        with DB_LOCK, db_connect() as db:
            note = self.owned_note(db, user, note_id)
            payload = self.note_detail(db, note)
        self.json_response({"note": payload})

    def create_note(self, user: Dict[str, Any]) -> None:
        data = self.read_json()
        title = text(data.get("title"), 200) or "未命名笔记"
        tag = text(data.get("tag"), 80)
        color = text(data.get("color"), 20) or "blue"
        if color not in {"blue", "yellow", "coral", "mint", "lilac"}:
            color = "blue"
        content = clean_html(str(data.get("contentHtml", "")))
        stamp = now_iso()
        with DB_LOCK, db_connect() as db:
            cursor = db.execute(
                """
                INSERT INTO notes
                    (user_id, title, content_html, tag, color, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (user["id"], title, content, tag, color, stamp, stamp),
            )
            note_id = cursor.lastrowid
            db.commit()
            note = db.execute("SELECT * FROM notes WHERE id = ?", (note_id,)).fetchone()
            payload = self.note_detail(db, note)
        self.json_response({"note": payload}, status=201)

    def update_note(self, user: Dict[str, Any], note_id: int) -> None:
        data = self.read_json()
        options = {
            "title": ("title", 200),
            "contentHtml": ("content_html", 2_000_000),
            "tag": ("tag", 80),
            "color": ("color", 20),
            "isPinned": ("is_pinned", 1),
        }
        updates: List[str] = []
        params: List[Any] = []
        for key, (column, limit) in options.items():
            if key not in data:
                continue
            if key == "contentHtml":
                value = clean_html(str(data.get(key) or ""), limit)
            elif key == "isPinned":
                value = 1 if data.get(key) else 0
            elif key == "color":
                value = text(data.get(key), limit)
                if value not in {"blue", "yellow", "coral", "mint", "lilac"}:
                    value = "blue"
            else:
                value = text(data.get(key), limit)
            if key == "title" and not value:
                raise AppError("标题不能为空")
            updates.append("{} = ?".format(column))
            params.append(value)
        if not updates:
            raise AppError("没有需要保存的内容")
        updates.append("updated_at = ?")
        params.append(now_iso())
        params.extend([note_id, user["id"]])
        with DB_LOCK, db_connect() as db:
            self.owned_note(db, user, note_id)
            db.execute(
                "UPDATE notes SET {} WHERE id = ? AND user_id = ?".format(
                    ", ".join(updates)
                ),
                params,
            )
            db.commit()
            note = db.execute("SELECT * FROM notes WHERE id = ?", (note_id,)).fetchone()
            payload = self.note_detail(db, note)
        self.json_response({"note": payload})

    def delete_note(self, user: Dict[str, Any], note_id: int) -> None:
        with DB_LOCK, db_connect() as db:
            self.owned_note(db, user, note_id)
            db.execute("DELETE FROM notes WHERE id = ? AND user_id = ?", (note_id, user["id"]))
            db.commit()
        self.json_response({"message": "笔记已删除，附件已保留在文件库"})

    # ---------- Files ----------

    def decorate_file(self, item: Dict[str, Any]) -> None:
        item["is_image"] = item["extension"] in IMAGE_EXTENSIONS
        item["preview_url"] = (
            "/api/files/{}/preview".format(item["id"]) if item["is_image"] else ""
        )
        item["download_url"] = "/api/files/{}/download".format(item["id"])

    def list_files(
        self, user: Dict[str, Any], query: Dict[str, List[str]]
    ) -> None:
        kind = text((query.get("kind") or [""])[0], 20)
        conditions = ["f.user_id = ?"]
        params: List[Any] = [user["id"]]
        if kind == "image":
            placeholders = ",".join("?" for _ in IMAGE_EXTENSIONS)
            conditions.append("f.extension IN ({})".format(placeholders))
            params.extend(sorted(IMAGE_EXTENSIONS))
        elif kind == "document":
            placeholders = ",".join("?" for _ in IMAGE_EXTENSIONS)
            conditions.append("f.extension NOT IN ({})".format(placeholders))
            params.extend(sorted(IMAGE_EXTENSIONS))
        with DB_LOCK, db_connect() as db:
            rows = db.execute(
                """
                SELECT f.*, n.title AS note_title
                FROM files f LEFT JOIN notes n ON n.id = f.note_id
                WHERE {}
                ORDER BY f.created_at DESC
                """.format(" AND ".join(conditions)),
                params,
            ).fetchall()
        result = []
        for row in rows:
            item = dict(row)
            self.decorate_file(item)
            result.append(item)
        self.json_response({"files": result, "total": len(result)})

    def upload_file(self, user: Dict[str, Any], note_id: Optional[int]) -> None:
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            raise AppError("上传长度无效")
        if length <= 0:
            raise AppError("没有收到文件")
        if length > MAX_UPLOAD_BYTES + 2 * 1024 * 1024:
            raise AppError(
                "文件不能超过 {} MB".format(MAX_UPLOAD_BYTES // (1024 * 1024)),
                413,
                "file_too_large",
            )
        content_type = self.headers.get("Content-Type", "")
        if "multipart/form-data" not in content_type:
            raise AppError("上传格式错误")
        form = cgi.FieldStorage(
            fp=self.rfile,
            headers=self.headers,
            environ={
                "REQUEST_METHOD": "POST",
                "CONTENT_TYPE": content_type,
                "CONTENT_LENGTH": str(length),
            },
            keep_blank_values=True,
        )
        item = form["file"] if "file" in form else None
        if item is None or not getattr(item, "filename", ""):
            raise AppError("请选择文件")

        if note_id is None and "noteId" in form and text(form["noteId"].value, 20):
            try:
                note_id = int(form["noteId"].value)
            except ValueError:
                raise AppError("笔记编号无效")
        if note_id is not None:
            with DB_LOCK, db_connect() as db:
                self.owned_note(db, user, note_id)

        filename = text(str(item.filename).replace("\\", "/").rsplit("/", 1)[-1], 255)
        extension = Path(filename).suffix.lower()
        if extension not in ALLOWED_FILES:
            raise AppError("不支持此文件格式", 400, "unsupported_file")
        stored = uuid.uuid4().hex + extension
        destination = FILES_DIR / stored
        size = 0
        try:
            with destination.open("wb") as output:
                while True:
                    chunk = item.file.read(1024 * 1024)
                    if not chunk:
                        break
                    size += len(chunk)
                    if size > MAX_UPLOAD_BYTES:
                        raise AppError(
                            "文件不能超过 {} MB".format(
                                MAX_UPLOAD_BYTES // (1024 * 1024)
                            ),
                            413,
                        )
                    output.write(chunk)
            if size == 0:
                raise AppError("文件为空")
            mime = item.type or mimetypes.guess_type(filename)[0] or "application/octet-stream"
            with DB_LOCK, db_connect() as db:
                cursor = db.execute(
                    """
                    INSERT INTO files
                        (user_id, note_id, original_name, stored_name, extension,
                         mime_type, size, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        user["id"],
                        note_id,
                        filename,
                        stored,
                        extension,
                        mime,
                        size,
                        now_iso(),
                    ),
                )
                if note_id is not None:
                    db.execute(
                        "UPDATE notes SET updated_at = ? WHERE id = ?",
                        (now_iso(), note_id),
                    )
                db.commit()
                row = db.execute("SELECT * FROM files WHERE id = ?", (cursor.lastrowid,)).fetchone()
            result = dict(row)
            self.decorate_file(result)
        except Exception:
            if destination.exists():
                destination.unlink()
            raise
        self.json_response({"file": result, "message": "文件已保存"}, status=201)

    def serve_file(self, user: Dict[str, Any], file_id: int, mode: str) -> None:
        with DB_LOCK, db_connect() as db:
            row = db.execute(
                "SELECT * FROM files WHERE id = ? AND user_id = ?",
                (file_id, user["id"]),
            ).fetchone()
        if not row:
            raise AppError("文件不存在", 404, "not_found")
        if mode == "preview" and row["extension"] not in IMAGE_EXTENSIONS:
            raise AppError("此文件不支持预览")
        path = FILES_DIR / row["stored_name"]
        if not path.is_file():
            raise AppError("文件已丢失", 404, "file_missing")
        body = path.read_bytes()
        disposition = "inline" if mode == "preview" else "attachment"
        ascii_name = re.sub(r"[^A-Za-z0-9._-]", "_", row["original_name"]) or "file"
        self.send_response(200)
        self.send_header(
            "Content-Type",
            row["mime_type"] if mode == "preview" else (row["mime_type"] or "application/octet-stream"),
        )
        self.send_header("Content-Length", str(len(body)))
        self.send_header(
            "Content-Disposition",
            "{}; filename=\"{}\"; filename*=UTF-8''{}".format(
                disposition,
                ascii_name,
                urllib.parse.quote(row["original_name"]),
            ),
        )
        self.send_header("Cache-Control", "private, max-age=300")
        self.security_headers()
        self.end_headers()
        self.wfile.write(body)

    def delete_file(self, user: Dict[str, Any], file_id: int) -> None:
        with DB_LOCK, db_connect() as db:
            row = db.execute(
                "SELECT * FROM files WHERE id = ? AND user_id = ?",
                (file_id, user["id"]),
            ).fetchone()
            if not row:
                raise AppError("文件不存在", 404, "not_found")
            db.execute("DELETE FROM files WHERE id = ?", (file_id,))
            db.commit()
        path = FILES_DIR / row["stored_name"]
        if path.is_file():
            path.unlink()
        self.json_response({"message": "文件已永久删除"})

    # ---------- Export ----------

    def export_note(self, user: Dict[str, Any], note_id: int, kind: str) -> None:
        with DB_LOCK, db_connect() as db:
            note = self.owned_note(db, user, note_id)
            note_dict = dict(note)
            files = self.note_files(db, note_id)

        if kind == "docx":
            body = note_docx(note_dict, files)
            extension = "docx"
            mime = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        elif kind == "pdf":
            temp = FILES_DIR / (".pdf-" + uuid.uuid4().hex + ".pdf")
            try:
                note_pdf(note_dict, files, temp)
                body = temp.read_bytes()
            except Exception as error:
                raise AppError(str(error), 500, "export_failed")
            finally:
                if temp.exists():
                    temp.unlink()
            extension = "pdf"
            mime = "application/pdf"
        elif kind in {"md", "markdown"}:
            body = note_markdown(note_dict, files).encode("utf-8")
            extension = "md"
            mime = "text/markdown; charset=utf-8"
        elif kind == "html":
            body = note_html(note_dict, files).encode("utf-8")
            extension = "html"
            mime = "text/html; charset=utf-8"
        elif kind == "txt":
            body = note_text(note_dict, files).encode("utf-8")
            extension = "txt"
            mime = "text/plain; charset=utf-8"
        else:
            raise AppError("不支持的导出格式", 400, "unsupported_export")

        basename = re.sub(r'[\\/:*?"<>|\r\n]+', "_", note["title"]).strip()[:80] or "笔记"
        filename = basename + "." + extension
        ascii_name = re.sub(r"[^A-Za-z0-9._-]", "_", filename) or "note." + extension
        self.send_response(200)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(body)))
        self.send_header(
            "Content-Disposition",
            "attachment; filename=\"{}\"; filename*=UTF-8''{}".format(
                ascii_name, urllib.parse.quote(filename)
            ),
        )
        self.send_header("Cache-Control", "no-store")
        self.security_headers()
        self.end_headers()
        self.wfile.write(body)


def run() -> None:
    initialize()
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    print("")
    print("  页屿笔记 / YEYU NOTES")
    print("  ---------------------------------")
    print("  网站地址: http://{}:{}".format(HOST, PORT))
    print("  数据目录: {}".format(DATA_DIR))
    print("  首次打开时创建你的私人账号")
    print("  按 Ctrl+C 停止服务")
    print("")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n服务已停止")
    finally:
        server.server_close()


if __name__ == "__main__":
    run()
