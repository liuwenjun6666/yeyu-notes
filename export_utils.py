"""Convert rich note content into portable document formats."""

from __future__ import annotations

import html
import io
import os
import re
import shutil
import subprocess
import tempfile
import urllib.parse
import xml.sax.saxutils as saxutils
import zipfile
from html.parser import HTMLParser
from pathlib import Path
from typing import List, Tuple


BLOCK_TAGS = {
    "p": "paragraph",
    "div": "paragraph",
    "h1": "title",
    "h2": "section",
    "h3": "subheading",
    "li": "bullet",
    "blockquote": "quote",
    "pre": "code",
}
SAFE_TAGS = {
    "p", "div", "br", "strong", "b", "em", "i", "u", "s", "h1",
    "h2", "h3", "ul", "ol", "li", "blockquote", "pre", "code", "hr",
}
SKIP_TAGS = {
    "script", "style", "iframe", "object", "embed", "form", "input",
    "textarea", "button", "img", "video", "audio",
}


class CleanHTML(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.output: List[str] = []
        self.skip_depth = 0

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, str]]) -> None:
        tag = tag.lower()
        if tag in SKIP_TAGS:
            self.skip_depth += 1
            return
        if self.skip_depth or tag not in SAFE_TAGS:
            return
        tag = {"b": "strong", "i": "em"}.get(tag, tag)
        self.output.append("<{}>".format(tag))

    def handle_startendtag(self, tag: str, attrs: List[Tuple[str, str]]) -> None:
        if not self.skip_depth and tag.lower() in {"br", "hr"}:
            self.output.append("<{}>".format(tag.lower()))

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag in SKIP_TAGS:
            self.skip_depth = max(0, self.skip_depth - 1)
            return
        if self.skip_depth or tag not in SAFE_TAGS or tag in {"br", "hr"}:
            return
        tag = {"b": "strong", "i": "em"}.get(tag, tag)
        self.output.append("</{}>".format(tag))

    def handle_data(self, data: str) -> None:
        if not self.skip_depth:
            self.output.append(html.escape(data))


def clean_html(value: str, limit: int = 2_000_000) -> str:
    parser = CleanHTML()
    parser.feed(str(value or "")[:limit])
    parser.close()
    return "".join(parser.output)


class Blocks(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.result: List[Tuple[str, str]] = []
        self.text: List[str] = []
        self.kind = "paragraph"
        self.skip_depth = 0

    def flush(self) -> None:
        value = re.sub(r"[ \t]+", " ", "".join(self.text))
        value = re.sub(r" *\n *", "\n", value).strip()
        if value:
            self.result.append((self.kind, value))
        self.text = []
        self.kind = "paragraph"

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, str]]) -> None:
        tag = tag.lower()
        if tag in SKIP_TAGS:
            self.skip_depth += 1
            return
        if self.skip_depth:
            return
        if tag == "br":
            self.text.append("\n")
        elif tag in BLOCK_TAGS:
            if self.text:
                self.flush()
            self.kind = BLOCK_TAGS[tag]

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag in SKIP_TAGS:
            self.skip_depth = max(0, self.skip_depth - 1)
            return
        if not self.skip_depth and tag in BLOCK_TAGS:
            self.flush()

    def handle_data(self, data: str) -> None:
        if not self.skip_depth:
            self.text.append(data)

    def close(self) -> None:
        super().close()
        self.flush()


def blocks(content: str) -> List[Tuple[str, str]]:
    parser = Blocks()
    parser.feed(content or "")
    parser.close()
    return parser.result or [("paragraph", "")]


