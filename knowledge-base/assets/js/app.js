/* ==========================================================================
   Shared Documentation & Learning UI Controller (Vanilla JS, zero backend)
   ========================================================================== */

(function () {
  "use strict";

  const THEME_KEY = "es-kb-theme";
  let tocObserver = null;
  let searchBound = false;

  /* 1. Light / Dark Theme */
  function applyTheme(theme) {
    document.documentElement.setAttribute("data-theme", theme);
    const btn = document.getElementById("theme-toggle");
    if (btn) {
      const lang = window.getKBLang ? window.getKBLang() : "en";
      btn.textContent =
        lang === "vi"
          ? theme === "dark"
            ? "Giao diện sáng"
            : "Giao diện tối"
          : theme === "dark"
          ? "Light Mode"
          : "Dark Mode";
      btn.setAttribute("aria-label", "Switch color theme");
    }
  }

  function initTheme() {
    const saved = localStorage.getItem(THEME_KEY);
    const prefersDark =
      window.matchMedia &&
      window.matchMedia("(prefers-color-scheme: dark)").matches;
    applyTheme(saved || (prefersDark ? "dark" : "light"));

    const btn = document.getElementById("theme-toggle");
    if (btn) {
      btn.addEventListener("click", () => {
        const current =
          document.documentElement.getAttribute("data-theme") || "light";
        const next = current === "dark" ? "light" : "dark";
        localStorage.setItem(THEME_KEY, next);
        applyTheme(next);
      });
    }
  }

  /* 2. Sidebar Collapsible Groups & Mobile Drawer */
  function initSidebar() {
    const toggle = document.getElementById("menu-toggle");
    const sidebar = document.getElementById("sidebar");
    if (toggle && sidebar) {
      toggle.addEventListener("click", () => {
        sidebar.classList.toggle("open");
      });
      document.addEventListener("click", (ev) => {
        if (
          sidebar.classList.contains("open") &&
          !sidebar.contains(ev.target) &&
          !toggle.contains(ev.target)
        ) {
          sidebar.classList.remove("open");
        }
      });
    }

    document.querySelectorAll(".sidebar-group-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        const group = btn.closest(".sidebar-group");
        if (group) group.classList.toggle("collapsed");
      });
    });
  }

  /* 3. Right Table of Contents & Active Scroll-Spy */
  function slugify(text) {
    return text
      .toLowerCase()
      .normalize("NFD")
      .replace(/[\u0300-\u036f]/g, "")
      .replace(/[^a-z0-9]+/g, "-")
      .replace(/^-+|-+$/g, "");
  }

  function initTOC() {
    const article = document.querySelector(".doc-article");
    const tocList = document.getElementById("toc-list");
    if (!article || !tocList) return;

    if (tocObserver) {
      tocObserver.disconnect();
      tocObserver = null;
    }
    tocList.innerHTML = "";

    const headings = Array.from(article.querySelectorAll("h2, h3"));
    if (headings.length === 0) return;

    const usedIds = new Set();
    const links = [];

    headings.forEach((heading) => {
      if (!heading.id) {
        let base = slugify(heading.textContent) || "section";
        let id = base;
        let n = 2;
        while (usedIds.has(id)) {
          id = `${base}-${n++}`;
        }
        heading.id = id;
      }
      usedIds.add(heading.id);

      const li = document.createElement("li");
      const a = document.createElement("a");
      a.href = `#${heading.id}`;
      a.textContent = heading.textContent;
      if (heading.tagName === "H3") {
        a.classList.add("toc-h3");
      }
      li.appendChild(a);
      tocList.appendChild(li);
      links.push({ id: heading.id, el: a, heading });
    });

    if ("IntersectionObserver" in window) {
      tocObserver = new IntersectionObserver(
        (entries) => {
          const visible = entries
            .filter((e) => e.isIntersecting)
            .sort((a, b) => a.boundingClientRect.top - b.boundingClientRect.top);
          if (visible.length > 0) {
            const activeId = visible[0].target.id;
            links.forEach((item) => {
              item.el.classList.toggle("active", item.id === activeId);
            });
          }
        },
        { rootMargin: "-70px 0px -70% 0px", threshold: 0.05 }
      );
      headings.forEach((h) => tocObserver.observe(h));
    }
  }

  /* 4. In-Page Search */
  let indexedSections = [];

  function rebuildSearchIndex() {
    const article = document.querySelector(".doc-article");
    if (!article) return;
    const blocks = Array.from(
      article.querySelectorAll("h2, h3, p, li, .callout, td")
    );
    indexedSections = [];
    let currentHeading = { id: "", title: document.title };

    blocks.forEach((el) => {
      if (el.tagName === "H2" || el.tagName === "H3") {
        currentHeading = { id: el.id || "", title: el.textContent.trim() };
      }
      indexedSections.push({
        headingId: currentHeading.id,
        headingTitle: currentHeading.title,
        text: el.textContent.trim(),
        el,
      });
    });
  }

  function initSearch() {
    const input = document.getElementById("page-search");
    const panel = document.getElementById("search-results");
    const countEl = document.getElementById("search-count");
    if (!input || !panel) return;

    rebuildSearchIndex();
    if (searchBound) return;
    searchBound = true;

    function runSearch(query) {
      const q = query.trim().toLowerCase();
      panel.innerHTML = "";
      if (!q) {
        panel.classList.remove("open");
        if (countEl) countEl.textContent = "";
        return;
      }

      const matches = [];
      const seenHeadings = new Set();
      for (const item of indexedSections) {
        if (item.text.toLowerCase().includes(q)) {
          if (!seenHeadings.has(item.headingId) || matches.length < 12) {
            seenHeadings.add(item.headingId);
            matches.push(item);
          }
        }
        if (matches.length >= 12) break;
      }

      if (countEl) {
        countEl.textContent = `${matches.length}`;
      }

      if (matches.length === 0) {
        const empty = document.createElement("div");
        empty.className = "search-result-item";
        const lang = window.getKBLang ? window.getKBLang() : "en";
        empty.innerHTML =
          lang === "vi"
            ? "<strong>Không tìm thấy kết quả</strong><span>Thử từ khóa, mã luật hoặc tên hàm khác.</span>"
            : "<strong>No matches found</strong><span>Try another keyword, rule ID, or function name.</span>";
        panel.appendChild(empty);
      } else {
        matches.forEach((m) => {
          const a = document.createElement("a");
          a.className = "search-result-item";
          a.href = m.headingId ? `#${m.headingId}` : "#";
          const idx = m.text.toLowerCase().indexOf(q);
          const start = Math.max(0, idx - 35);
          const snippet =
            (start > 0 ? "..." : "") +
            m.text.slice(start, start + 115) +
            (start + 115 < m.text.length ? "..." : "");
          a.innerHTML = `<strong>${escapeHtml(m.headingTitle)}</strong><span>${escapeHtml(snippet)}</span>`;
          a.addEventListener("click", () => {
            panel.classList.remove("open");
          });
          panel.appendChild(a);
        });
      }
      panel.classList.add("open");
    }

    input.addEventListener("input", () => runSearch(input.value));
    input.addEventListener("focus", () => {
      if (input.value.trim()) panel.classList.add("open");
    });
    document.addEventListener("click", (ev) => {
      if (!panel.contains(ev.target) && ev.target !== input) {
        panel.classList.remove("open");
      }
    });
  }

  function escapeHtml(str) {
    return str
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;");
  }

  /* 5. Lightweight Syntax Highlighter & Copy Button */
  function highlightPython(code) {
    const tokenRegex =
      /(#[^\n]*|"""[\s\S]*?"""|'''[\s\S]*?'''|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|\b(?:def|return|if|elif|else|for|while|in|not|and|or|is|None|True|False|import|from|as|class|try|except|raise|with|break|continue|pass|lambda|yield)\b|\b\d+(?:\.\d+)?\b|\b[a-zA-Z_]\w*(?=\s*\())/g;
    let out = "";
    let last = 0;
    let match;
    while ((match = tokenRegex.exec(code)) !== null) {
      out += escapeHtml(code.slice(last, match.index));
      const tok = match[0];
      if (tok.startsWith("#")) {
        out += `<span class="tok-com">${escapeHtml(tok)}</span>`;
      } else if (tok.startsWith('"') || tok.startsWith("'")) {
        out += `<span class="tok-str">${escapeHtml(tok)}</span>`;
      } else if (/^\d/.test(tok)) {
        out += `<span class="tok-num">${escapeHtml(tok)}</span>`;
      } else if (
        /^(def|return|if|elif|else|for|while|in|not|and|or|is|None|True|False|import|from|as|class|try|except|raise|with|break|continue|pass|lambda|yield)$/.test(
          tok
        )
      ) {
        out += `<span class="tok-kw">${escapeHtml(tok)}</span>`;
      } else {
        out += `<span class="tok-fn">${escapeHtml(tok)}</span>`;
      }
      last = tokenRegex.lastIndex;
    }
    out += escapeHtml(code.slice(last));
    return out;
  }

  function highlightJSON(code) {
    const tokenRegex =
      /("(?:\\.|[^"\\])*"(?=\s*:)|"(?:\\.|[^"\\])*"|\b(?:true|false|null)\b|-?\b\d+(?:\.\d+)?\b)/g;
    let out = "";
    let last = 0;
    let match;
    while ((match = tokenRegex.exec(code)) !== null) {
      out += escapeHtml(code.slice(last, match.index));
      const tok = match[0];
      if (tok.startsWith('"')) {
        const after = code.slice(tokenRegex.lastIndex);
        if (/^\s*:/.test(after)) {
          out += `<span class="tok-key">${escapeHtml(tok)}</span>`;
        } else {
          out += `<span class="tok-str">${escapeHtml(tok)}</span>`;
        }
      } else if (/^(true|false|null)$/.test(tok)) {
        out += `<span class="tok-kw">${escapeHtml(tok)}</span>`;
      } else {
        out += `<span class="tok-num">${escapeHtml(tok)}</span>`;
      }
      last = tokenRegex.lastIndex;
    }
    out += escapeHtml(code.slice(last));
    return out;
  }

  function initCodeBlocks() {
    document.querySelectorAll(".code-block").forEach((block) => {
      const codeEl = block.querySelector("pre code");
      if (!codeEl) return;
      const raw = codeEl.textContent;
      const lang = (codeEl.getAttribute("data-lang") || "").toLowerCase();

      if (lang === "python") {
        codeEl.innerHTML = highlightPython(raw);
      } else if (lang === "json") {
        codeEl.innerHTML = highlightJSON(raw);
      }

      const btn = block.querySelector(".copy-btn");
      if (btn) {
        btn.addEventListener("click", async () => {
          try {
            await navigator.clipboard.writeText(raw);
            btn.textContent = "Copied";
          } catch (_) {
            const ta = document.createElement("textarea");
            ta.value = raw;
            document.body.appendChild(ta);
            ta.select();
            document.execCommand("copy");
            document.body.removeChild(ta);
            btn.textContent = "Copied";
          }
          setTimeout(() => {
            btn.textContent = "Copy";
          }, 1600);
        });
      }
    });
  }

  /* 6. KaTeX Math Rendering */
  function initMath() {
    if (typeof window.katex === "undefined") return;
    document.querySelectorAll(".math-inline, .math-block").forEach((el) => {
      const tex = el.getAttribute("data-tex") || el.textContent.trim();
      const displayMode = el.classList.contains("math-block");
      try {
        window.katex.render(tex, el, {
          displayMode,
          throwOnError: false,
        });
      } catch (_) {
        el.textContent = tex;
      }
    });
  }

  /* 7. Knowledge Checkpoint Quizzes */
  function initQuizzes() {
    document.querySelectorAll(".quiz-question").forEach((qEl) => {
      const correctIdx = parseInt(qEl.getAttribute("data-answer"), 10);
      const feedback = qEl.querySelector(".quiz-feedback");
      const buttons = Array.from(qEl.querySelectorAll(".quiz-option"));

      buttons.forEach((btn, idx) => {
        btn.addEventListener("click", () => {
          buttons.forEach((b) => b.classList.remove("correct", "wrong"));
          if (idx === correctIdx) {
            btn.classList.add("correct");
            if (feedback) {
              feedback.classList.add("show");
              feedback.style.color = "var(--ok)";
            }
          } else {
            btn.classList.add("wrong");
            if (buttons[correctIdx]) {
              buttons[correctIdx].classList.add("correct");
            }
            if (feedback) {
              feedback.classList.add("show");
              feedback.style.color = "var(--danger)";
            }
          }
        });
      });
    });
  }

  window.refreshKBDocs = function () {
    initTOC();
    rebuildSearchIndex();
    initMath();
    applyTheme(document.documentElement.getAttribute("data-theme") || "light");
  };

  document.addEventListener("DOMContentLoaded", () => {
    if (window.initKBLang) window.initKBLang();
    initTheme();
    initSidebar();
    initTOC();
    initSearch();
    initCodeBlocks();
    initMath();
    initQuizzes();
  });
})();
