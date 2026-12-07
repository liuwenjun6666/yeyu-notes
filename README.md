# 页屿笔记 / Yeyu Notes

一个独立运行的私人笔记网站，不依赖第一个文献管理网站，也不与其共享数据库、账号或文件。

![页屿笔记界面](notes-preview.png)

> 写作、整理资料，再把一页笔记导出成可以带走的文档。

## 启动

双击 `start.bat`，或在当前目录运行：

```powershell
py server.py
```

浏览器地址：

```text
http://127.0.0.1:8790
```

第一次打开时，网站会要求创建你自己的主人账号。这个账号只在当前笔记空间中有效。

> 本仓库只包含源代码、测试和预览图。日常笔记、账号和上传文件保存在本地 `data/` 目录，并被 `.gitignore` 排除，不会上传到 GitHub。

## 功能

- 在网页中直接书写和编辑笔记，支持标题、粗体、斜体、列表、引用和代码块。
- 编辑后自动保存，也可按 `Ctrl+S` 手动保存。
- 上传 Word、PDF、PowerPoint、Excel、TXT、Markdown、图片、ZIP 等文件。
- 图片可以直接在网页中预览。
- 文件既可作为笔记附件，也可在独立的“文件”页面中管理。
- 笔记可按标签筛选、收藏置顶、搜索和删除。
- 删除笔记时附件不会一起消失，而是保留在独立文件库中。
- 支持导出为 DOCX、PDF、Markdown、TXT 和 HTML。
- 支持桌面和手机浏览器。

## 导出说明

Word、Markdown、TXT 和 HTML 由网站直接生成。PDF 使用本机 Microsoft Edge 或 Google Chrome 的打印引擎生成，因此中文排版可以正常保留。

如果 Edge 或 Chrome 安装在非默认位置，可以设置：

```powershell
$env:YEYU_BROWSER = "浏览器可执行文件的完整路径"
py server.py
```

## 数据与备份

所有数据都在 `notes-site/data` 内：

```text
data/yeyu.db
data/files/
```

备份时完整复制 `data` 文件夹即可。

## 可选设置

```powershell
$env:YEYU_PORT = "8790"
$env:YEYU_HOST = "127.0.0.1"
$env:YEYU_MAX_UPLOAD_MB = "150"
py server.py
```

默认只允许本机访问。如果要在局域网中打开，可把 `YEYU_HOST` 设置为 `0.0.0.0`，并配置 Windows 防火墙。部署到公网时应使用 HTTPS 反向代理。

## 测试

```powershell
py tests/smoke_test.py
```

测试使用临时目录，覆盖首次初始化、笔记保存、富文本清理、附件和图片上传、DOCX/PDF/Markdown/TXT/HTML 导出及附件保留。

项目的 GitHub Actions 会自动运行不依赖浏览器 PDF 引擎的 CI 测试。本地完整测试仍会验证真实 PDF 文件。

## 本次对话成果

需求、设计取舍、实现方式和验证记录整理在 [docs/CONVERSATION.md](docs/CONVERSATION.md)。

## License

MIT License。你可以在保留许可证声明的前提下使用、修改和分发本项目。