def note_markdown(note: dict, files: List[dict]) -> str:
    title = note.get("title") or "未命名笔记"
    lines = ["# " + title, ""]
    metadata = []
    if note.get("tag"):
        metadata.append("标签：" + str(note["tag"]))
    if note.get("updated_at"):
        metadata.append("更新时间：" + str(note["updated_at"]))
    if metadata:
        lines.extend(["> " + " · ".join(metadata), ""])
    for kind, text in blocks(note.get("content_html", "")):
        if kind == "title":
            lines.append("## " + text)
        elif kind == "section":
            lines.append("### " + text)
        elif kind == "subheading":
            lines.append("#### " + text)
        elif kind == "bullet":
            lines.append("- " + text)
        elif kind == "quote":
            lines.append("> " + text.replace("\n", "\n> "))
        elif kind == "code":
            lines.extend(["```", text, "```"])
        else:
            lines.append(text)
        lines.append("")
    if files:
        lines.extend(["## 附件", ""])
        lines.extend("- {} ({})".format(item["original_name"], pretty_size(item["size"])) for item in files)
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def note_text(note: dict, files: List[dict]) -> str:
    lines = [note.get("title") or "未命名笔记", "=" * 24, ""]
    if note.get("tag"):
        lines.append("标签：" + str(note["tag"]))
    if note.get("updated_at"):
        lines.append("更新时间：" + str(note["updated_at"]))
    lines.append("")
    for _, text in blocks(note.get("content_html", "")):
        lines.extend([text, ""])
    if files:
        lines.append("附件")
        lines.extend("- {} ({})".format(item["original_name"], pretty_size(item["size"])) for item in files)
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def note_html(note: dict, files: List[dict]) -> str:
    title = html.escape(note.get("title") or "未命名笔记")
    tag = html.escape(note.get("tag") or "笔记")
    updated = html.escape(str(note.get("updated_at") or ""))
    content = clean_html(note.get("content_html", ""))
    file_section = ""
    if files:
        file_section = """
        <section class="files">
          <h2>附件</h2>
          <ul>{}</ul>
        </section>""".format(
            "".join(
                "<li>{} <small>{}</small></li>".format(
                    html.escape(item["original_name"]),
                    html.escape(pretty_size(item["size"])),
                )
                for item in files
            )
        )
    return """<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<title>{title}</title>
<style>
@page {{ size: A4; margin: 20mm 19mm; }}
* {{ box-sizing: border-box; }}
body {{
  margin: 0; color: #152136; background: #fff;
  font: 11.5pt/1.85 "Microsoft YaHei", "PingFang SC", "Segoe UI", sans-serif;
}}
main {{ max-width: 760px; margin: 0 auto; }}
header {{ margin-bottom: 28px; padding-bottom: 20px; border-bottom: 1px solid #d8dce3; }}
.kicker {{ margin: 0 0 9px; color: #ff6b4a; font-size: 8pt; font-weight: 700; letter-spacing: .17em; }}
h1 {{ margin: 0 0 10px; color: #122138; font-family: Georgia, "Songti SC", serif; font-size: 27pt; line-height: 1.25; font-weight: 500; }}
h2 {{ margin: 1.4em 0 .55em; font-family: Georgia, "Songti SC", serif; font-size: 18pt; }}
h3 {{ margin: 1.2em 0 .45em; font-size: 14pt; }}
p {{ margin: 0 0 1em; white-space: pre-wrap; }}
.meta {{ margin: 0; color: #7c8491; font-size: 8.5pt; }}
blockquote {{ margin: 18px 0; padding: 8px 0 8px 16px; border-left: 3px solid #ffcf5c; color: #556070; }}
pre {{ padding: 14px; border-radius: 7px; background: #f3f5f8; white-space: pre-wrap; font-family: Consolas, monospace; }}
code {{ padding: 2px 5px; border-radius: 3px; background: #f0f2f5; }}
.files {{ margin-top: 34px; padding-top: 17px; border-top: 1px solid #d8dce3; }}
.files h2 {{ font-size: 14pt; }}
li {{ margin: 6px 0; }}
small {{ color: #8a919c; }}
</style>
</head>
<body>
<main>
  <header>
    <p class="kicker">YEYU NOTE / 页屿笔记</p>
    <h1>{title}</h1>
    <p class="meta">{tag} · 更新于 {updated}</p>
  </header>
  <article>{content}</article>
  {files}
</main>
</body>
</html>""".format(title=title, tag=tag, updated=updated, content=content, files=file_section)


def note_docx(note: dict, files: List[dict]) -> bytes:
    paragraphs = [paragraph(note.get("title") or "未命名笔记", "Title")]
    metadata = []
    if note.get("tag"):
        metadata.append("标签：" + str(note["tag"]))
    if note.get("updated_at"):
        metadata.append("更新时间：" + str(note["updated_at"]))
    if metadata:
        paragraphs.append(paragraph(" · ".join(metadata), "Meta"))
    for kind, text in blocks(note.get("content_html", "")):
        style = {
            "title": "Heading1",
            "section": "Heading2",
            "subheading": "Heading3",
            "bullet": "List",
            "quote": "Quote",
            "code": "Code",
        }.get(kind, "")
        paragraphs.append(paragraph(("• " if kind == "bullet" else "") + text, style))
    if files:
        paragraphs.append(paragraph("附件", "Heading1"))
        for item in files:
            paragraphs.append(
                paragraph(
                    "{} ({})".format(item["original_name"], pretty_size(item["size"])),
                    "List",
                )
            )

    document = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
