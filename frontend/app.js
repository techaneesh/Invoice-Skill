(() => {
    "use strict";

    const API_BASE =
        (window.location.protocol === "http:" || window.location.protocol === "https:") &&
        window.location.port === "8000"
            ? ""
            : "http://127.0.0.1:8000";

    const STORAGE_KEY = "invoice_agent_chat_v1";

    function escapeHtml(str) {
        return String(str)
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;")
            .replace(/"/g, "&quot;")
            .replace(/'/g, "&#39;");
    }

    function formatInlineMarkdown(escapedLine) {
        return escapedLine
            .replace(/`([^`]+)`/g, "<code>$1</code>")
            .replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>")
            .replace(/\*([^*]+)\*/g, "<em>$1</em>");
    }

    function renderMarkdownSafe(text) {
        if (!text) return "";
        const lines = escapeHtml(text).split(/\r?\n/);
        const htmlParts = [];
        let inList = false;

        for (const rawLine of lines) {
            const line = rawLine.trim();
            if (line === "---") {
                if (inList) {
                    htmlParts.push("</ul>");
                    inList = false;
                }
                htmlParts.push("<hr />");
                continue;
            }
            if (line.startsWith("- ")) {
                if (!inList) {
                    htmlParts.push("<ul>");
                    inList = true;
                }
                htmlParts.push(`<li>${formatInlineMarkdown(line.slice(2))}</li>`);
                continue;
            }
            if (inList) {
                htmlParts.push("</ul>");
                inList = false;
            }
            if (line.length > 0) {
                htmlParts.push(`<p>${formatInlineMarkdown(line)}</p>`);
            }
        }
        if (inList) {
            htmlParts.push("</ul>");
        }
        return htmlParts.join("");
    }

    function setStatusPill(el, state, text) {
        if (!el) return;
        el.className = `status-pill ${state}`;
        el.innerHTML = `<span class="status-dot"></span>${escapeHtml(text)}`;
    }

    async function refreshHealth() {
        const apiEl = document.getElementById("status-api");
        const dbEl = document.getElementById("status-db");
        if (!apiEl || !dbEl) return;

        try {
            const res = await fetch(`${API_BASE}/health`, { method: "GET" });
            if (res.ok) {
                setStatusPill(apiEl, "ok", "Online");
                setStatusPill(dbEl, "ok", "Connected");
            } else {
                setStatusPill(apiEl, "ok", "Online");
                setStatusPill(dbEl, "warn", "Unavailable");
            }
        } catch (_) {
            setStatusPill(apiEl, "err", "Offline");
            setStatusPill(dbEl, "err", "Unreachable");
        }
    }

    function buildSkillBadge(capability) {
        if (!capability) return "";
        let cls = "invoice-sql";
        let label = capability;

        if (capability === "GeneralQuery") {
            cls = "general";
        } else if (capability.startsWith("InvoiceSkill:")) {
            cls = "invoice-action";
            label = `InvoiceSkill • ${capability.split(":", 2)[1]}`;
        }
        return `<span class="skill-badge ${cls}">🏷️ ${escapeHtml(label)}</span>`;
    }

    function buildTableHtml(rows) {
        if (!Array.isArray(rows) || rows.length === 0) return "";
        const cols = Object.keys(rows[0]);
        const thead = cols.map((c) => `<th>${escapeHtml(c)}</th>`).join("");
        const tbody = rows
            .map((row) => {
                const cells = cols
                    .map((c) => {
                        const val = row[c] === null || row[c] === undefined ? "—" : row[c];
                        return `<td>${escapeHtml(val)}</td>`;
                    })
                    .join("");
                return `<tr>${cells}</tr>`;
            })
            .join("");
        return `
            <div class="table-wrap">
                <table class="data-table">
                    <thead><tr>${thead}</tr></thead>
                    <tbody>${tbody}</tbody>
                </table>
            </div>
        `;
    }

    function initChatPage() {
        const welcomeEl = document.getElementById("welcome-state");
        const listEl = document.getElementById("messages-list");
        const scrollEl = document.getElementById("chat-scroll");
        const formEl = document.getElementById("chat-form");
        const inputEl = document.getElementById("chat-input");
        const sendBtn = document.getElementById("send-btn");
        const clearBtn = document.getElementById("clear-chat-btn");

        let messages = [];
        try {
            const saved = sessionStorage.getItem(STORAGE_KEY);
            if (saved) messages = JSON.parse(saved);
        } catch (_) {
            messages = [];
        }

        function saveMessages() {
            try {
                sessionStorage.setItem(STORAGE_KEY, JSON.stringify(messages));
            } catch (_) {
                // Ignore storage quota errors
            }
        }

        function scrollToBottom() {
            if (scrollEl) {
                scrollEl.scrollTop = scrollEl.scrollHeight;
            }
        }

        function createAssistantNode(msg) {
            const row = document.createElement("div");
            row.className = "msg-row assistant";

            let bodyHtml = "";
            if (msg.status === "clarification_required") {
                bodyHtml = `<div class="status-callout warn">⚠️ ${escapeHtml(msg.answer)}</div>`;
            } else if (msg.status === "not_found") {
                bodyHtml = `<div class="status-callout info">ℹ️ ${escapeHtml(msg.answer)}</div>`;
            } else if (msg.status === "error") {
                const errExtra = msg.error
                    ? `<details class="error-details"><summary>Technical details</summary><pre>${escapeHtml(msg.error)}</pre></details>`
                    : "";
                bodyHtml = `<div class="status-callout error">❌ ${escapeHtml(msg.answer)}</div>${errExtra}`;
            } else {
                bodyHtml = `<div class="msg-body">${renderMarkdownSafe(msg.answer)}</div>`;
            }

            const badgeHtml = buildSkillBadge(msg.badge);
            const countHtml =
                Array.isArray(msg.data) && msg.data.length > 0
                    ? `<span class="row-count">${msg.data.length} record${msg.data.length === 1 ? "" : "s"}</span>`
                    : "";
            const metaHtml =
                badgeHtml || countHtml ? `<div class="msg-meta">${badgeHtml}${countHtml}</div>` : "";
            const tableHtml = buildTableHtml(msg.data);

            row.innerHTML = `
                <div class="bot-avatar">🤖</div>
                <div class="bubble-assistant">
                    ${bodyHtml}
                    ${metaHtml}
                    ${tableHtml}
                </div>
            `;
            return row;
        }

        function renderAll() {
            listEl.innerHTML = "";
            if (messages.length === 0) {
                welcomeEl.style.display = "flex";
            } else {
                welcomeEl.style.display = "none";
                for (const m of messages) {
                    if (m.role === "user") {
                        const row = document.createElement("div");
                        row.className = "msg-row user";
                        row.innerHTML = `<div class="bubble-user">${escapeHtml(m.content)}</div>`;
                        listEl.appendChild(row);
                    } else {
                        listEl.appendChild(createAssistantNode(m));
                    }
                }
            }
            scrollToBottom();
        }

        async function sendMessage(text) {
            const trimmed = text.trim();
            if (!trimmed) return;

            messages.push({ role: "user", content: trimmed });
            saveMessages();
            renderAll();

            inputEl.value = "";
            inputEl.style.height = "auto";
            inputEl.disabled = true;
            sendBtn.disabled = true;

            const typingRow = document.createElement("div");
            typingRow.className = "msg-row assistant";
            typingRow.innerHTML = `
                <div class="bot-avatar">🤖</div>
                <div class="bubble-assistant">
                    <div class="typing-dots"><span></span><span></span><span></span></div>
                </div>
            `;
            listEl.appendChild(typingRow);
            scrollToBottom();

            let payload;
            try {
                const res = await fetch(`${API_BASE}/api/chat`, {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ message: trimmed, session_id: "web-session" }),
                });
                if (!res.ok) {
                    const errText = await res.text();
                    payload = {
                        status: "error",
                        answer: `Backend API returned HTTP ${res.status}.`,
                        error: errText,
                        data: null,
                        capability_used: null,
                    };
                } else {
                    payload = await res.json();
                }
            } catch (err) {
                payload = {
                    status: "error",
                    answer: "Failed to connect to FastAPI backend at http://127.0.0.1:8000.",
                    error: String(err),
                    data: null,
                    capability_used: null,
                };
            }

            typingRow.remove();
            messages.push({
                role: "assistant",
                status: payload.status || "error",
                answer: payload.answer || "",
                badge: payload.capability_used || null,
                data: payload.data || null,
                error: payload.error || null,
            });
            saveMessages();
            renderAll();

            inputEl.disabled = false;
            sendBtn.disabled = false;
            inputEl.focus();
        }

        inputEl.addEventListener("input", () => {
            inputEl.style.height = "auto";
            inputEl.style.height = `${Math.min(inputEl.scrollHeight, 140)}px`;
        });

        inputEl.addEventListener("keydown", (e) => {
            if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                sendMessage(inputEl.value);
            }
        });

        formEl.addEventListener("submit", (e) => {
            e.preventDefault();
            sendMessage(inputEl.value);
        });

        if (clearBtn) {
            clearBtn.addEventListener("click", () => {
                messages = [];
                saveMessages();
                renderAll();
                inputEl.focus();
            });
        }

        renderAll();
    }

    function initGuidePage() {
        const tabBtns = document.querySelectorAll(".tab-btn");
        const tabPanels = document.querySelectorAll(".tab-panel");

        tabBtns.forEach((btn) => {
            btn.addEventListener("click", () => {
                const targetId = btn.getAttribute("data-tab");
                tabBtns.forEach((b) => b.classList.remove("active"));
                tabPanels.forEach((p) => p.classList.remove("active"));
                btn.classList.add("active");
                const panel = document.getElementById(targetId);
                if (panel) panel.classList.add("active");
            });
        });

        const copyBtns = document.querySelectorAll(".btn-copy");
        copyBtns.forEach((btn) => {
            btn.addEventListener("click", async () => {
                const card = btn.closest(".copy-card");
                const textEl = card ? card.querySelector(".copy-text") : null;
                if (!textEl) return;
                const text = textEl.textContent.trim();

                try {
                    if (navigator.clipboard && navigator.clipboard.writeText) {
                        await navigator.clipboard.writeText(text);
                    } else {
                        const tmp = document.createElement("textarea");
                        tmp.value = text;
                        document.body.appendChild(tmp);
                        tmp.select();
                        document.execCommand("copy");
                        tmp.remove();
                    }
                    btn.textContent = "✓ Copied";
                    btn.classList.add("copied");
                    setTimeout(() => {
                        btn.textContent = "Copy";
                        btn.classList.remove("copied");
                    }, 1500);
                } catch (_) {
                    btn.textContent = "Copy failed";
                    setTimeout(() => {
                        btn.textContent = "Copy";
                    }, 1500);
                }
            });
        });
    }

    document.addEventListener("DOMContentLoaded", () => {
        refreshHealth();
        setInterval(refreshHealth, 15000);

        const page = document.body.getAttribute("data-page");
        if (page === "chat") initChatPage();
        if (page === "guide") initGuidePage();
    });
})();
