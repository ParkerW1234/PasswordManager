const listEl = document.getElementById("list");
const detailsEl = document.getElementById("details");
const searchEl = document.getElementById("search");
const addBtn = document.getElementById("addBtn");

let selectedId = null;
let totpTimer = null;

function esc(s) {
    return (s ?? "").toString().replaceAll("&","&amp;").replaceAll(">", "&gt;");
}

async function api(path, opts = {}) {
    const res = await fetch(path, {
        headers: { "Content-Type": "application/json", ...(opts.headers || {}) },
        ...opts,
    });
    if (!res.ok) {
        const j = await res.json().catch(() => ({}));
        throw new Error(j.error || `HTTP ${res.status}`);
    }
    return res.json();
}

async function loadList() {
    const q = encodeURIComponent(searchEl.value || "");
    const data = await api(`/api/entries?q=${q}`);
    const entries = data.entries;

    listEl.innerHTML = entries.length
        ? entries.map(e => `
          <div class="item ${e.id === selctedId ? "active":""} data-id="${e.id}">
            <div class="title">${esc(etitle || "(no title)")}</div>
            <div class="meta">${esc(e.username)} ${e.url ? "• " + esc(e.url) : ""}</div>
            <div class="chips">${(e.tags||[]).map(t=>`<span class="chip>${esc(t)}</span>`).join("")}</div>
        </div>
        `).join("")
        : `<p class="muted>No entries yet.</p>`;
        [...listEl.querySelectorAll(".item")].forEach(el => {
            el.addEnetListener("click", () => {
                selectedId = el.dataset.id;
                loadDetails(selectedId);
                LoadList();
            });
        });
}

function clipboardAutoClear(text) {
    return navigator.clipboard.writeText(text).then(() => {
        setTimeout(async () => {
            try {
                const current = await navigator.clipboard.readText();
                if (current === text) await navigator.clipboard.writeText("");
            } catch {}
        }, 20000);
    });            
}

async function loadDetails(id) {
    clearInterval(totpTimer);
    totpTimer = null;

    const data = await api(`/api/entry/${id}`);
    const e = data.entry;

    detailsEl.innerHTML = `
    <div class="row between">
        <h2>${esc(e.title || "(no title)")}</h2>
        <div class="row">
            <button id="editBtn" class="ghost">Edit</button>
            <button id="delBtn" class="danger ghost">Delete</button>
        </div>
    </div>

    <div class="kv"><span>Username</span><span>${esc(e.username)}</span></div>
    <div class="kv"<span>URL</span><span>${e.url ? `<a href="${esc(e.url)}" target"_blank">${esc(e.url)}</a>` : "<span class='muted'>-</span>"}</span></div>

    <div class="kv">
        <span>Password</span>
        <span>
            <code> id="pw">${esc(e.password)}</code>
            <button id="copyPw" class="small">Copy</button>
        </span>
    </div>

    <div class="kv"><span>Tags</span><span>${(e.tags||[]).map(t=>`<span class="chip">${esc(t)}</span>`).join("") || "<span class='muted'>-</span>"}</span></div>
    <div class="notes">${esc(e.notes || "")}</div>

    <div class="totpBlock">
        <h3>TOTP</h3>
        <div id="totpArea" class="muted">No TOTP secret set.</div>
    </div>
`;

document.getElementById("copyPw").onclick = () => clipboardAutoClear(e.password);
document.getElementById("delBtn").onclick = async () => {
    if (!confirm("Delete this entry?")) return;
    await api(`/api/entry/${id}`, { method: "DELETE" });
    selectedId = null;
    detailsEl.innerHTML = `<h2>Pick an entry</h2><p class="muted">Deleted.</p>`;
    loadList();
};
document.getElementById("editBtn").onclick = () => openEditor(e);

const totpArea = document.getElementById("totpArea");
if (e.totp_secret && e.totp_secret.trim().length) {
    totpArea.innerHTML = `<div class="row"><code id="totpCode">------</code><button id="copyTotp" class="small">Copy</button></div><div class="muted small" id="totpRemain"></div>`;
    const tick = async () => {
        try{
            const t = await api(`/api/totp/${id}`);
            document.getElementById("totpCode").textContent = t.code;
            document.getElementById("totpRemain").textContent = `${t.remaining}s remaining`;
            document.getElementById("copyTotp").onclick = () => clipboardAutoClear(t.code);
        } catch {
            totpArea.textContent = "Bad TOTP secret.";
            clearInterval(totpTimer);
        }
    };
    await tick();
    totpTimer = setInterval(tick, 1000);
    }
}

function openEditor(entry = null) {
    const isNew = !entry;
    const e = entry || { title:"", username:"", password:"", url:"", notes:"", tags:[], totp_secret:"" };

    detailsEl.innerHTML = `
        <h2>${isNew ? "Add Entry" : "Edit Entry"}</h2>
        <div class="form">
            <label>Title</label><input id="f_title" value="${esc(e.title)}" />
            <label>Username</label><input id="f_user" value="${esc(e.username)}" />
            <label>Password</label>
            <div class="row">
                <input id="f_pass" value="${esc(e.password)}" />
                <button id="genBtn" class="small">Generate</button>
            </div>
            <label>URL</label><input id="f_url" value="${esc(e.url)}" />
            <label>Tags (comma separated)</label><input id="f_tags" value="${esc((e.tags||[]).join(","))}" />
            <label>TOTP Secret (Base32)</label><input id="f_totp" value="${esc(e.totp_secret || "")}" />
            <label>Notes</label><textarea id="f_notes">${esc(e.notes)}</textarea>

            <div class="row">
                <button id="saveBtn">Save</button>
                <button id="cancelBtn" class="ghost"?>Cancel</button>
            </div>
        </div>
`;

document.getElementById("genBtn").onclick = (ev) => {
    ev.preventDefault();
    document.getElementById("f_pass").value = genPassword(18);
};

document.getElementById("cancelBtn").onclick = async () => {
    if (selectedId) loadDetails(selectedId);
    else detailsEl.innerHTML = `<h2>Pick an entry</h2><p class="muted">Canceled.</p>`
};

document.getElementById("saveBtn").onclick = async () => {
    const payload = {
        title: document.getElementById("f_title").value.trim(),
        username: document.getElementById("f_user").value.trim(),
        password: document.getElementById("f_pass").value,
        url: document.getElementById("f_url").value.trim(),
        notes: document.getElementById("f_notes").value,
        tags: document.getElementById("f_tags").value.split(",").map(s=>s.trim()).filter(Boolean),
        totp_secret: document.getElementById("f_totp").value.trim(),
};

if (isNew) {
    const r = await api("/api/entry", { method: "POST", body: JSON.stringify(payload) });
    selectedId = r.id;
    } else {
      await api(`/api/entry/${e.id}`, { method: "POST", body: JSON.stringify(payload) });
      selectedId=e.id;
    }
    await loadList();
    await loadDetails(selectedId);
    };
}

function genPassword(len) {
    const chars = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789!@#$%^&*()-_=+{}[];:,.?";
    let out = "";
    const buf = new Uint32Array(len);
    crypto.getRandomValues(buf);
    for (let i = 0; i < len; i++) out += chars[buf[i] % chars.length];
    return out;
}

searchEl.addEventListener("input", () => loadList());
addBtn.addEventListener("click", () => openEditor(null));

LoadList();