<w:body>{}</w:body>
</w:document>""".format(
        "".join(paragraphs)
        + '<w:sectPr><w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="1440" w:right="1440" w:bottom="1440" w:left="1440"/></w:sectPr>'
    )
    styles = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:styles xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
<w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="Aptos" w:eastAsia="Microsoft YaHei" w:hAnsi="Aptos"/><w:sz w:val="23"/><w:color w:val="152136"/></w:rPr></w:rPrDefault><w:pPrDefault><w:pPr><w:spacing w:after="160" w:line="350" w:lineRule="auto"/></w:pPr></w:pPrDefault></w:docDefaults>
<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/></w:style>
<w:style w:type="paragraph" w:styleId="Title"><w:name w:val="Title"/><w:basedOn w:val="Normal"/><w:pPr><w:spacing w:after="240"/></w:pPr><w:rPr><w:rFonts w:eastAsia="SimSun"/><w:b/><w:sz w:val="44"/></w:rPr></w:style>
<w:style w:type="paragraph" w:styleId="Meta"><w:name w:val="Meta"/><w:basedOn w:val="Normal"/><w:rPr><w:color w:val="788291"/><w:sz w:val="18"/></w:rPr></w:style>
<w:style w:type="paragraph" w:styleId="Heading1"><w:name w:val="heading 1"/><w:basedOn w:val="Normal"/><w:pPr><w:spacing w:before="260" w:after="120"/></w:pPr><w:rPr><w:b/><w:sz w:val="32"/></w:rPr></w:style>
<w:style w:type="paragraph" w:styleId="Heading2"><w:name w:val="heading 2"/><w:basedOn w:val="Normal"/><w:rPr><w:b/><w:sz w:val="27"/></w:rPr></w:style>
<w:style w:type="paragraph" w:styleId="Heading3"><w:name w:val="heading 3"/><w:basedOn w:val="Normal"/><w:rPr><w:b/><w:sz w:val="24"/></w:rPr></w:style>
<w:style w:type="paragraph" w:styleId="List"><w:name w:val="List"/><w:basedOn w:val="Normal"/><w:pPr><w:ind w:left="420"/></w:pPr></w:style>
<w:style w:type="paragraph" w:styleId="Quote"><w:name w:val="Quote"/><w:basedOn w:val="Normal"/><w:pPr><w:ind w:left="420"/></w:pPr><w:rPr><w:i/><w:color w:val="566273"/></w:rPr></w:style>
<w:style w:type="paragraph" w:styleId="Code"><w:name w:val="Code"/><w:basedOn w:val="Normal"/><w:rPr><w:rFonts w:ascii="Consolas" w:hAnsi="Consolas"/><w:sz w:val="20"/></w:rPr></w:style>
</w:styles>"""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as package:
        package.writestr(
            "[Content_Types].xml",
            """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
<Default Extension="xml" ContentType="application/xml"/>
<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>
</Types>""",
        )
        package.writestr(
            "_rels/.rels",
            """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>
</Relationships>""",
        )
        package.writestr(
            "word/_rels/document.xml.rels",
            """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>
</Relationships>""",
        )
        package.writestr("word/document.xml", document)
        package.writestr("word/styles.xml", styles)
    return buffer.getvalue()


def paragraph(text: str, style: str = "") -> str:
    style_xml = '<w:pPr><w:pStyle w:val="{}"/></w:pPr>'.format(style) if style else ""
    runs = []
    for index, line in enumerate(str(text).split("\n")):
        if index:
            runs.append("<w:r><w:br/></w:r>")
        runs.append(
            '<w:r><w:t xml:space="preserve">{}</w:t></w:r>'.format(
                saxutils.escape(line)
            )
        )
    return "<w:p>{}{}</w:p>".format(style_xml, "".join(runs))


def pretty_size(size: int) -> str:
    value = float(size or 0)
    units = ("B", "KB", "MB", "GB")
    for unit in units:
        if value < 1024 or unit == "GB":
            return "{:.0f} {}".format(value, unit) if unit == "B" else "{:.1f} {}".format(value, unit)
        value /= 1024
    return str(size)


def find_browser() -> str:
    candidates = [
        os.environ.get("YEYU_BROWSER", ""),
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    ]
    for path in candidates:
        if path and Path(path).is_file():
            return path
    for command in ("msedge", "google-chrome", "chromium", "chrome"):
        path = shutil.which(command)
        if path:
            return path
    return ""


def note_pdf(note: dict, files: List[dict], output: Path) -> None:
    browser = find_browser()
    if not browser:
        raise RuntimeError("没有找到 Edge 或 Chrome，无法生成 PDF")
    temp_html = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", suffix=".html", delete=False
        ) as temp:
            temp.write(note_html(note, files))
            temp_html = Path(temp.name)
        command = [
            browser,
            "--headless=new",
            "--disable-gpu",
            "--no-first-run",
            "--no-default-browser-check",
            "--no-pdf-header-footer",
            "--print-to-pdf={}".format(output.resolve()),
            temp_html.resolve().as_uri(),
        ]
        result = subprocess.run(
            command,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            timeout=45,
            check=False,
        )
        if result.returncode != 0 or not output.is_file() or output.stat().st_size == 0:
            detail = result.stderr.decode("utf-8", errors="replace")[-400:]
            raise RuntimeError("PDF 生成失败：" + (detail or "浏览器未输出文件"))
    finally:
        if temp_html and temp_html.exists():
            temp_html.unlink()
