
/* CampusFlow shared front-end helpers: API calls, UI pieces, charts, app shell. */
(function () {
    const CF = (window.CF = {});
    const LOGO = '<img src="/img/logo.svg" alt="">';

    // ---------- Small utilities ----------
    CF.esc = (s) => String(s == null ? "" : s).replace(/[&<>"']/g, (c) => ({
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        '"': "&quot;",
        "'": "&#39;"
    }[c]));
    CF.$ = (sel, root) => (root || document).querySelector(sel);
    CF.$$ = (sel, root) => Array.from((root || document).querySelectorAll(sel));
    CF.on = (root, type, sel, fn) => root.addEventListener(type, (e) => {
        const t = e.target.closest(sel);
        if (t && root.contains(t)) fn(t, e);
    });
    CF.dt = (iso) => iso ? new Date(iso).toLocaleString([], {
        day: "numeric",
        month: "short",
        hour: "2-digit",
        minute: "2-digit"
    }) : "";
    CF.day = (iso) => iso ? new Date(iso.length === 10 ? iso + "T00:00" : iso).toLocaleDateString([], {
        weekday: "short",
        day: "numeric",
        month: "short"
    }) : "";
    CF.rel = (iso) => {
        const ms = new Date(iso) - Date.now();
        const a = Math.abs(ms);
        const m = Math.round(a / 60000);
        const h = Math.round(a / 3600000);
        const d = Math.round(a / 86400000);
        const t = m < 60 ? m + " min" : h < 48 ? h + " h" : d + " days";
        return ms >= 0 ? "in " + t : t + " ago";
    };
    CF.pct = (v) => (v == null ? "—" : v + "%");
    CF.pill = (s, label) => `<span class="pill ${CF.esc(s)}">${CF.esc(label || s)}</span>`;
    CF.stateLabel = {
        pending: "Pending",
        overdue: "Overdue",
        submitted: "Submitted",
        late: "Submitted late",
        missed: "Missed",
        graded: "Graded"
    };
    CF.localToIso = (v) => new Date(v).toISOString();
    CF.isoToLocal = (iso) => {
        const d = new Date(iso);
        d.setMinutes(d.getMinutes() - d.getTimezoneOffset());
        return d.toISOString().slice(0, 16);
    };
    CF.today = () => {
        const d = new Date();
        d.setMinutes(d.getMinutes() - d.getTimezoneOffset());
        return d.toISOString().slice(0, 10);
    };

    // ---------- Icons ----------
    const ICONS = {
        home: '<path d="M3 9l9-7 9 7v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/><polyline points="9 22 9 12 15 12 15 22"/>',
        task: '<path d="M16 4h2a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h2"/><rect x="8" y="2" width="8" height="4" rx="1"/><polyline points="9 14 11 16 15 12"/>',
        clock: '<circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/>',
        cal: '<rect x="3" y="4" width="18" height="18" rx="2"/><line x1="16" y1="2" x2="16" y2="6"/><line x1="8" y1="2" x2="8" y2="6"/><line x1="3" y1="10" x2="21" y2="10"/>',
        file: '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="8" y1="13" x2="16" y2="13"/><line x1="8" y1="17" x2="16" y2="17"/>',
        award: '<circle cx="12" cy="8" r="7"/><polyline points="8.21 13.89 7 23 12 20 17 23 15.79 13.88"/>',
        chat: '<path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/>',
        bell: '<path d="M18 8A6 6 0 0 0 6 8c0 7-3 9-3 9h18s-3-2-3-9"/><path d="M13.73 21a2 2 0 0 1-3.46 0"/>',
        users: '<path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M23 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/>',
        layers: '<polygon points="12 2 2 7 12 12 22 7 12 2"/><polyline points="2 17 12 22 22 17"/><polyline points="2 12 12 17 22 12"/>',
        pulse: '<polyline points="22 12 18 12 15 21 9 3 6 12 2 12"/>',
        chart: '<line x1="12" y1="20" x2="12" y2="10"/><line x1="18" y1="20" x2="18" y2="4"/><line x1="6" y1="20" x2="6" y2="16"/>',
        out: '<path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"/><polyline points="16 17 21 12 16 7"/><line x1="21" y1="12" x2="9" y2="12"/>',
        moon: '<path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/>',
        menu: '<line x1="3" y1="12" x2="21" y2="12"/><line x1="3" y1="6" x2="21" y2="6"/><line x1="3" y1="18" x2="21" y2="18"/>',
        gift: '<polyline points="20 12 20 22 4 22 4 12"/><rect x="2" y="7" width="20" height="5"/><line x1="12" y1="22" x2="12" y2="7"/><path d="M12 7H7.5a2.5 2.5 0 0 1 0-5C11 2 12 7 12 7z"/><path d="M12 7h4.5a2.5 2.5 0 0 0 0-5C13 2 12 7 12 7z"/>',
        list: '<line x1="8" y1="6" x2="21" y2="6"/><line x1="8" y1="12" x2="21" y2="12"/><line x1="8" y1="18" x2="21" y2="18"/><line x1="3" y1="6" x2="3.01" y2="6"/><line x1="3" y1="12" x2="3.01" y2="12"/><line x1="3" y1="18" x2="3.01" y2="18"/>'
    };
    CF.icon = (n) => `<svg class="svg" viewBox="0 0 24 24" aria-hidden="true">${ICONS[n] || ""}</svg>`;

    // ---------- API ----------
    CF.token = () => localStorage.getItem("cf_token");
    CF.user = () => {
        try {
            return JSON.parse(localStorage.getItem("cf_user"));
        } catch (e) {
            return null;
        }
    };
    CF.logout = () => {
        localStorage.removeItem("cf_token");
        localStorage.removeItem("cf_user");
        location.href = "/index.html";
    };
    CF.api = async (path, opts = {}) => {
        const headers = {};
        if (CF.token()) headers.Authorization = "Bearer " + CF.token();
        let body;
        if (opts.json !== undefined) {
            headers["Content-Type"] = "application/json";
            body = JSON.stringify(opts.json);
        } else if (opts.form) body = opts.form;
        let res;
        try {
            res = await fetch("/api" + path, {
                method: opts.method || (body ? "POST" : "GET"),
                headers,
                body
            });
        } catch (e) {
            throw new Error("Cannot reach the CampusFlow server. Is it running?");
        }
        let data = null;
        try {
            data = await res.json();
        } catch (e) { /* no body */ }
        if (res.status === 401 && !opts.noRedirect) {
            CF.logout();
            throw new Error("Please log in");
        }
        if (!res.ok) {
            let msg = data && data.detail;
            if (Array.isArray(msg)) msg = msg.map((m) => (m.loc ? m.loc[m.loc.length - 1] + ": " : "") + m.msg).join("; ");
            throw new Error(msg || "Something went wrong (" + res.status + ")");
        }
        return data;
    };
    CF.download = async (path, fallbackName) => {
        const res = await fetch("/api" + path, {
            headers: { Authorization: "Bearer " + CF.token() }
        });
        if (!res.ok) {
            CF.toast("File not available", "err");
            return;
        }
        const blob = await res.blob(), a = document.createElement("a");
        a.href = URL.createObjectURL(blob);
        a.download = fallbackName || "file";
        a.click();
        setTimeout(() => URL.revokeObjectURL(a.href), 4000);
    };

    // ---------- Toast and modal ----------
    CF.toast = (msg, type) => {
        let box = CF.$(".toasts");
        if (!box) {
            box = document.createElement("div");
            box.className = "toasts";
            document.body.appendChild(box);
        }
        const t = document.createElement("div");
        t.className = "toast " + (type || "");
        t.textContent = msg;
        t.setAttribute("role", "status");
        box.appendChild(t);
        setTimeout(() => t.remove(), 4200);
    };
    CF.modal = (title, html, opts = {}) => {
        const back = document.createElement("div");
        back.className = "modal-back";
        back.innerHTML = `<div class="modal ${opts.wide ? "wide" : ""}" role="dialog" aria-modal="true" aria-label="${CF.esc(title)}"><div class="head"><h3>${CF.esc(title)}</h3><button class="icon-btn" data-close aria-label="Close">✕</button></div><div class="body">${html}</div></div>`;
        document.body.appendChild(back);
        const close = () => back.remove();
        back.addEventListener("click", (e) => {
            if (e.target === back || e.target.closest("[data-close]")) close();
        });
        const first = back.querySelector("input,textarea,select");
        if (first) first.focus();
        return { el: back.querySelector(".body"), close };
    };
    CF.confirm = (message, okLabel) => new Promise((resolve) => {
        const m = CF.modal("Please confirm", `<p>${CF.esc(message)}</p><div class="row" style="justify-content:flex-end;margin-top:16px"><button class="btn ghost" data-no>Cancel</button><button class="btn danger" data-yes>${CF.esc(okLabel || "Confirm")}</button></div>`);
        m.el.addEventListener("click", (e) => {
            if (e.target.closest("[data-yes]")) {
                m.close();
                resolve(true);
            } else if (e.target.closest("[data-no]")) {
                m.close();
                resolve(false);
            }
        });
    });
    /* Wraps a button click so double-clicks cannot send twice and errors become toasts */
    CF.busy = async (btn, fn) => {
        if (btn) btn.disabled = true;
        try {
            return await fn();
        } catch (e) {
            CF.toast(e.message, "err");
        } finally {
            if (btn) btn.disabled = false;
        }
    };

    // ---------- Charts (plain HTML/SVG, no libraries) ----------
    CF.donut = (items, label) => {
        const total = items.reduce((s, i) => s + i.value, 0), R = 52, C = 2 * Math.PI * R;
        let off = 0, arcs = "";
        if (total) items.forEach((i) => {
            const len = (i.value / total) * C;
            arcs += `<circle r="${R}" cx="70" cy="70" fill="none" stroke="${i.color}" stroke-width="20" stroke-dasharray="${len} ${C - len}" stroke-dashoffset="${-off}" transform="rotate(-90 70 70)"/>`;
            off += len;
        });
        else arcs = `<circle r="${R}" cx="70" cy="70" fill="none" stroke="var(--line)" stroke-width="20"/>`;
        return `<div class="donutwrap"><svg width="140" height="140" viewBox="0 0 140 140" role="img" aria-label="${CF.esc(label || "chart")}">${arcs}<text x="70" y="76" text-anchor="middle" font-family="var(--display)" font-size="26" font-weight="800" fill="var(--text)">${total}</text></svg><div class="legend">${items.map((i) => `<div><i style="background:${i.color}"></i>${CF.esc(i.label)}: <b>${i.value}</b></div>`).join("")}</div></div>`;
    };
    CF.hbars = (rows, suffix) => `<div class="hbars">${rows.map((r) => `<div><div class="l"><span>${CF.esc(r.label)}</span><b>${r.value == null ? "no data" : r.value + (suffix || "")}</b></div><div class="bar ${r.value != null && r.value < 60 ? "warn" : ""}"><i style="width:${Math.min(r.value || 0, 100)}%"></i></div></div>`).join("")}</div>`;
    CF.vbars = (rows) => {
        const max = Math.max(1, ...rows.map((r) => r.value));
        return `<div class="vbars">${rows.map((r) => `<div><em>${r.value}</em><i style="height:${(r.value / max) * 100}%"></i><span>${CF.esc(r.label)}</span></div>`).join("")}</div>`;
    };
    CF.ring = (v) => `<div class="ring" style="--p:${v || 0}"><b>${v == null ? "—" : Math.round(v) + "%"}</b></div>`;

    // ---------- Reward pop-up ----------
    CF.confetti = () => {
        if (matchMedia("(prefers-reduced-motion: reduce)").matches) return;
        const colors = ["#F5A524", "#12B8A6", "#0A7F8F", "#D6455D", "#2A9461", "#FFFFFF"];
        for (let i = 0; i < 70; i++) {
            const c = document.createElement("i");
            c.className = "confetti";
            c.style.left = Math.random() * 100 + "vw";
            c.style.background = colors[i % colors.length];
            c.style.animationDuration = 1.8 + Math.random() * 1.8 + "s";
            c.style.animationDelay = Math.random() * 0.5 + "s";
            document.body.appendChild(c);
            setTimeout(() => c.remove(), 4500);
        }
    };
    CF.rewardPopup = (rewards, headline) => {
        if (!rewards || !rewards.length) return;
        const pts = rewards.reduce((s, r) => s + (r.points || 0), 0), main = rewards.find((r) => r.kind === "badge") || rewards[0];
        const m = CF.modal(headline || "Well done!", `<div class="reward"><div class="medal">${main.icon}</div><div class="pts">+${pts} points</div>
        ${rewards.map((r) => `<div class="earned"><span>${r.icon}</span><div><b>${CF.esc(r.title)}</b><div class="small muted">${CF.esc(r.description)}${r.points ? " · +" + r.points : ""}</div></div></div>`).join("")}
        <button class="btn sun" data-close style="margin-top:8px">Keep going</button></div>`);
        CF.confetti();
        return m;
    };

    // ---------- App shell (sidebar, top bar, notifications, hash router) ----------
    CF.boot = (cfg) => {
        const user = CF.user();
        if (!CF.token() || !user || user.role !== cfg.role) {
            location.href = "/login.html?role=" + cfg.role;
            return;
        }
        if (localStorage.getItem("cf_theme") === "dark") document.documentElement.dataset.theme = "dark";
        const root = CF.$("#root");
        root.innerHTML = `<div class="app"><aside class="side" id="side"><a class="brand" href="/index.html">${LOGO}CampusFlow</a>
        <nav>${cfg.nav.map((n) => `<a class="nav" href="#/${n.id}" data-id="${n.id}">${CF.icon(n.icon)}${CF.esc(n.label)}</a>`).join("")}</nav>
        <div class="who"><b>${CF.esc(user.name)}</b><span style="text-transform:capitalize">${CF.esc(user.role)}${user.semester ? " · Semester " + user.semester : ""}</span>
        <button class="btn ghost sm" id="logout" style="margin-top:10px;color:#fff;border-color:rgba(255,255,255,.3)">${CF.icon("out")}Log out</button></div></aside>
        <div class="main"><header class="top"><button class="icon-btn menu-btn" id="menu" aria-label="Open menu">${CF.icon("menu")}</button><h1 id="title"></h1>
        <button class="icon-btn" id="theme" aria-label="Toggle dark mode">${CF.icon("moon")}</button>
        <div style="position:relative"><button class="icon-btn" id="bell" aria-label="Notifications">${CF.icon("bell")}<span class="dot hidden" id="dot">0</span></button><div class="panel hidden" id="panel"></div></div></header>
        <main class="content" id="view"></main></div></div>`;
        const side = CF.$("#side"), view = CF.$("#view");
        CF.$("#logout").onclick = CF.logout;
        CF.$("#theme").onclick = () => {
            const d = document.documentElement.dataset.theme === "dark";
            document.documentElement.dataset.theme = d ? "" : "dark";
            localStorage.setItem("cf_theme", d ? "light" : "dark");
        };
        CF.$("#menu").onclick = () => {
            side.classList.toggle("open");
        };
        side.addEventListener("click", (e) => {
            if (e.target.closest("a.nav")) side.classList.remove("open");
        });

        // ---------- Page navigation ----------
        let token = 0;
        const route = async () => {
            const id = (location.hash.replace(/^#\//, "") || cfg.nav[0].id).split("?")[0];
            const item = cfg.nav.find((n) => n.id === id) || cfg.nav[0];
            CF.$$("a.nav").forEach((a) => a.classList.toggle("on", a.dataset.id === item.id));
            CF.$("#title").textContent = item.label;
            document.title = item.label + " · CampusFlow";
            const mine = ++token;
            view.innerHTML = '<div class="empty">Loading…</div>';
            const holder = document.createElement("div");
            try {
                await cfg.views[item.id](holder);
            } catch (e) {
                holder.innerHTML = `<div class="card empty">${CF.esc(e.message)}</div>`;
            }
            if (mine === token) {
                view.innerHTML = "";
                view.appendChild(holder);
            }
        };
        CF.refresh = route;
        addEventListener("hashchange", route);

        // ---------- Notifications ----------
        const panel = CF.$("#panel"), dot = CF.$("#dot");
        const loadNotes = async () => {
            try {
                const d = await CF.api("/notifications");
                dot.textContent = d.unread > 9 ? "9+" : d.unread;
                dot.classList.toggle("hidden", !d.unread);
                panel.innerHTML = d.items.length ? d.items.map((n) => `<div class="n ${n.read ? "" : "unread"}"><b>${CF.esc(n.title)}</b><div class="small">${CF.esc(n.message)}</div><div class="small muted">${CF.rel(n.created_at)}</div></div>`).join("") : '<div class="empty">No notifications yet</div>';
            } catch (e) { /* ignore polling errors */ }
        };
        CF.$("#bell").onclick = async (e) => {
            e.stopPropagation();
            panel.classList.toggle("hidden");
            if (!panel.classList.contains("hidden") && !dot.classList.contains("hidden")) {
                await CF.api("/notifications/read", { method: "POST" });
                dot.classList.add("hidden");
                setTimeout(loadNotes, 4000);
            }
        };
        document.addEventListener("click", (e) => {
            if (!e.target.closest("#panel")) panel.classList.add("hidden");
        });
        loadNotes();
        setInterval(loadNotes, 30000);
        CF.notify = loadNotes;
        route();
        if (cfg.onReady) cfg.onReady();
    };
})();
