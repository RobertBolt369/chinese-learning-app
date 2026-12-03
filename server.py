#!/usr/bin/env python3
"""
Chinese Learning App - Local & Public-Ready Server
Zero external dependencies: uses Python standard library (http.server, sqlite3, json, hmac, hashlib).
"""

import hashlib
import hmac
import json
import mimetypes
import os
import secrets
import shutil
import socket
import sqlite3
import sys
import urllib.parse
from datetime import datetime, timezone
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = Path(os.environ.get("DATA_DIR", str(BASE_DIR / "data")))
STATIC_DIR = BASE_DIR / "static"
DB_PATH = DATA_DIR / "vocab.db"
SEED_DB_PATH = BASE_DIR / "seed_vocab.db"
CONFIG_PATH = DATA_DIR / "config.json"

DEFAULT_PORT = int(os.environ.get("PORT", "8765"))
# Set APP_PIN env var to override config.json PIN (empty string disables auth)
ENV_PIN = os.environ.get("APP_PIN")


def ensure_setup() -> dict:
    """Create data directory, config.json, and SQLite schema if missing."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    if CONFIG_PATH.exists():
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            config = json.load(f)
    else:
        config = {
            "pin": "1234",
            "secret": secrets.token_hex(32),
        }
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(config, f, indent=2, ensure_ascii=False)

    if ENV_PIN is not None:
        config["pin"] = ENV_PIN

    if not DB_PATH.exists() and SEED_DB_PATH.exists():
        shutil.copy2(SEED_DB_PATH, DB_PATH)

    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS vocab (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                hanzi TEXT NOT NULL,
                pinyin TEXT NOT NULL,
                meaning TEXT NOT NULL,
                meaning_en TEXT DEFAULT '',
                example TEXT DEFAULT '',
                note TEXT DEFAULT '',
                tag TEXT DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
            """
        )
        cols = {r[1] for r in conn.execute("PRAGMA table_info(vocab)").fetchall()}
        if "meaning_en" not in cols:
            conn.execute("ALTER TABLE vocab ADD COLUMN meaning_en TEXT DEFAULT ''")
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_vocab_updated ON vocab(updated_at DESC)"
        )
        # Seed sample words if table is empty
        count = conn.execute("SELECT COUNT(*) FROM vocab").fetchone()[0]
        if count == 0:
            now = utc_now()
            samples = [
                ("你好", "nǐ hǎo", "Xin chào", "你好，很高兴认识你。", "Giao tiếp cơ bản", "HSK1", now, now),
                ("谢谢", "xiè xie", "Cảm ơn", "谢谢你的帮助！", "", "HSK1", now, now),
                ("学习", "xué xí", "Học tập", "我每天学习中文。", "Động từ", "HSK1", now, now),
            ]
            conn.executemany(
                """
                INSERT INTO vocab (hanzi, pinyin, meaning, example, note, tag, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                samples,
            )
        conn.commit()

    return config


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def get_db() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def get_local_ip() -> str:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("8.8.8.8", 80))
            return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"


def make_token(secret: str, pin: str) -> str:
    msg = f"auth:{pin}".encode("utf-8")
    return hmac.new(secret.encode("utf-8"), msg, hashlib.sha256).hexdigest()


class AppHandler(BaseHTTPRequestHandler):
    server_version = "ChineseVocabApp/1.0"

    @property
    def app_config(self) -> dict:
        return self.server.app_config  # type: ignore[attr-defined]

    def log_message(self, format: str, *args) -> None:
        # Clean concise logging
        sys.stdout.write(f"[{self.log_date_time_string()}] {self.address_string()} - {format % args}\n")
        sys.stdout.flush()

    def send_json(self, status: int, data: object) -> None:
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def read_json_body(self) -> dict | None:
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            return None
        if length <= 0 or length > 5 * 1024 * 1024:
            return None
        raw = self.rfile.read(length)
        try:
            return json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            return None

    def is_authenticated(self) -> bool:
        pin = self.app_config.get("pin", "")
        if not pin:
            return True
        auth_header = self.headers.get("Authorization", "")
        if not auth_header.startswith("Bearer "):
            return False
        token = auth_header[7:].strip()
        expected = make_token(self.app_config["secret"], pin)
        return hmac.compare_digest(token, expected)

    def require_auth(self) -> bool:
        if not self.is_authenticated():
            self.send_json(HTTPStatus.UNAUTHORIZED, {"error": "Chưa đăng nhập hoặc sai mã PIN."})
            return False
        return True

    def do_GET(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        if path == "/api/health":
            self.send_json(HTTPStatus.OK, {"status": "ok", "auth_required": bool(self.app_config.get("pin"))})
            return

        if path == "/api/vocab":
            if not self.require_auth():
                return
            self.handle_list_vocab(parsed.query)
            return

        if path == "/api/export":
            if not self.require_auth():
                return
            self.handle_export()
            return

        # Serve static files
        self.serve_static(path)

    def do_POST(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        if path == "/api/login":
            self.handle_login()
            return

        if path == "/api/vocab":
            if not self.require_auth():
                return
            self.handle_create_vocab()
            return

        if path == "/api/import":
            if not self.require_auth():
                return
            self.handle_import()
            return

        if path == "/api/settings/pin":
            if not self.require_auth():
                return
            self.handle_change_pin()
            return

        self.send_json(HTTPStatus.NOT_FOUND, {"error": "Not found"})

    def do_PUT(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        if path.startswith("/api/vocab/"):
            if not self.require_auth():
                return
            vocab_id = self.parse_id(path.removeprefix("/api/vocab/"))
            if vocab_id is None:
                self.send_json(HTTPStatus.BAD_REQUEST, {"error": "ID không hợp lệ."})
                return
            self.handle_update_vocab(vocab_id)
            return

        self.send_json(HTTPStatus.NOT_FOUND, {"error": "Not found"})

    def do_DELETE(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        if path.startswith("/api/vocab/"):
            if not self.require_auth():
                return
            vocab_id = self.parse_id(path.removeprefix("/api/vocab/"))
            if vocab_id is None:
                self.send_json(HTTPStatus.BAD_REQUEST, {"error": "ID không hợp lệ."})
                return
            self.handle_delete_vocab(vocab_id)
            return

        self.send_json(HTTPStatus.NOT_FOUND, {"error": "Not found"})

    @staticmethod
    def parse_id(raw: str) -> int | None:
        try:
            val = int(raw.strip("/"))
            return val if val > 0 else None
        except ValueError:
            return None

    def handle_login(self) -> None:
        pin = self.app_config.get("pin", "")
        if not pin:
            self.send_json(HTTPStatus.OK, {"token": "", "auth_required": False})
            return
        body = self.read_json_body()
        if not body or not isinstance(body.get("pin"), str):
            self.send_json(HTTPStatus.BAD_REQUEST, {"error": "Vui lòng nhập mã PIN."})
            return
        if not hmac.compare_digest(body["pin"].strip(), pin):
            self.send_json(HTTPStatus.UNAUTHORIZED, {"error": "Mã PIN không đúng."})
            return
        token = make_token(self.app_config["secret"], pin)
        self.send_json(HTTPStatus.OK, {"token": token, "auth_required": True})

    def handle_change_pin(self) -> None:
        if ENV_PIN is not None:
            self.send_json(HTTPStatus.BAD_REQUEST, {"error": "PIN đang được cấu hình qua biến môi trường APP_PIN."})
            return
        body = self.read_json_body()
        if not body or not isinstance(body.get("new_pin"), str):
            self.send_json(HTTPStatus.BAD_REQUEST, {"error": "Thiếu mã PIN mới."})
            return
        new_pin = body["new_pin"].strip()
        if len(new_pin) < 4:
            self.send_json(HTTPStatus.BAD_REQUEST, {"error": "Mã PIN phải có ít nhất 4 ký tự."})
            return
        self.app_config["pin"] = new_pin
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(self.app_config, f, indent=2, ensure_ascii=False)
        token = make_token(self.app_config["secret"], new_pin)
        self.send_json(HTTPStatus.OK, {"token": token, "message": "Đã cập nhật mã PIN."})

    def handle_list_vocab(self, query_str: str) -> None:
        params = urllib.parse.parse_qs(query_str)
        q = params.get("q", [""])[0].strip()
        tag = params.get("tag", [""])[0].strip()

        sql = "SELECT id, hanzi, pinyin, meaning, meaning_en, example, note, tag, created_at, updated_at FROM vocab WHERE 1=1"
        args: list[str] = []

        if q:
            sql += " AND (hanzi LIKE ? OR pinyin LIKE ? OR meaning LIKE ? OR meaning_en LIKE ? OR example LIKE ? OR note LIKE ?)"
            like = f"%{q}%"
            args.extend([like, like, like, like, like, like])
        if tag:
            sql += " AND tag = ?"
            args.append(tag)

        sql += " ORDER BY updated_at DESC, id DESC"

        with get_db() as conn:
            rows = [dict(r) for r in conn.execute(sql, args).fetchall()]
            tag_rows = conn.execute(
                "SELECT tag, COUNT(*) AS cnt FROM vocab WHERE tag != '' GROUP BY tag ORDER BY tag ASC"
            ).fetchall()
            tags = [r[0] for r in tag_rows]
            tag_counts = {r[0]: r[1] for r in tag_rows}
            total_all = conn.execute("SELECT COUNT(*) FROM vocab").fetchone()[0]
        self.send_json(
            HTTPStatus.OK,
            {
                "items": rows,
                "tags": tags,
                "tag_counts": tag_counts,
                "total_all": total_all,
                "total": len(rows),
            },
        )

    def handle_create_vocab(self) -> None:
        body = self.read_json_body()
        if not body:
            self.send_json(HTTPStatus.BAD_REQUEST, {"error": "Dữ liệu JSON không hợp lệ."})
            return

        hanzi = str(body.get("hanzi", "")).strip()
        pinyin = str(body.get("pinyin", "")).strip()
        meaning = str(body.get("meaning", "")).strip()
        meaning_en = str(body.get("meaning_en", "")).strip()
        example = str(body.get("example", "")).strip()
        note = str(body.get("note", "")).strip()
        tag = str(body.get("tag", "")).strip()

        if not hanzi or not pinyin or not meaning:
            self.send_json(
                HTTPStatus.BAD_REQUEST,
                {"error": "Hán tự, Pinyin và Nghĩa tiếng Việt là bắt buộc."},
            )
            return

        now = utc_now()
        with get_db() as conn:
            cur = conn.execute(
                """
                INSERT INTO vocab (hanzi, pinyin, meaning, meaning_en, example, note, tag, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (hanzi, pinyin, meaning, meaning_en, example, note, tag, now, now),
            )
            conn.commit()
            row = dict(
                conn.execute("SELECT * FROM vocab WHERE id = ?", (cur.lastrowid,)).fetchone()
            )
        self.send_json(HTTPStatus.CREATED, row)

    def handle_update_vocab(self, vocab_id: int) -> None:
        body = self.read_json_body()
        if not body:
            self.send_json(HTTPStatus.BAD_REQUEST, {"error": "Dữ liệu JSON không hợp lệ."})
            return

        hanzi = str(body.get("hanzi", "")).strip()
        pinyin = str(body.get("pinyin", "")).strip()
        meaning = str(body.get("meaning", "")).strip()
        meaning_en = str(body.get("meaning_en", "")).strip()
        example = str(body.get("example", "")).strip()
        note = str(body.get("note", "")).strip()
        tag = str(body.get("tag", "")).strip()

        if not hanzi or not pinyin or not meaning:
            self.send_json(
                HTTPStatus.BAD_REQUEST,
                {"error": "Hán tự, Pinyin và Nghĩa tiếng Việt là bắt buộc."},
            )
            return

        now = utc_now()
        with get_db() as conn:
            cur = conn.execute(
                """
                UPDATE vocab
                SET hanzi = ?, pinyin = ?, meaning = ?, meaning_en = ?, example = ?, note = ?, tag = ?, updated_at = ?
                WHERE id = ?
                """,
                (hanzi, pinyin, meaning, meaning_en, example, note, tag, now, vocab_id),
            )
            conn.commit()
            if cur.rowcount == 0:
                self.send_json(HTTPStatus.NOT_FOUND, {"error": "Không tìm thấy từ vựng."})
                return
            row = dict(
                conn.execute("SELECT * FROM vocab WHERE id = ?", (vocab_id,)).fetchone()
            )
        self.send_json(HTTPStatus.OK, row)

    def handle_delete_vocab(self, vocab_id: int) -> None:
        with get_db() as conn:
            cur = conn.execute("DELETE FROM vocab WHERE id = ?", (vocab_id,))
            conn.commit()
            if cur.rowcount == 0:
                self.send_json(HTTPStatus.NOT_FOUND, {"error": "Không tìm thấy từ vựng."})
                return
        self.send_json(HTTPStatus.OK, {"deleted": vocab_id})

    def handle_export(self) -> None:
        with get_db() as conn:
            rows = [
                dict(r)
                for r in conn.execute(
                    "SELECT hanzi, pinyin, meaning, meaning_en, example, note, tag, created_at, updated_at FROM vocab ORDER BY id ASC"
                ).fetchall()
            ]
        self.send_json(HTTPStatus.OK, {"exported_at": utc_now(), "items": rows})

    def handle_import(self) -> None:
        body = self.read_json_body()
        if not body or not isinstance(body.get("items"), list):
            self.send_json(HTTPStatus.BAD_REQUEST, {"error": "Định dạng file import không hợp lệ."})
            return

        added = 0
        now = utc_now()
        with get_db() as conn:
            for item in body["items"]:
                if not isinstance(item, dict):
                    continue
                hanzi = str(item.get("hanzi", "")).strip()
                pinyin = str(item.get("pinyin", "")).strip()
                meaning = str(item.get("meaning", "")).strip()
                if not hanzi or not pinyin or not meaning:
                    continue
                meaning_en = str(item.get("meaning_en", "")).strip()
                example = str(item.get("example", "")).strip()
                note = str(item.get("note", "")).strip()
                tag = str(item.get("tag", "")).strip()
                conn.execute(
                    """
                    INSERT INTO vocab (hanzi, pinyin, meaning, meaning_en, example, note, tag, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (hanzi, pinyin, meaning, meaning_en, example, note, tag, now, now),
                )
                added += 1
            conn.commit()
        self.send_json(HTTPStatus.OK, {"imported": added})

    def serve_static(self, req_path: str) -> None:
        if req_path == "/" or req_path == "":
            rel_path = "index.html"
        else:
            rel_path = req_path.lstrip("/")

        target = (STATIC_DIR / rel_path).resolve()
        if not str(target).startswith(str(STATIC_DIR.resolve())) or not target.is_file():
            self.send_error(HTTPStatus.NOT_FOUND, "File not found")
            return

        mime, _ = mimetypes.guess_type(str(target))
        if not mime:
            mime = "application/octet-stream"
        if mime.startswith("text/") or mime in ("application/javascript", "application/json"):
            mime = f"{mime}; charset=utf-8"

        data = target.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(data)


def main() -> None:
    config = ensure_setup()
    server = ThreadingHTTPServer(("0.0.0.0", DEFAULT_PORT), AppHandler)
    server.app_config = config  # type: ignore[attr-defined]

    local_ip = get_local_ip()
    print("=" * 56)
    print("  CHINESE LEARNING APP - VOCABULARY SERVER")
    print("=" * 56)
    print(f"  May tinh : http://localhost:{DEFAULT_PORT}")
    print(f"  Dien thoai (cung Wi-Fi): http://{local_ip}:{DEFAULT_PORT}")
    if config.get("pin"):
        print(f"  Ma PIN mac dinh: {config['pin']} (co the doi trong App)")
    else:
        print("  Che do: Khong yeu cau ma PIN")
    print("  Database : " + str(DB_PATH))
    print("=" * 56)
    print("  Nhan Ctrl+C de dung server.")

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nDang tat server...")
        server.server_close()


if __name__ == "__main__":
    main()
