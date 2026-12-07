"""Create a temporary preview account and sample note."""

import http.cookiejar
import json
import sys
import urllib.request


base = sys.argv[1]
jar = http.cookiejar.CookieJar()
opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))


def post(path, payload):
    request = urllib.request.Request(
        base + path,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with opener.open(request, timeout=20) as response:
        return json.loads(response.read().decode("utf-8"))


post(
    "/api/setup",
    {
        "name": "预览用户",
        "email": "preview@example.com",
        "password": "preview-password",
    },
)
post(
    "/api/notes",
    {
        "title": "把注意力留给自己",
        "tag": "今日记录",
        "color": "yellow",
        "contentHtml": (
            "<h2>今天值得记住的事</h2>"
            "<p>早晨读到一句话：<strong>真正的专注，不是把所有事情都做完，"
            "而是选择最重要的一件。</strong></p>"
            "<blockquote>给想法留一点空白，它才有机会长大。</blockquote>"
            "<h2>接下来的行动</h2>"
            "<ul><li>整理本周的阅读摘录</li><li>把访谈录音转录成文字</li>"
            "<li>为下周的汇报做一页提纲</li></ul>"
        ),
    },
)
