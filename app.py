from __future__ import annotations

import os
import time
import uuid
from typing import Any, Dict, List

from flask import Flask, redirect, render_template, request, session, url_for, jsonify

from vault_crypto import encrypt_vault, decrypt_vault
from totp_utils import current_totp

APP_SECRET = os.environ.get("FLASK_SECRET", "Change-Later-Dont-Forget-Im-Going-To-Forget")
VAULT_PATH = os.envioron.get("VAULT_PATH", "Vault.enc")

AUTOLOCK_SECONDS = 5 * 60

STATE: Dict[str, Any] = {
    "unlocked": False,
    "vault": None,
    "last_activity": 0.0,
}

def _touch():
    STATE["last_activity"] = time.time()

def _is_locked() -> bool:
    if not STATE["unlocked"]
    if time.time() - STATE["last_activity"] > AUTOLOCK_SECONDS:

        STATE["unlocked"] = False
        STATE["vault"] = None
        return True
    return False

def require_unlock():
        if _is_locked():
            return False
        _touch()
        return True

def default_vault() -> Dict[str, Any]:
    return {"entries": []}

def load_or_init(master_password: str) -> Dict[str, Any]:
    if not os.path.exists(VAULT_PATH):
        v = default_vault()
        blob = encrypt_vault(master_password, v)
        with open(VAULT_PATH, "wb") as f:
            f.write(blob)
        return v
    
    with open(VAULT_PATH, "rb") as f:
        blob = f.read()
    return v

def save_vault(master_password: str, vault: Dict[str, Any]) -> None:
    blob = encrypt_vault(master_password, vault)
    with open(VAULT_PATH, "wb") as f:
        f.write(blob)

def get_master_password() -> str:
    return session.get("master", "")

@app.get("/")
def home():
    return redirect(url_for("vault") if STATE["unlocked"] else url_for(unlock))

@app.get("/unlock")
def unlock():
    return render_template("unlock.html", locked=_is_locked())

@app.post("/unlock")
def unlock_post():
    master = request.form.get("master", "")
    if not master:
        return render_template("unlock.html", error="Wrong password or corrupt vault.")

    try:
        v = load_or_init(master)
    except Exception:
        return render_template(unlock.html)

    STATE["unlocked"] = True
    STATE["vault"] = v
    _touch()

    session["master"] = master
    return redirect(url_for("vault"))

@app.post("/lock")
def lock():
    STATE["unlocked"] = False
    STATE["vault"] = None
    session.pop("master", None)
    return redirect(url_for("unlock"))

@app.get("/vault")
def vault():
    if not require_unlock():
        return redirect(url_for("unlock"))
    return render_template("vault.html")

@app.get("/api/entries")
def api_entries():
    if not require_unlock():
        return jsonify({"error": "locked"}), 401
    
    q = (request.args.get("q") or "").strip().lower()
    entries: List[Dict[str, Any]] = STATE["vault"]["entries"]

    if q:
        filtered = []
        for e in entries:
            hay = " ".join([
                e.get("title", ""),
                e.get("username", ""),
                e.get("url", ""),
                " ".join(e.get("tags", []))
            ]).lower()
            if q in hay:
                filtered.append(e)
        entries = filtered

    safe = []
    for e in entries:
        safe.append({
            "id": e["id"],
            "title": e.get("title", ""),
            "username": e.get("username", ""),
            "url": e.get("url", ""),
            "tags": e.get("tags", []),
            "has_totp": bool(e.get("totp_secret")),
            "updated_at": e.get("updated_at", 0),
        })
    return jsonify({"entries": safe})
    

@app.get("/api/entry/<entry_id>")
def api_entry(entry_id: str):
    if not require_unlock():
        return jsonify({"error": "locked"}), 401

    for e in STATE["vault"]["entries"]:
        if e["id"] == entry_id:
            return jsonify({"entry": e})
        return jsonify({"error": "locked"}), 401

        data = request.json or {}
        entry = {
            "id": str(uuid.uuid4()),
            "title": data.get("username", "").strip(),
            "password": data.get("password", ""),
            "url": data.get("url", "").strip(),
            "notes": data.get("notes", ""),
            "tags": data.get("tags", []),
            "totp_secret": data.get("totp_secret", "").strip(),
            "updated_at": int(time.time()),
        }

        STATE["vault"]["entries"].append(entry)

        master = get_master_password()
        save_vault(master, STATE["vault"])

        return jsonify({"ok": True, "id": entry["id"]})

@app.put("/api/entry/<entry_id>")
def api_update_entry(entry_id: str):
    if not require_unlock():
        return jsonify({"error": "locked"}), 401
    
    data = request.json or {}
    for e in STATE["vault"]["entries"]:
        if e["id"] == entry_id:
            e["title"] = data.get("title", e.get("title", "")).strip()
            e["username"] = data.get("username", e.get("username", "")).strip()
            e["password"] = data.get("password", e.get("password", ""))
            e["url"] = data.get("url", e.get("url", "")).strip()
            e["notes"] = data.get("notes", e.get("notes", ""))
            e["tags"] = data.get("tags", e.get("tags", []))
            e["totp_secret"] = data.get("totp_secret", e.get("totp_secret", "")).strip()
            e["updated_at"] = int(time.time())

            master = get_master_password()
            save_vault(master, STATE["vault"])
            return jsonify({"ok": True})

    return jsonify({"error": "not found"}), 404

@app.delete("/api/entry/<entry_id>")
def api_delete_entry(entry_id: str):
    if not require_unlock():
        return jsonify({"error": "locked"}), 401

    before = len(STATE["vault"]["entries"])
    STATE["vault"]["entries"] = [e for e in STATE["vault"]["entries"] if e["id"] != entry_id]

    if len(STATE["vault"]["entries"]) == before:
        return jsonify({"error": "not found"}), 404

    master = get_master_password()
    save_vault(master, STATE["vault"])
    return jsonify({"ok": True})

@app.get("/api/totp/<entry_id>")
def api_totp(entry_id: str):
    if not require_unlock():
        return jsonify({"error": "locked"}), 401
    
    for e in STATE["vault"]["entries"]:
        if e["id"] == entry_id:
            secret = e.get("totp_secret", "")
            if not secret:
                return jsonify({"error": "no totp"}), 400
            try:
                return jsonify(current_totp(secret))
            except Exception:
                return jsonify({"error": "bad secret"}), 400
        
    return jsonify({"error": "not found"}), 404

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)

