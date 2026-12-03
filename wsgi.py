#!/usr/bin/env python3
"""
WSGI entrypoint for PythonAnywhere (and any standard WSGI server).
Zero external dependencies.
"""

import hmac
import json
import mimetypes
import os
import sqlite3
import urllib.parse
from http import HTTPStatus
from pathlib import Path

import server as app_server

CONFIG = app_server.ensure_setup()


def _json_response(start_response, status: HTTPStatus, payload: object):
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    headers = [
        ("Content-Type", "application/json; charset=utf-8"),
        ("Content-Length", str(len(body))),
        ("Cache-Control", "no-store"),
    ]
    start_response(f"{status.value} {status.phrase}", headers)
    return [body]


def _read_json(environ) -> dict | None:
    try:
        length = int(environ.get("CONTENT_LENGTH") or "0")
    except ValueError:
        return None
    if length <= 0 or length > 5 * 1024 * 1024:
        return None
    raw = environ["wsgi.input"].read(length)
    try:
        return json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None


def _is_authenticated(environ) -> bool:
    pin = CONFIG.get("pin", "")
    if not pin:
        return True
    auth = environ.get("HTTP_AUTHORIZATION", "")
    if not auth.startswith("Bearer "):
        return False
    token = auth[7:].strip()
    expected = app_server.make_token(CONFIG["secret"], pin)
    return hmac.compare_digest(token, expected)


def _serve_static(start_response, req_path: str):
    rel_path = "index.html" if req_path in ("/", "") else req_path.lstrip("/")
    target = (app_server.STATIC_DIR / rel_path).resolve()
    if not str(target).startswith(str(app_server.STATIC_DIR.resolve())) or not target.is_file():
        return _json_response(start_response, HTTPStatus.NOT_FOUND, {"error": "File not found"})

    mime, _ = mimetypes.guess_type(str(target))
    if not mime:
        mime = "application/octet-stream"
    if mime.startswith("text/") or mime in ("application/javascript", "application/json"):
        mime = f"{mime}; charset=utf-8"

    data = target.read_bytes()
    headers = [
        ("Content-Type", mime),
        ("Content-Length", str(len(data))),
        ("Cache-Control", "no-cache"),
    ]
    start_response("200 OK", headers)
    return [data]


