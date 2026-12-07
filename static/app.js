(() => {
  "use strict";

  const state = {
    user: null,
    view: "notes",
    notes: [],
    tags: [],
    totals: { notes: 0, files: 0, pinned: 0 },
    currentNote: null,
    noteSearch: "",
    noteTag: "",
    fileKind: "",
    files: [],
    dirty: false,
    saving: false,
    pendingSave: false,
    saveTimer: null,
    searchTimer: null,
    uploadContext: null,
  };

  const elements = {};
  const icons = {
    plus: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9"><path d="M12 5v14M5 12h14"/></svg>`,
    search: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><circle cx="11" cy="11" r="7"/><path d="m20 20-4-4"/></svg>`,
    save: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><path d="M5 3h12l2 2v16H5V3Z"/><path d="M8 3v6h8V3M8 17h8"/></svg>`,
    download: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M12 3v12M7 10l5 5 5-5M5 21h14"/></svg>`,
    upload: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M12 16V4M7 9l5-5 5 5M5 20h14"/></svg>`,
    trash: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><path d="M4 7h16M9 7V4h6v3M7 7l1 14h8l1-14M10 11v6M14 11v6"/></svg>`,
    close: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="m6 6 12 12M18 6 6 18"/></svg>`,
    pin: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><path d="m9 3 6 0-1 6 4 4H6l4-4-1-6ZM12 13v8"/></svg>`,
    file: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><path d="M6 3h9l4 4v14H6V3Z"/><path d="M15 3v5h4"/></svg>`,
    image: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><rect x="3" y="4" width="18" height="16" rx="2"/><circle cx="8.5" cy="9" r="1.5"/><path d="m4 17 5-5 4 4 2-2 5 4"/></svg>`,
    folder: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><path d="M3 7h7l2 2h9v10H3V7Z"/><path d="M3 11h18"/></svg>`,
    bold: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M7 4h6a4 4 0 0 1 0 8H7V4ZM7 12h7a4 4 0 0 1 0 8H7v-8Z"/></svg>`,
    italic: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M10 4h8M6 20h8M14 4 10 20"/></svg>`,
    underline: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M7 4v7a5 5 0 0 0 10 0V4M5 21h14"/></svg>`,
    list: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><path d="M9 6h11M9 12h11M9 18h11"/><circle cx="4.5" cy="6" r="1" fill="currentColor"/><circle cx="4.5" cy="12" r="1" fill="currentColor"/><circle cx="4.5" cy="18" r="1" fill="currentColor"/></svg>`,
    ordered: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6"><path d="M10 6h10M10 12h10M10 18h10M4 5h2v4M4 13h2l-2 3h2"/></svg>`,
    quote: `<svg viewBox="0 0 24 24" fill="currentColor"><path d="M5 11h5v8H3v-5c0-5 2-7 6-8v3c-2 .5-3 1.4-4 2Zm11 0h5v8h-7v-5c0-5 2-7 6-8v3c-2 .5-3 1.4-4 2Z"/></svg>`,
    undo: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><path d="m9 7-5 5 5 5M4 12h9a6 6 0 0 1 6 6"/></svg>`,
    redo: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><path d="m15 7 5 5-5 5M20 12h-9a6 6 0 0 0-6 6"/></svg>`,
    external: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><path d="M14 4h6v6M20 4l-9 9M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5"/></svg>`,
    trashSmall: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><path d="M5 7h14M9 7V4h6v3M7 7l1 13h8l1-13"/></svg>`,
    check: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="m5 12 4 4L19 6"/></svg>`,
    alert: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><path d="M12 3 2.8 20h18.4L12 3Z"/><path d="M12 9v4M12 17h.01"/></svg>`,
    spark: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><path d="m12 3 1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8L12 3ZM19 16l.8 2.2L22 19l-2.2.8L19 22l-.8-2.2L16 19l2.2-.8L19 16Z"/></svg>`,
  };

  function escapeHtml(value) {
    return String(value == null ? "" : value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#039;");
  }

  function formatBytes(bytes) {
    let value = Number(bytes) || 0;
    if (value < 1024) return `${value} B`;
    if (value < 1024 * 1024) return `${(value / 1024).toFixed(1)} KB`;
    if (value < 1024 * 1024 * 1024) return `${(value / 1024 / 1024).toFixed(1)} MB`;
    value /= 1024 * 1024 * 1024;
    return `${value.toFixed(1)} GB`;
  }

  function formatDate(value, withTime = false) {
    if (!value) return "—";
    const date = new Date(value);
    if (Number.isNaN(date.getTime())) return "—";
    return new Intl.DateTimeFormat("zh-CN", {
      year: "numeric",
      month: "2-digit",
      day: "2-digit",
      ...(withTime ? { hour: "2-digit", minute: "2-digit" } : {}),
    }).format(date);
  }

  function relative(value) {
    if (!value) return "";
    const delta = Date.now() - new Date(value).getTime();
    const day = 86400000;
    if (delta < 60000) return "刚刚";
    if (delta < 3600000) return `${Math.floor(delta / 60000)} 分钟前`;
    if (delta < day) return `${Math.floor(delta / 3600000)} 小时前`;
    if (delta < day * 7) return `${Math.floor(delta / day)} 天前`;
    return new Intl.DateTimeFormat("zh-CN", { month: "short", day: "numeric" }).format(new Date(value));
  }

  function fileExt(name) {
    return "." + String(name || "file").split(".").pop().toLowerCase();
  }

  function fileLabel(ext) {
    return String(ext || "file").replace(".", "").toUpperCase();
  }

  function attachmentIcon(file) {
    const ext = String(file.extension || "").replace(".", "").toLowerCase();
    if (file.is_image && file.preview_url) {
      return `<span class="attachment-thumb ${escapeHtml(ext)}"><img src="${escapeHtml(file.preview_url)}" alt=""></span>`;
    }
    return `<span class="attachment-thumb ${escapeHtml(ext)}">${escapeHtml(fileLabel(file.extension))}</span>`;
  }

  async function api(url, options = {}) {
    const request = { credentials: "same-origin", ...options };
    request.headers = { Accept: "application/json", ...(options.headers || {}) };
    if (options.json !== undefined) {
      request.headers["Content-Type"] = "application/json";
      request.body = JSON.stringify(options.json);
      delete request.json;
    }
    const response = await fetch(url, request);
    const type = response.headers.get("content-type") || "";
    const payload = type.includes("application/json")
      ? await response.json()
      : { error: await response.text() };
    if (!response.ok) {
      const error = new Error(payload.error || "请求失败");
      error.status = response.status;
      error.code = payload.code;
      if (response.status === 401 && state.user) {
        state.user = null;
        showAuth("login");
        toast("登录已失效，请重新登录", "error");
      }
      throw error;
    }
    return payload;
  }

  function toast(message, type = "success") {
    const item = document.createElement("div");
    item.className = `toast ${type === "error" ? "error" : ""}`;
    item.innerHTML = `${type === "error" ? icons.alert : icons.check}<span>${escapeHtml(message)}</span>`;
    elements.toastRoot.appendChild(item);
    window.setTimeout(() => {
      item.style.opacity = "0";
      item.style.transform = "translateY(7px)";
      item.style.transition = "all .2s ease";
      window.setTimeout(() => item.remove(), 220);
    }, 3400);
  }

  function setButtonBusy(button, busy, label = "处理中") {
    if (!button) return;
    if (busy) {
      button.dataset.original = button.innerHTML;
      button.disabled = true;
      button.innerHTML = `<span class="spinner" style="width:14px;height:14px;border-width:1.5px"></span><span>${escapeHtml(label)}</span>`;
    } else {
      button.disabled = false;
      if (button.dataset.original) {
        button.innerHTML = button.dataset.original;
        delete button.dataset.original;
      }
    }
  }

  function newNoteObject() {
    return {
      id: null,
      title: "未命名笔记",
      content_html: "",
      tag: "",
      color: "blue",
      is_pinned: 0,
      files: [],
      created_at: new Date().toISOString(),
      updated_at: new Date().toISOString(),
    };
  }

  function cache() {
    elements.authScene = document.getElementById("auth-scene");
    elements.app = document.getElementById("app");
    elements.authLoader = document.getElementById("auth-loader");
    elements.setupForm = document.getElementById("setup-form");
    elements.loginForm = document.getElementById("login-form");
    elements.viewRoot = document.getElementById("view-root");
    elements.pageTitle = document.getElementById("page-title");
    elements.pageKicker = document.getElementById("page-kicker");
    elements.globalSearch = document.getElementById("global-search");
    elements.newNote = document.getElementById("new-note-button");
    elements.headerUpload = document.getElementById("header-upload");
    elements.hiddenUpload = document.getElementById("hidden-upload");
    elements.modalRoot = document.getElementById("modal-root");
    elements.toastRoot = document.getElementById("toast-root");
    elements.screenLoader = document.getElementById("screen-loader");
  }

  async function boot() {
    cache();
    bindGlobalEvents();
    try {
      const status = await api("/api/setup-status");
      if (status.needsSetup) {
        showAuth("setup");
        return;
      }
      try {
        const result = await api("/api/me");
        enterApp(result.user);
      } catch (error) {
        if (error.status !== 401) toast(error.message, "error");
        showAuth("login");
      }
    } catch (error) {
      showAuth("login");
      const target = document.getElementById("login-error");
      if (target) target.textContent = error.message;
    }
  }

  function showAuth(mode) {
    state.user = null;
    elements.app.classList.add("hidden");
    elements.authScene.classList.remove("hidden");
    elements.authLoader.classList.add("hidden");
    elements.setupForm.classList.toggle("hidden", mode !== "setup");
    elements.loginForm.classList.toggle("hidden", mode !== "login");
  }

  function enterApp(user) {
    state.user = user;
    elements.authScene.classList.add("hidden");
    elements.app.classList.remove("hidden");
    navigate("notes");
  }

  function bindGlobalEvents() {
    elements.setupForm.addEventListener("submit", submitSetup);
    elements.loginForm.addEventListener("submit", submitLogin);
    document.querySelectorAll("[data-view]").forEach((button) => {
      button.addEventListener("click", (event) => {
        event.preventDefault();
        navigate(button.dataset.view);
      });
    });
    document.getElementById("logout-button").addEventListener("click", logout);
    document.getElementById("account-button").addEventListener("click", openAccountModal);
    elements.newNote.addEventListener("click", createNote);
    elements.headerUpload.addEventListener("click", () => openFilePicker("library"));
    elements.hiddenUpload.addEventListener("change", () => {
      if (elements.hiddenUpload.files.length) {
        uploadSelectedFile(elements.hiddenUpload.files[0]);
      }
    });
    elements.viewRoot.addEventListener("click", handleViewClick);
    elements.viewRoot.addEventListener("input", handleViewInput);
    elements.viewRoot.addEventListener("change", handleViewChange);
    elements.viewRoot.addEventListener("paste", handleEditorPaste);
    elements.viewRoot.addEventListener("dragover", handleEditorDragOver);
    elements.viewRoot.addEventListener("dragleave", handleEditorDragLeave);
    elements.viewRoot.addEventListener("drop", handleEditorDrop);
    elements.modalRoot.addEventListener("click", handleModalClick);
    elements.globalSearch.addEventListener("input", handleGlobalSearch);
    document.addEventListener("keydown", handleKeyboard);
  }

  async function submitSetup(event) {
    event.preventDefault();
    const form = event.currentTarget;
    const button = form.querySelector('button[type="submit"]');
    const errorNode = document.getElementById("setup-error");
    const data = new FormData(form);
    errorNode.textContent = "";
    setButtonBusy(button, true, "正在创建");
    try {
      const result = await api("/api/setup", {
        method: "POST",
        json: {
          name: data.get("name"),
          email: data.get("email"),
          password: data.get("password"),
        },
      });
      form.reset();
      enterApp(result.user);
      toast("私人笔记空间已经创建");
    } catch (error) {
      errorNode.textContent = error.message;
    } finally {
      setButtonBusy(button, false);
    }
  }

  async function submitLogin(event) {
    event.preventDefault();
    const form = event.currentTarget;
    const button = form.querySelector('button[type="submit"]');
    const errorNode = document.getElementById("login-error");
    const data = new FormData(form);
    errorNode.textContent = "";
    setButtonBusy(button, true, "正在登录");
    try {
      const result = await api("/api/login", {
        method: "POST",
        json: { email: data.get("email"), password: data.get("password") },
      });
      form.reset();
      enterApp(result.user);
    } catch (error) {
      errorNode.textContent = error.message;
    } finally {
      setButtonBusy(button, false);
    }
  }

  async function logout() {
    if (state.dirty) await saveCurrentNote(true);
    try {
      await api("/api/logout", { method: "POST", json: {} });
    } catch (_) {
      // Return to the login screen even if the connection was interrupted.
    }
    state.currentNote = null;
    state.notes = [];
    showAuth("login");
    toast("已安全退出");
  }

  async function navigate(view) {
    if (!["notes", "files", "favorites"].includes(view)) view = "notes";
    if (state.view === "notes" && state.dirty) {
      const saved = await saveCurrentNote(true);
      if (!saved) return;
    }
    state.view = view;
    document.querySelectorAll(".rail-button[data-view]").forEach((button) => {
      button.classList.toggle("active", button.dataset.view === view);
    });
    const titles = {
      notes: ["YOUR NOTEBOOK", "我的笔记"],
      files: ["EVERYTHING IN ONE PLACE", "文件库"],
      favorites: ["KEEP THE GOOD ONES CLOSE", "收藏笔记"],
    };
    elements.pageKicker.textContent = titles[view][0];
    elements.pageTitle.textContent = titles[view][1];
    elements.newNote.classList.toggle("hidden", view === "files");
    elements.headerUpload.classList.toggle("hidden", view === "notes");
    elements.viewRoot.innerHTML = `<div class="notes-empty" style="min-height:60vh"><span class="spinner"></span><p>正在整理</p></div>`;
    try {
      if (view === "files") await loadFiles();
      else await loadNotes();
    } catch (error) {
      renderError(error);
    }
  }

  function renderError(error) {
    if (error.status === 401) return;
    elements.viewRoot.innerHTML = `
      <div class="empty-library view-enter">
        <span class="empty-orb">${icons.alert}</span>
        <h3>页面没有打开</h3>
        <p>${escapeHtml(error.message || "请稍后再试")}</p>
        <button class="secondary-button" type="button" data-retry-view>重新加载</button>
      </div>`;
    elements.viewRoot.querySelector("[data-retry-view]")?.addEventListener("click", () => navigate(state.view));
  }

  // ---------- Notes ----------

  async function loadNotes() {
    const params = new URLSearchParams();
    if (state.noteSearch) params.set("search", state.noteSearch);
    if (state.noteTag) params.set("tag", state.noteTag);
    if (state.view === "favorites") params.set("pinned", "1");
    const data = await api(`/api/notes?${params.toString()}`);
    state.notes = data.notes;
    state.tags = data.tags;
    state.totals = data.totals;
    if (state.currentNote) {
      const summary = state.notes.find((note) => note.id === state.currentNote.id);
      if (!summary) state.currentNote = null;
    }
    if (!state.currentNote && state.notes.length) {
      const result = await api(`/api/notes/${state.notes[0].id}`);
      state.currentNote = result.note;
    }
    renderNotesWorkspace();
  }

  function noteListHtml() {
    if (!state.notes.length) {
      const filtered = Boolean(state.noteSearch || state.noteTag);
      return `
        <div class="notes-empty">
          <span class="empty-orb">${icons.spark}</span>
          <h3>${filtered ? "没有找到笔记" : (state.view === "favorites" ? "还没有收藏" : "写下第一页")}</h3>
          <p>${filtered ? "换一个关键词或标签试试。" : (state.view === "favorites" ? "将重要笔记置顶后，它们会出现在这里。" : "新建一篇笔记，让想法从这里开始。")}</p>
          ${!filtered && state.view === "notes" ? `<button class="primary-button compact" type="button" data-new-note>${icons.plus} 新建笔记</button>` : ""}
        </div>`;
    }
    return state.notes.map((note) => `
      <button class="note-card ${state.currentNote?.id === note.id ? "active" : ""}" type="button"
        data-note-id="${note.id}" data-color="${escapeHtml(note.color)}">
        <span class="note-card-top">
          <h3>${escapeHtml(note.title || "未命名笔记")}</h3>
          ${note.is_pinned ? `<span class="pin-mark">${icons.pin}</span>` : ""}
        </span>
        <p>${escapeHtml(note.excerpt || "这篇笔记还是空白的。")}</p>
        <span class="note-card-bottom">
          <span>${escapeHtml(note.tag || "无标签")} · ${escapeHtml(relative(note.updated_at))}</span>
          ${note.file_count ? `<span class="file-count">${icons.file}${note.file_count}</span>` : ""}
        </span>
      </button>`).join("");
  }

  function editorPlaceholder() {
    return `
      <div class="editor-placeholder">
        <div class="editor-placeholder-graphic">
          <div class="paper-sheet"><i></i><i></i><i></i><i></i></div>
        </div>
        <h2>${state.view === "favorites" ? "收藏夹还是空的" : "从一个念头开始"}</h2>
        <p>${state.view === "favorites" ? "打开任意笔记并点击顶部的收藏按钮，就能把它留在这里。" : "写下文字，添加图片或资料，再把这一页导出成 Word、PDF 等文档。"}</p>
        ${state.view !== "favorites" ? `<button class="primary-button compact" type="button" data-new-note>${icons.plus} 新建笔记</button>` : ""}
      </div>`;
  }

  function renderNotesWorkspace() {
    const note = state.currentNote;
    const tagOptions = state.tags.map((tag) => `<option value="${escapeHtml(tag)}" ${state.noteTag === tag ? "selected" : ""}>${escapeHtml(tag)}</option>`).join("");
    elements.viewRoot.innerHTML = `
      <div class="notes-layout view-enter">
        <aside class="notes-panel">
          <header class="notes-panel-head">
            <div>
              <h2>${state.view === "favorites" ? "收藏笔记" : "全部笔记"}</h2>
              <span>${state.notes.length} NOTES</span>
            </div>
          </header>
          <div class="notes-filter">
            <label>
              ${icons.search}
              <input type="search" data-note-search value="${escapeHtml(state.noteSearch)}" placeholder="在这组笔记中搜索" autocomplete="off">
            </label>
            <select class="tag-filter" data-tag-filter aria-label="按标签筛选">
              <option value="">标签</option>
              ${tagOptions}
            </select>
          </div>
          <div class="note-cards" id="note-cards">${noteListHtml()}</div>
        </aside>
        <section class="editor-shell" id="editor-shell">
          ${note ? renderEditor(note) : editorPlaceholder()}
        </section>
      </div>`;
  }

  function renderEditor(note) {
    const selectedExport = false;
    return `
      <header class="editor-top">
        <div class="save-state ${state.dirty ? "dirty" : ""}" id="save-state">
          <span class="save-dot"></span>
          <span id="save-state-text">${state.dirty ? "有未保存修改" : "所有修改已保存"}</span>
        </div>
        <div class="editor-actions">
          <button class="ghost-button compact" type="button" data-save-note>${icons.save} 保存</button>
          <button class="icon-button" type="button" data-pin-note title="${note.is_pinned ? "取消收藏" : "收藏笔记"}" style="${note.is_pinned ? "background:var(--yellow-soft);color:var(--coral)" : ""}">${icons.pin}</button>
          <div class="export-wrap">
            <button class="secondary-button compact" type="button" data-export-toggle>${icons.download} 导出</button>
            <div class="export-menu ${selectedExport ? "" : "hidden"}" id="export-menu">
              ${exportItem("docx", "DOCX", "Word 文档", "包含标题与正文")}
              ${exportItem("pdf", "PDF", "PDF 文档", "适合阅读和打印")}
              ${exportItem("md", "MD", "Markdown", "保留段落结构")}
              ${exportItem("txt", "TXT", "纯文本", "兼容所有设备")}
              ${exportItem("html", "HTML", "网页文档", "带基础排版样式")}
            </div>
          </div>
          <button class="icon-button" type="button" data-delete-note title="删除笔记">${icons.trash}</button>
        </div>
      </header>
      <div class="editor-scroll">
        <div class="note-heading">
          <input class="note-title-input" id="note-title" type="text" value="${escapeHtml(note.title)}" maxlength="200" placeholder="给这篇笔记起个名字">
          <div class="note-meta-row">
            <input class="tag-input" id="note-tag" type="text" value="${escapeHtml(note.tag || "")}" maxlength="80" placeholder="添加标签">
            <div class="color-dots">
              ${["blue", "yellow", "coral", "mint", "lilac"].map((color) => `
                <button class="color-dot ${note.color === color ? "active" : ""}" type="button" data-note-color="${color}" data-color="${color}" aria-label="${color}"></button>`).join("")}
            </div>
            <span class="note-date">更新于 ${escapeHtml(formatDate(note.updated_at, true))}</span>
          </div>
        </div>
        <div class="editor-toolbar" aria-label="文字格式">
          <button class="toolbar-button" type="button" data-command="bold" title="粗体">${icons.bold}</button>
          <button class="toolbar-button" type="button" data-command="italic" title="斜体">${icons.italic}</button>
          <button class="toolbar-button" type="button" data-command="underline" title="下划线">${icons.underline}</button>
          <span class="toolbar-divider"></span>
          <select class="toolbar-select" data-block-format aria-label="段落格式">
            <option value="p">正文</option>
            <option value="h2">大标题</option>
            <option value="h3">小标题</option>
            <option value="blockquote">引用</option>
            <option value="pre">代码块</option>
          </select>
          <button class="toolbar-button" type="button" data-command="insertUnorderedList" title="无序列表">${icons.list}</button>
          <button class="toolbar-button" type="button" data-command="insertOrderedList" title="有序列表">${icons.ordered}</button>
          <span class="toolbar-divider"></span>
          <button class="toolbar-button" type="button" data-command="undo" title="撤销">${icons.undo}</button>
          <button class="toolbar-button" type="button" data-command="redo" title="重做">${icons.redo}</button>
        </div>
        <div class="rich-editor" id="rich-editor" contenteditable="true" spellcheck="true" data-placeholder="开始写点什么…">${note.content_html || ""}</div>
        <section class="attachments-section">
          <header class="attachments-head">
            <h3>附件与资料</h3>
            <button class="attachment-add" type="button" data-attach-note>${icons.plus} 添加文件</button>
          </header>
          <div id="attachment-content">${attachmentListHtml(note.files || [])}</div>
        </section>
      </div>`;
  }

  function exportItem(format, tile, title, description) {
    return `
      <button type="button" data-export-format="${format}">
        <span class="format-tile ${format}">${tile}</span>
        <span class="export-copy"><strong>${title}</strong><small>${description}</small></span>
      </button>`;
  }

  function attachmentListHtml(files) {
    if (!files.length) {
      return `<div class="drop-hint" data-drop-zone>${icons.upload}<span style="margin-left:7px">也可以把 Word、PDF、PPT 或图片拖到这里</span></div>`;
    }
    return `<div class="attachment-grid">
      ${files.map((file) => `
        <div class="attachment-item">
          ${attachmentIcon(file)}
          <span class="attachment-copy">
            <strong title="${escapeHtml(file.original_name)}">${escapeHtml(file.original_name)}</strong>
            <small>${escapeHtml(formatBytes(file.size))} · ${escapeHtml(fileLabel(file.extension))}</small>
          </span>
          <span class="attachment-actions">
            <a class="icon-button" href="${escapeHtml(file.download_url)}" title="下载">${icons.download}</a>
            <button class="icon-button" type="button" data-delete-file="${file.id}" data-file-name="${escapeHtml(file.original_name)}" title="删除">${icons.trashSmall}</button>
          </span>
        </div>`).join("")}
    </div>
    <div class="drop-hint" data-drop-zone style="margin-top:7px">${icons.upload}<span style="margin-left:7px">继续拖入更多文件</span></div>`;
  }

  async function createNote() {
    if (state.dirty) {
      const saved = await saveCurrentNote(true);
      if (!saved) return;
    }
    const button = elements.newNote;
    setButtonBusy(button, true, "新建中");
    try {
      const result = await api("/api/notes", {
        method: "POST",
        json: { title: "未命名笔记", contentHtml: "", tag: "", color: "blue" },
      });
      state.currentNote = result.note;
      state.dirty = false;
      state.noteSearch = "";
      state.noteTag = "";
      if (elements.globalSearch) elements.globalSearch.value = "";
      await loadNotes();
      window.setTimeout(() => {
        const title = document.getElementById("note-title");
        title?.focus();
        title?.select();
      }, 60);
    } catch (error) {
      toast(error.message, "error");
    } finally {
      setButtonBusy(button, false);
    }
  }

  async function selectNote(noteId) {
    if (state.currentNote?.id === Number(noteId)) return;
    if (state.dirty) {
      const saved = await saveCurrentNote(true);
      if (!saved) return;
    }
    try {
      const result = await api(`/api/notes/${noteId}`);
      state.currentNote = result.note;
      state.dirty = false;
      renderNotesWorkspace();
    } catch (error) {
      toast(error.message, "error");
    }
  }

  function readEditorState() {
    if (!state.currentNote) return;
    const title = document.getElementById("note-title");
    const editor = document.getElementById("rich-editor");
    const tag = document.getElementById("note-tag");
    if (title) state.currentNote.title = title.value.trim() || "未命名笔记";
    if (editor) state.currentNote.content_html = editor.innerHTML;
    if (tag) state.currentNote.tag = tag.value.trim();
  }

  function markDirty() {
    if (!state.currentNote) return;
    state.dirty = true;
    updateSaveStatus("dirty");
    window.clearTimeout(state.saveTimer);
    state.saveTimer = window.setTimeout(() => saveCurrentNote(true), 1200);
  }

  function updateSaveStatus(mode) {
    const node = document.getElementById("save-state");
    const label = document.getElementById("save-state-text");
    if (!node || !label) return;
    node.className = `save-state ${mode}`;
    label.textContent = {
      dirty: "有未保存修改",
      saving: "正在保存…",
      saved: "所有修改已保存",
      error: "保存失败，请重试",
    }[mode] || "";
  }

  async function saveCurrentNote(silent = false) {
    if (!state.currentNote?.id) return false;
    if (state.saving) {
      state.pendingSave = true;
      return true;
    }
    readEditorState();
    if (!state.dirty && !silent) {
      toast("内容已是最新");
      return true;
    }
    state.saving = true;
    window.clearTimeout(state.saveTimer);
    updateSaveStatus("saving");
    try {
      const result = await api(`/api/notes/${state.currentNote.id}`, {
        method: "PATCH",
        json: {
          title: state.currentNote.title,
          contentHtml: state.currentNote.content_html,
          tag: state.currentNote.tag,
          color: state.currentNote.color,
          isPinned: Boolean(state.currentNote.is_pinned),
        },
      });
      state.currentNote = result.note;
      state.dirty = false;
      updateSavedListSummary(result.note);
      updateSaveStatus("saved");
      const dateLabel = document.querySelector(".note-date");
      if (dateLabel) dateLabel.textContent = `更新于 ${formatDate(result.note.updated_at, true)}`;
      if (!silent) toast("笔记已保存");
      return true;
    } catch (error) {
      updateSaveStatus("error");
      toast(error.message, "error");
      return false;
    } finally {
      state.saving = false;
      if (state.pendingSave) {
        state.pendingSave = false;
        if (state.dirty) window.setTimeout(() => saveCurrentNote(true), 100);
      }
    }
  }

  function updateSavedListSummary(note) {
    const summary = state.notes.find((item) => item.id === note.id);
    if (!summary) return;
    summary.title = note.title;
    summary.tag = note.tag;
    summary.color = note.color;
    summary.is_pinned = note.is_pinned;
    summary.updated_at = note.updated_at;
    summary.file_count = note.files?.length || summary.file_count || 0;
    const html = noteListHtml();
    const cards = document.getElementById("note-cards");
    if (cards) cards.innerHTML = html;
  }

  async function togglePin() {
    if (!state.currentNote) return;
    readEditorState();
    state.currentNote.is_pinned = state.currentNote.is_pinned ? 0 : 1;
    state.dirty = true;
    const saved = await saveCurrentNote(true);
    if (saved) {
      toast(state.currentNote.is_pinned ? "已收藏并置顶" : "已取消收藏");
      if (state.view === "favorites" && !state.currentNote.is_pinned) {
        state.currentNote = null;
        await loadNotes();
      } else {
        renderNotesWorkspace();
      }
    }
  }

  function openDeleteNoteModal() {
    if (!state.currentNote) return;
    const note = state.currentNote;
    openConfirmModal({
      title: "删除这篇笔记？",
      description: `《${note.title || "未命名笔记"}》的文字会被永久删除，已添加的附件会保留在文件库中。`,
      confirmText: "永久删除",
      onConfirm: async () => {
        await api(`/api/notes/${note.id}`, { method: "DELETE" });
        state.currentNote = null;
        state.dirty = false;
        closeModal();
        toast("笔记已删除，附件已保留");
        await loadNotes();
      },
    });
  }

  async function exportNote(format) {
    if (!state.currentNote) return;
    if (state.dirty) {
      const saved = await saveCurrentNote(true);
      if (!saved) return;
    }
    const url = `/api/notes/${state.currentNote.id}/export?format=${encodeURIComponent(format)}`;
    toast(`正在生成 ${format.toUpperCase()} 文件`);
    window.location.href = url;
  }

  // ---------- Files ----------

  async function loadFiles() {
    const params = state.fileKind ? `?kind=${encodeURIComponent(state.fileKind)}` : "";
    const data = await api(`/api/files${params}`);
    state.files = data.files;
    renderFilesView();
  }

  function renderFilesView() {
    elements.viewRoot.innerHTML = `
      <div class="view-enter">
        <div class="library-head">
          <div>
            <p class="overline">DOCUMENTS & IMAGES</p>
            <h2>所有上传的文件</h2>
            <p>文档、演示稿、表格与图片都可以保存在这里；删除笔记不会删除附件。</p>
          </div>
          <div class="file-tabs">
            <button class="file-tab ${!state.fileKind ? "active" : ""}" type="button" data-file-kind="">全部 ${state.files.length}</button>
            <button class="file-tab ${state.fileKind === "image" ? "active" : ""}" type="button" data-file-kind="image">图片</button>
            <button class="file-tab ${state.fileKind === "document" ? "active" : ""}" type="button" data-file-kind="document">文档</button>
          </div>
        </div>
        <div class="file-grid">
          ${state.files.length ? state.files.map(fileCard).join("") : `
            <div class="empty-library">
              <span class="empty-orb">${icons.folder}</span>
              <h3>这里还没有文件</h3>
              <p>上传 Word、PDF、PPT、图片或其他资料。它们也可以随时添加进某篇笔记。</p>
              <button class="primary-button compact" type="button" data-upload-library>${icons.upload} 上传第一个文件</button>
            </div>`}
        </div>
      </div>`;
  }

  function fileCard(file) {
    const ext = String(file.extension || "").replace(".", "");
    const preview = file.is_image && file.preview_url
      ? `<button class="file-preview image" type="button" data-preview-file="${file.id}" style="width:100%;border:0;padding:0;cursor:zoom-in"><img src="${escapeHtml(file.preview_url)}" alt="${escapeHtml(file.original_name)}" loading="lazy"></button>`
      : `<div class="file-preview"><span class="big-file-icon ${escapeHtml(ext)}">${escapeHtml(fileLabel(file.extension))}</span></div>`;
    return `
      <article class="file-card">
        ${preview}
        <div class="file-card-menu">
          <a class="icon-button" href="${escapeHtml(file.download_url)}" title="下载">${icons.download}</a>
          <button class="icon-button" type="button" data-delete-file="${file.id}" data-file-name="${escapeHtml(file.original_name)}" title="删除">${icons.trashSmall}</button>
        </div>
        <div class="file-card-body">
          <strong title="${escapeHtml(file.original_name)}">${escapeHtml(file.original_name)}</strong>
          <p>
            <span>${file.note_title ? `来自《${escapeHtml(file.note_title)}》` : "独立文件"}</span>
            <span>${escapeHtml(formatBytes(file.size))}</span>
          </p>
        </div>
      </article>`;
  }

  function openFilePicker(context, noteId = null) {
    state.uploadContext = { context, noteId };
    elements.hiddenUpload.value = "";
    elements.hiddenUpload.click();
  }

  async function uploadSelectedFile(file) {
    const context = state.uploadContext || { context: "library" };
    if (!file) return;
    if (file.size > 150 * 1024 * 1024) {
      toast("文件不能超过 150 MB", "error");
      return;
    }
    const form = new FormData();
    form.append("file", file, file.name);
    const endpoint = context.context === "note" && context.noteId
      ? `/api/notes/${context.noteId}/files`
      : "/api/files";
    elements.screenLoader.classList.remove("hidden");
    try {
      const result = await api(endpoint, { method: "POST", body: form });
      if (context.context === "note" && state.currentNote?.id === Number(context.noteId)) {
        state.currentNote.files = state.currentNote.files || [];
        state.currentNote.files.push(result.file);
        const list = document.getElementById("attachment-content");
        if (list) list.innerHTML = attachmentListHtml(state.currentNote.files);
        const summary = state.notes.find((note) => note.id === state.currentNote.id);
        if (summary) summary.file_count = state.currentNote.files.length;
        updateSavedListSummary(state.currentNote);
      }
      if (state.view === "files") await loadFiles();
      toast(`${file.name} 已上传`);
    } catch (error) {
      toast(error.message, "error");
    } finally {
      elements.screenLoader.classList.add("hidden");
      elements.hiddenUpload.value = "";
      state.uploadContext = null;
    }
  }

  function openDeleteFileModal(fileId, filename) {
    openConfirmModal({
      title: "永久删除这个文件？",
      description: `“${filename}”将从文件库和关联笔记中移除，无法恢复。`,
      confirmText: "永久删除",
      onConfirm: async () => {
        await api(`/api/files/${fileId}`, { method: "DELETE" });
        if (state.currentNote?.files) {
          state.currentNote.files = state.currentNote.files.filter((file) => file.id !== Number(fileId));
          const list = document.getElementById("attachment-content");
          if (list) list.innerHTML = attachmentListHtml(state.currentNote.files);
        }
        closeModal();
        toast("文件已永久删除");
        if (state.view === "files") await loadFiles();
      },
    });
  }

  function openImagePreview(fileId) {
    const file = state.files.find((item) => item.id === Number(fileId));
    if (!file) return;
    openModal(`
      <header class="modal-head">
        <div><p class="overline">IMAGE PREVIEW</p><h2>${escapeHtml(file.original_name)}</h2><p>${escapeHtml(formatBytes(file.size))}</p></div>
        <button class="icon-button" type="button" data-close-modal>${icons.close}</button>
      </header>
      <div class="modal-body" style="padding:0;background:#eef1f5">
        <img src="${escapeHtml(file.preview_url)}" alt="${escapeHtml(file.original_name)}" style="display:block;width:100%;max-height:65vh;object-fit:contain">
      </div>
      <footer class="modal-footer">
        <a class="primary-button" href="${escapeHtml(file.download_url)}">${icons.download} 下载原图</a>
      </footer>`, "wide");
  }

  // ---------- Editor events ----------

  function handleViewClick(event) {
    const target = event.target.closest("button, a");
    if (target?.dataset.newNote !== undefined) {
      createNote();
      return;
    }
    if (target?.dataset.noteId) {
      selectNote(Number(target.dataset.noteId));
      return;
    }
    if (target?.dataset.saveNote !== undefined) {
      saveCurrentNote(false);
      return;
    }
    if (target?.dataset.pinNote !== undefined) {
      togglePin();
      return;
    }
    if (target?.dataset.deleteNote !== undefined) {
      openDeleteNoteModal();
      return;
    }
    if (target?.dataset.exportToggle !== undefined) {
      document.getElementById("export-menu")?.classList.toggle("hidden");
      return;
    }
    if (target?.dataset.exportFormat) {
      exportNote(target.dataset.exportFormat);
      return;
    }
    if (target?.dataset.command) {
      document.execCommand(target.dataset.command, false, null);
      document.getElementById("rich-editor")?.focus();
      markDirty();
      return;
    }
    if (target?.dataset.noteColor) {
      state.currentNote.color = target.dataset.noteColor;
      document.querySelectorAll("[data-note-color]").forEach((dot) => {
        dot.classList.toggle("active", dot.dataset.noteColor === target.dataset.noteColor);
      });
      markDirty();
      return;
    }
    if (target?.dataset.attachNote !== undefined) {
      if (!state.currentNote?.id) return;
      openFilePicker("note", state.currentNote.id);
      return;
    }
    if (target?.dataset.uploadLibrary !== undefined) {
      openFilePicker("library");
      return;
    }
    if (target?.dataset.deleteFile) {
      openDeleteFileModal(Number(target.dataset.deleteFile), target.dataset.fileName);
      return;
    }
    if (target?.dataset.previewFile) {
      openImagePreview(Number(target.dataset.previewFile));
      return;
    }
    if (target?.dataset.fileKind !== undefined) {
      state.fileKind = target.dataset.fileKind;
      loadFiles().catch((error) => toast(error.message, "error"));
      return;
    }
    if (target?.dataset.retryView !== undefined) {
      navigate(state.view);
    }
  }

  function handleViewInput(event) {
    if (!state.currentNote) return;
    if (event.target.id === "note-title") {
      state.currentNote.title = event.target.value;
      markDirty();
    }
    if (event.target.id === "rich-editor") {
      state.currentNote.content_html = event.target.innerHTML;
      markDirty();
    }
    if (event.target.id === "note-tag") {
      state.currentNote.tag = event.target.value;
      markDirty();
    }
    if (event.target.dataset.noteSearch !== undefined) {
      window.clearTimeout(state.searchTimer);
      state.searchTimer = window.setTimeout(() => {
        state.noteSearch = event.target.value.trim();
        loadNotes().catch((error) => toast(error.message, "error"));
      }, 250);
    }
  }

  function handleViewChange(event) {
    if (event.target.dataset.tagFilter !== undefined) {
      state.noteTag = event.target.value;
      loadNotes().catch((error) => toast(error.message, "error"));
    }
    if (event.target.dataset.blockFormat !== undefined) {
      document.execCommand("formatBlock", false, event.target.value);
      document.getElementById("rich-editor")?.focus();
      markDirty();
    }
  }

  function handleEditorPaste(event) {
    if (event.target.id !== "rich-editor") return;
    event.preventDefault();
    const textValue = (event.clipboardData || window.clipboardData).getData("text/plain");
    document.execCommand("insertText", false, textValue);
  }

  function handleEditorDragOver(event) {
    const zone = event.target.closest("[data-drop-zone]");
    if (!zone) return;
    event.preventDefault();
    zone.classList.add("dragover");
  }

  function handleEditorDragLeave(event) {
    const zone = event.target.closest("[data-drop-zone]");
    if (zone) zone.classList.remove("dragover");
  }

  async function handleEditorDrop(event) {
    const zone = event.target.closest("[data-drop-zone]");
    if (!zone || !state.currentNote?.id) return;
    event.preventDefault();
    zone.classList.remove("dragover");
    const file = event.dataTransfer.files[0];
    if (!file) return;
    state.uploadContext = { context: "note", noteId: state.currentNote.id };
    await uploadSelectedFile(file);
  }

  function handleGlobalSearch(event) {
    window.clearTimeout(state.searchTimer);
    const value = event.target.value.trim();
    state.searchTimer = window.setTimeout(async () => {
      state.noteSearch = value;
      if (state.view === "files") await navigate("notes");
      else await loadNotes();
    }, 260);
  }

  function handleKeyboard(event) {
    if (!state.user) return;
    if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "s") {
      event.preventDefault();
      saveCurrentNote(false);
    }
    if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
      event.preventDefault();
      elements.globalSearch.focus();
    }
    if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "n") {
      event.preventDefault();
      if (state.view !== "files") createNote();
    }
    if (event.key === "Escape") {
      if (elements.modalRoot.children.length) closeModal();
      document.getElementById("export-menu")?.classList.add("hidden");
    }
  }

  // ---------- Modals ----------

  function openModal(html, size = "") {
    elements.modalRoot.innerHTML = `<div class="modal ${size}" role="dialog" aria-modal="true">${html}</div>`;
    document.body.classList.add("modal-open");
  }

  function closeModal() {
    elements.modalRoot.innerHTML = "";
    document.body.classList.remove("modal-open");
  }

  function handleModalClick(event) {
    if (event.target === elements.modalRoot || event.target.closest("[data-close-modal]")) {
      closeModal();
      return;
    }
    const confirm = event.target.closest("[data-confirm-action]");
    if (confirm?._confirm) {
      setButtonBusy(confirm, true, "正在处理");
      Promise.resolve(confirm._confirm()).catch((error) => {
        toast(error.message || "操作失败", "error");
        setButtonBusy(confirm, false);
      });
    }
  }

  function openConfirmModal({ title, description, confirmText, onConfirm }) {
    openModal(`
      <header class="modal-head">
        <div><p class="overline coral">PLEASE CONFIRM</p><h2>${escapeHtml(title)}</h2></div>
        <button class="icon-button" type="button" data-close-modal>${icons.close}</button>
      </header>
      <div class="modal-body">
        <div class="confirm-visual">
          <span class="confirm-icon">${icons.trash}</span>
          <h3>${escapeHtml(title)}</h3>
          <p>${escapeHtml(description)}</p>
        </div>
      </div>
      <footer class="modal-footer">
        <button class="ghost-button" type="button" data-close-modal>取消</button>
        <button class="danger-button" type="button" data-confirm-action>${escapeHtml(confirmText)}</button>
      </footer>`);
    const button = elements.modalRoot.querySelector("[data-confirm-action]");
    button._confirm = onConfirm;
  }

  function openAccountModal() {
    openModal(`
      <header class="modal-head">
        <div><p class="overline">YOUR SPACE</p><h2>账号信息</h2></div>
        <button class="icon-button" type="button" data-close-modal>${icons.close}</button>
      </header>
      <div class="modal-body">
        <div class="account-card">
          <span class="account-avatar">${escapeHtml((state.user.name || "?").slice(-1))}</span>
          <span>
            <strong>${escapeHtml(state.user.name)}</strong>
            <small>${escapeHtml(state.user.email)}</small>
          </span>
        </div>
        <div class="account-stats">
          <div class="account-stat"><strong>${state.totals.notes || 0}</strong><span>篇笔记</span></div>
          <div class="account-stat"><strong>${state.totals.files || 0}</strong><span>个文件</span></div>
          <div class="account-stat"><strong>${state.totals.pinned || 0}</strong><span>篇收藏</span></div>
        </div>
        <p style="margin:16px 0 0;color:var(--muted);font-size:8px;line-height:1.7">
          这个账号只用于当前页屿笔记空间。所有笔记与附件均保存在这台设备的独立数据目录中。
        </p>
      </div>
      <footer class="modal-footer">
        <button class="secondary-button" type="button" data-close-modal>关闭</button>
      </footer>`);
  }

  boot();
})();
