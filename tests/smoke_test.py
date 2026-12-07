"""End-to-end checks for Yeyu Notes using a temporary data directory."""

import base64
import http.cookiejar
import io
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
import uuid
import zipfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


class Client:
    def __init__(self, base):
        self.base = base
        self.jar = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(self.jar)
        )

    def request(self, path, method="GET", body=None, headers=None):
        request = urllib.request.Request(
            self.base + path,
            data=body,
            method=method,
            headers=headers or {},
        )
        try:
            with self.opener.open(request, timeout=60) as response:
                payload = response.read()
                content_type = response.headers.get("Content-Type", "")
                if "application/json" in content_type:
                    payload = json.loads(payload.decode("utf-8"))
                return response.status, payload, response.headers
        except urllib.error.HTTPError as error:
            payload = error.read()
            if "application/json" in error.headers.get("Content-Type", ""):
                payload = json.loads(payload.decode("utf-8"))
            return error.code, payload, error.headers

    def json(self, path, method="GET", payload=None):
        body = None
        headers = {}
        if payload is not None:
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            headers["Content-Type"] = "application/json"
        return self.request(path, method, body, headers)

    def upload(self, path, filename, content, mime="application/octet-stream"):
        boundary = "----Yeyu" + uuid.uuid4().hex
        body = b"\r\n".join(
            [
                ("--" + boundary).encode(),
                (
                    'Content-Disposition: form-data; name="file"; filename="{}"'
                    .format(filename)
                ).encode(),
                ("Content-Type: " + mime).encode(),
                b"",
                content,
                ("--" + boundary + "--").encode(),
                b"",
            ]
        )
        return self.request(
            path,
            "POST",
            body,
            {"Content-Type": "multipart/form-data; boundary=" + boundary},
        )


def main():
    port = free_port()
    base = "http://127.0.0.1:{}".format(port)
    with tempfile.TemporaryDirectory(prefix="yeyu-test-") as data:
        env = os.environ.copy()
        env["YEYU_DATA_DIR"] = data
        env["YEYU_PORT"] = str(port)
        process = subprocess.Popen(
            [sys.executable, str(ROOT / "server.py")],
            cwd=str(ROOT),
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
        )
        try:
            client = Client(base)
            for _ in range(60):
                try:
                    status, payload, _ = client.request("/api/setup-status")
                    if status == 200:
                        break
                except urllib.error.URLError:
                    pass
                time.sleep(0.1)
            else:
                raise RuntimeError("server did not start")
            assert payload["needsSetup"] is True

            status, result, _ = client.json(
                "/api/setup",
                "POST",
                {
                    "name": "测试主人",
                    "email": "owner@example.com",
                    "password": "private-notes-2026",
                },
            )
            assert status == 201 and result["user"]["email"] == "owner@example.com"

            rich = (
                "<h2>一段观察</h2>"
                "<p>这是今天写下的<strong>第一段</strong>内容。</p>"
                "<blockquote>想法需要被记录。</blockquote>"
                "<script>alert('blocked')</script>"
            )
            status, result, _ = client.json(
                "/api/notes",
                "POST",
                {"title": "测试笔记", "contentHtml": rich, "tag": "记录", "color": "yellow"},
            )
            assert status == 201
            note_id = result["note"]["id"]
            assert "<script" not in result["note"]["content_html"]
            assert "<strong>第一段</strong>" in result["note"]["content_html"]

            status, result, _ = client.json(
                "/api/notes/{}".format(note_id),
                "PATCH",
                {
                    "title": "测试笔记：已保存",
                    "contentHtml": rich + "<p>补充内容。</p>",
                    "tag": "记录",
                    "color": "blue",
                    "isPinned": True,
                },
            )
            assert status == 200 and result["note"]["is_pinned"] == 1

            status, result, _ = client.upload(
                "/api/notes/{}/files".format(note_id),
                "参考资料.txt",
                "private attachment".encode("utf-8"),
                "text/plain",
            )
            assert status == 201
            attachment_id = result["file"]["id"]

            png = base64.b64decode(
                "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAusB9Y9ZQmcAAAAASUVORK5CYII="
            )
            status, result, _ = client.upload(
                "/api/notes/{}/files".format(note_id), "图片.png", png, "image/png"
            )
            assert status == 201 and result["file"]["is_image"] is True
            image_id = result["file"]["id"]

            status, body, headers = client.request(
                "/api/files/{}/preview".format(image_id)
            )
            assert status == 200 and body.startswith(b"\x89PNG")

            status, book, _ = client.json("/api/notes?pinned=1")
            assert status == 200 and book["notes"][0]["file_count"] == 2

            expected = {
                "docx": b"PK",
                "md": b"# ",
                "txt": "测试笔记：已保存".encode("utf-8"),
                "html": b"<!doctype html>",
            }
            if os.environ.get("YEYU_TEST_SKIP_PDF") != "1":
                expected["pdf"] = b"%PDF"
            for kind, prefix in expected.items():
                status, body, headers = client.request(
                    "/api/notes/{}/export?format={}".format(note_id, kind)
                )
                assert status == 200, (kind, status, body)
                assert body.startswith(prefix), (kind, body[:30])
                assert "attachment" in headers.get("Content-Disposition", "")
            docx_status, docx_body, _ = client.request(
                "/api/notes/{}/export?format=docx".format(note_id)
            )
            with zipfile.ZipFile(io.BytesIO(docx_body)) as archive:
                assert "word/document.xml" in archive.namelist()

            status, files, _ = client.json("/api/files")
            assert status == 200 and files["total"] == 2

            status, body, _ = client.request(
                "/api/files/{}/download".format(attachment_id)
            )
            assert status == 200 and b"private attachment" in body

            status, result, _ = client.json(
                "/api/notes/{}".format(note_id), "DELETE"
            )
            assert status == 200
            status, files, _ = client.json("/api/files")
            assert status == 200 and files["total"] == 2
            assert all(item["note_id"] is None for item in files["files"])

            status, result, _ = client.json(
                "/api/login",
                "POST",
                {"email": "owner@example.com", "password": "private-notes-2026"},
            )
            assert status == 200
            print("PASS: setup, note save, HTML sanitizing, uploads, images, five exports, retention")
        finally:
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
            errors = process.stderr.read().decode("utf-8", errors="replace")
            if errors.strip():
                print(errors, file=sys.stderr)


if __name__ == "__main__":
    main()