def application(environ, start_response):
    method = environ.get("REQUEST_METHOD", "GET").upper()
    path = environ.get("PATH_INFO", "/")
    query_str = environ.get("QUERY_STRING", "")

    if method == "GET" and path == "/api/health":
        return _json_response(
            start_response,
            HTTPStatus.OK,
            {"status": "ok", "auth_required": bool(CONFIG.get("pin"))},
        )

    if method == "POST" and path == "/api/login":
        pin = CONFIG.get("pin", "")
        if not pin:
            return _json_response(start_response, HTTPStatus.OK, {"token": "", "auth_required": False})
        body = _read_json(environ)
        if not body or not isinstance(body.get("pin"), str):
            return _json_response(start_response, HTTPStatus.BAD_REQUEST, {"error": "Vui lòng nhập mã PIN."})
        if not hmac.compare_digest(body["pin"].strip(), pin):
            return _json_response(start_response, HTTPStatus.UNAUTHORIZED, {"error": "Mã PIN không đúng."})
        token = app_server.make_token(CONFIG["secret"], pin)
        return _json_response(start_response, HTTPStatus.OK, {"token": token, "auth_required": True})

    if path.startswith("/api/"):
        if not _is_authenticated(environ):
            return _json_response(start_response, HTTPStatus.UNAUTHORIZED, {"error": "Chưa đăng nhập hoặc sai mã PIN."})

    if method == "GET" and path == "/api/vocab":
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

        with app_server.get_db() as conn:
            rows = [dict(r) for r in conn.execute(sql, args).fetchall()]
            tag_rows = conn.execute(
                "SELECT tag, COUNT(*) AS cnt FROM vocab WHERE tag != '' GROUP BY tag ORDER BY tag ASC"
            ).fetchall()
            tags = [r[0] for r in tag_rows]
            tag_counts = {r[0]: r[1] for r in tag_rows}
            total_all = conn.execute("SELECT COUNT(*) FROM vocab").fetchone()[0]
        return _json_response(
            start_response,
            HTTPStatus.OK,
            {"items": rows, "tags": tags, "tag_counts": tag_counts, "total_all": total_all, "total": len(rows)},
        )

    if method == "POST" and path == "/api/vocab":
        body = _read_json(environ)
        if not body:
            return _json_response(start_response, HTTPStatus.BAD_REQUEST, {"error": "Dữ liệu JSON không hợp lệ."})
        hanzi = str(body.get("hanzi", "")).strip()
        pinyin = str(body.get("pinyin", "")).strip()
        meaning = str(body.get("meaning", "")).strip()
        meaning_en = str(body.get("meaning_en", "")).strip()
        example = str(body.get("example", "")).strip()
        note = str(body.get("note", "")).strip()
        tag = str(body.get("tag", "")).strip()
        if not hanzi or not pinyin or not meaning:
            return _json_response(start_response, HTTPStatus.BAD_REQUEST, {"error": "Hán tự, Pinyin và Nghĩa tiếng Việt là bắt buộc."})
        now = app_server.utc_now()
        with app_server.get_db() as conn:
            cur = conn.execute(
                """
                INSERT INTO vocab (hanzi, pinyin, meaning, meaning_en, example, note, tag, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (hanzi, pinyin, meaning, meaning_en, example, note, tag, now, now),
            )
            conn.commit()
            row = dict(conn.execute("SELECT * FROM vocab WHERE id = ?", (cur.lastrowid,)).fetchone())
        return _json_response(start_response, HTTPStatus.CREATED, row)

    if method == "PUT" and path.startswith("/api/vocab/"):
        vocab_id = app_server.AppHandler.parse_id(path.removeprefix("/api/vocab/"))
        if vocab_id is None:
            return _json_response(start_response, HTTPStatus.BAD_REQUEST, {"error": "ID không hợp lệ."})
        body = _read_json(environ)
        if not body:
            return _json_response(start_response, HTTPStatus.BAD_REQUEST, {"error": "Dữ liệu JSON không hợp lệ."})
        hanzi = str(body.get("hanzi", "")).strip()
        pinyin = str(body.get("pinyin", "")).strip()
        meaning = str(body.get("meaning", "")).strip()
        meaning_en = str(body.get("meaning_en", "")).strip()
        example = str(body.get("example", "")).strip()
        note = str(body.get("note", "")).strip()
        tag = str(body.get("tag", "")).strip()
        if not hanzi or not pinyin or not meaning:
            return _json_response(start_response, HTTPStatus.BAD_REQUEST, {"error": "Hán tự, Pinyin và Nghĩa tiếng Việt là bắt buộc."})
        now = app_server.utc_now()
        with app_server.get_db() as conn:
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
                return _json_response(start_response, HTTPStatus.NOT_FOUND, {"error": "Không tìm thấy từ vựng."})
            row = dict(conn.execute("SELECT * FROM vocab WHERE id = ?", (vocab_id,)).fetchone())
        return _json_response(start_response, HTTPStatus.OK, row)

    if method == "DELETE" and path.startswith("/api/vocab/"):
        vocab_id = app_server.AppHandler.parse_id(path.removeprefix("/api/vocab/"))
        if vocab_id is None:
            return _json_response(start_response, HTTPStatus.BAD_REQUEST, {"error": "ID không hợp lệ."})
        with app_server.get_db() as conn:
            cur = conn.execute("DELETE FROM vocab WHERE id = ?", (vocab_id,))
            conn.commit()
            if cur.rowcount == 0:
                return _json_response(start_response, HTTPStatus.NOT_FOUND, {"error": "Không tìm thấy từ vựng."})
        return _json_response(start_response, HTTPStatus.OK, {"deleted": vocab_id})

    if method == "GET" and path == "/api/export":
        with app_server.get_db() as conn:
            rows = [
                dict(r)
                for r in conn.execute(
                    "SELECT hanzi, pinyin, meaning, meaning_en, example, note, tag, created_at, updated_at FROM vocab ORDER BY id ASC"
                ).fetchall()
            ]
        return _json_response(start_response, HTTPStatus.OK, {"exported_at": app_server.utc_now(), "items": rows})

    if method == "POST" and path == "/api/import":
        body = _read_json(environ)
        if not body or not isinstance(body.get("items"), list):
            return _json_response(start_response, HTTPStatus.BAD_REQUEST, {"error": "Định dạng file import không hợp lệ."})
        added = 0
        now = app_server.utc_now()
        with app_server.get_db() as conn:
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
        return _json_response(start_response, HTTPStatus.OK, {"imported": added})

    if method == "POST" and path == "/api/settings/pin":
        if app_server.ENV_PIN is not None:
            return _json_response(start_response, HTTPStatus.BAD_REQUEST, {"error": "PIN đang được cấu hình qua biến môi trường APP_PIN."})
        body = _read_json(environ)
        if not body or not isinstance(body.get("new_pin"), str):
            return _json_response(start_response, HTTPStatus.BAD_REQUEST, {"error": "Thiếu mã PIN mới."})
        new_pin = body["new_pin"].strip()
        if len(new_pin) < 4:
            return _json_response(start_response, HTTPStatus.BAD_REQUEST, {"error": "Mã PIN phải có ít nhất 4 ký tự."})
        CONFIG["pin"] = new_pin
        with open(app_server.CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(CONFIG, f, indent=2, ensure_ascii=False)
        token = app_server.make_token(CONFIG["secret"], new_pin)
        return _json_response(start_response, HTTPStatus.OK, {"token": token, "message": "Đã cập nhật mã PIN."})

    if method == "GET":
        return _serve_static(start_response, path)

    return _json_response(start_response, HTTPStatus.NOT_FOUND, {"error": "Not found"})
