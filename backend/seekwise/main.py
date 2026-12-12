"""HTTP API + static dashboard. Runs on the user's own machine (127.0.0.1 only by default)."""
from __future__ import annotations

import json
import os
import threading
import time
from datetime import date, datetime
from pathlib import Path
from typing import Any

from fastapi import Body, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles

from . import dashboard, drift, emailwatch, outreach, pipeline, profile, resume_rules, tailor
from .ai import AIClient, AIError
from .sources import sites
from .config import DB_PATH, DEFAULT_AI, FRONTEND_DIR, PROVIDER_DEFAULTS, get_secret, set_secret
from .db import Database, now_iso

STAGES = ["saved", "ready", "applied", "interview", "offer", "closed"]


def _hostname(hostport: str | None) -> str:
    """'localhost:8000' -> 'localhost', '[::1]:8000' -> '[::1]'."""
    h = (hostport or "").strip().lower()
    if h.startswith("["):
        return h.split("]")[0] + "]"
    return h.rsplit(":", 1)[0] if h.count(":") == 1 else h


def create_app(db_path: Path | str = DB_PATH, scheduler: bool = True, ai_transport=None, http_transport=None) -> FastAPI:
    db = Database(db_path)
    ai = AIClient(db, transport=ai_transport)
    app = FastAPI(title="Seekwise", version="0.2.0", docs_url="/api/docs")
    app.state.db, app.state.ai = db, ai

    local_hosts = {"localhost", "127.0.0.1", "[::1]", "testserver"}

    @app.middleware("http")
    async def _local_only(request: Request, call_next):
        # 1) DNS rebinding: a web page can point its own domain at 127.0.0.1; refuse any Host that isn't this computer.
        if _hostname(request.headers.get("host")) not in local_hosts:
            return JSONResponse({"ok": False, "message": "Seekwise only answers on this computer (localhost)."}, status_code=403)
        # 2) CSRF: another site open in the browser could send POSTs here. Changes need Seekwise's own header,
        #    which a cross-site page cannot add without a CORS preflight (and Seekwise allows none).
        if request.method not in ("GET", "HEAD", "OPTIONS"):
            origin = request.headers.get("origin")
            if request.headers.get("x-seekwise") != "1" or (origin and _hostname(origin.split("//")[-1]) not in local_hosts):
                return JSONResponse({"ok": False, "message": "Request refused: it did not come from the Seekwise dashboard."}, status_code=403)
        return await call_next(request)

    @app.middleware("http")
    async def _no_stale_pages(request: Request, call_next):
        # the dashboard changes when Seekwise is updated; never let the browser show an old copy
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-cache"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        return response

    @app.exception_handler(ValueError)
    async def _value_error(_: Request, e: ValueError):
        return JSONResponse({"ok": False, "message": str(e)}, status_code=400)

    @app.exception_handler(AIError)
    async def _ai_error(_: Request, e: AIError):
        return JSONResponse({"ok": False, "message": str(e)}, status_code=502)

    # ------------------------------------------------------------------ dashboard
    @app.get("/api/dashboard")
    def get_dashboard():
        return dashboard.build(db, ai)

    @app.get("/api/status")
    def get_status():
        return {"agent": pipeline.status, "lastRun": db.get_setting("last_run"), "provider": ai.cfg["provider"]}

    @app.post("/api/agent/run")
    def run_agent():
        if pipeline.status["running"]:
            return {"ok": False, "message": "The agent is already running."}

        def _job():
            try:
                res = pipeline.run(db, ai, "manual", transport=http_transport)
                if (db.get_setting("sources") or {}).get("email", {}).get("enabled"):
                    _safe_email_scan()
                db.set_setting("last_run_result", res)
            except Exception as e:  # never let the thread die silently
                db.log("run", f"The run stopped with an error: {e}")

        threading.Thread(target=_job, daemon=True).start()
        time.sleep(0.05)
        return {"ok": True, "message": "Agent started."}

    @app.get("/api/agent/last")
    def last_result():
        return db.get_setting("last_run_result") or {}

    # ------------------------------------------------------------------ profile
    @app.get("/api/profile")
    def get_profile():
        meta = {k: v for k, v in (db.get_setting("profile_meta") or {}).items() if k != "raw_text"}
        return {"meta": meta, "facts": profile.facts(db)}

    @app.post("/api/profile/resume")
    async def upload_resume(file: UploadFile | None = File(None), text: str | None = Form(None)):
        if file is not None and file.filename:
            data = await file.read()
            if len(data) > 8 * 1024 * 1024:
                raise ValueError("That file is over 8 MB. Try a PDF or Word export of your resume.")
            content = profile.extract_text(file.filename, data)
        else:
            content = text or ""
        return {"ok": True, **profile.build_profile(db, ai, content)}

    @app.post("/api/profile/facts")
    def add_fact(body: dict = Body(...)):
        section = body.get("section") or "experience"
        if section not in ("summary", "experience", "skill", "education", "project", "other"):
            raise ValueError("Unknown section")
        fid = profile.add_fact(db, section, str(body.get("text") or ""), "Added by you")
        db.log("profile", f"You added a {section} fact to your profile.")
        return {"ok": True, "id": fid}

    @app.delete("/api/profile/facts/{fact_id}")
    def delete_fact(fact_id: int):
        profile.remove_fact(db, fact_id)
        return {"ok": True}

    # ------------------------------------------------------------------ preferences and settings
    @app.get("/api/preferences")
    def get_prefs():
        return pipeline.prefs_of(db)

    @app.post("/api/preferences")
    def set_prefs(body: dict = Body(...)):
        return {"ok": True, "preferences": pipeline.update_prefs(db, body)}

    @app.get("/api/settings/ai")
    def get_ai():
        return {**ai.cfg, "has_key": bool(get_secret("ai_api_key")), "defaults": PROVIDER_DEFAULTS}

    @app.post("/api/settings/ai")
    def set_ai(body: dict = Body(...)):
        cur = {**DEFAULT_AI, **(db.get_setting("ai") or {})}
        if body.get("provider") and body["provider"] != cur.get("provider"):
            # switching provider: fall back to that provider's default address and models
            cur.update(base_url="", model_fast="", model_write="")
        for k in DEFAULT_AI:
            if k in body and body[k] is not None:
                cur[k] = body[k]
        db.set_setting("ai", cur)
        where = None
        if body.get("api_key"):
            where = set_secret("ai_api_key", body["api_key"].strip())
        if body.get("clear_key"):
            set_secret("ai_api_key", None)
        msg = None
        if cur["provider"] != "demo" and ("provider" in body or "api_key" in body or "base_url" in body):
            try:
                fast, write = ai.pick_models(cur["provider"])
                cur = {**cur, "model_fast": fast, "model_write": write}
                db.set_setting("ai", cur)
                msg = f"Saved. Using {fast} for scoring and {write} for writing."
            except AIError as e:
                try:  # still replace obviously wrong picks with the newest listed text models
                    listed = [m for m in ai.list_models(cur["provider"])["models"] if not m["pricey"]]
                    if listed:
                        fast = next((m["id"] for m in listed if m["fast"] and not m["preview"]), listed[0]["id"])
                        write = next((m["id"] for m in listed if not m["fast"] and not m["preview"]), fast)
                        db.set_setting("ai", {**cur, "model_fast": fast, "model_write": write})
                except AIError:
                    pass
                return {"ok": False, "message": f"Saved, but the model check failed: {e}"}
        return {"ok": True, "stored_in": where, "message": msg or "Saved."}

    @app.post("/api/settings/ai/models")
    def ai_models(body: dict = Body(default={})):
        cfg = ai.cfg
        provider = body.get("provider") or cfg["provider"]
        same = provider == cfg["provider"]
        return ai.list_models(provider, body.get("api_key") or None, body.get("base_url") or (cfg["base_url"] if same else None))

    @app.post("/api/settings/ai/test")
    def test_ai():
        return ai.ping()

    @app.get("/api/settings/sources")
    def get_sources():
        s = pipeline.sources_of(db)
        s["web_search"] = {"available": ai.can_search, "provider": ai.cfg["provider"]}
        prefs = pipeline.prefs_of(db)
        s["job_sites"] = {"catalog": [x["name"] for x in sites.catalog(prefs.get("country"))], "chosen": sites.chosen(prefs)}
        s["email"]["connected"] = bool(s["email"].get("enabled") and get_secret("email_password"))
        return s

    @app.post("/api/settings/sources")
    def set_sources(body: dict = Body(...)):
        return {"ok": True}  # the only job source is web search through the AI; email has its own endpoints

    # ------------------------------------------------------------------ email (optional, read-only)
    def _safe_email_scan():
        try:
            res = emailwatch.scan(db)
            if res.get("ok"):
                db.log("email", f"Checked job emails: {res['received']} confirmations, {res['interview']} interview invites, {res['rejected']} rejections, {res['moved']} applications moved.")
            return res
        except Exception as e:
            db.log("email", f"Couldn't check email: {e}")
            return {"ok": False, "message": str(e)}

    @app.post("/api/email/connect")
    def email_connect(body: dict = Body(...)):
        return emailwatch.connect(db, body.get("host") or None, body.get("user") or "", body.get("password") or "")

    @app.post("/api/email/disconnect")
    def email_disconnect():
        emailwatch.disconnect(db)
        return {"ok": True, "message": "Email disconnected. Stored access deleted."}

    @app.post("/api/email/scan")
    def email_scan():
        return _safe_email_scan()

    # ------------------------------------------------------------------ jobs
    def _job_or_404(job_id: int) -> dict:
        j = db.one("SELECT * FROM jobs WHERE id = ?", (job_id,))
        if not j:
            raise HTTPException(404, "Job not found")
        return j

    def _set_stage(job_id: int, stage: str, note: str | None = None) -> None:
        if stage not in STAGES:
            raise ValueError("Unknown stage")
        row = db.one("SELECT * FROM applications WHERE job_id = ?", (job_id,))
        ts = now_iso()
        applied_at = ts if stage == "applied" else None
        if row:
            db.execute("UPDATE applications SET stage=?, updated_at=?, note=COALESCE(?, note), applied_at=COALESCE(applied_at, ?) WHERE job_id=?",
                       (stage, ts, note, applied_at, job_id))
        else:
            db.execute("INSERT INTO applications(job_id, stage, note, updated_at, applied_at) VALUES (?,?,?,?,?)", (job_id, stage, note, ts, applied_at))

    @app.post("/api/jobs/paste")
    def paste(body: dict = Body(...)):
        return pipeline.add_pasted(db, ai, body.get("url") or None, body.get("text") or None, transport=http_transport)

    @app.post("/api/jobs/{job_id}/save")
    def save_job(job_id: int):
        j = _job_or_404(job_id)
        _set_stage(job_id, "saved")
        db.log("review", f"Saved {j['title']}")
        return {"ok": True}

    @app.post("/api/jobs/{job_id}/unsave")
    def unsave_job(job_id: int):
        db.execute("DELETE FROM applications WHERE job_id=? AND stage='saved'", (job_id,))
        return {"ok": True}

    @app.post("/api/jobs/{job_id}/hide")
    def hide_job(job_id: int):
        j = _job_or_404(job_id)
        db.execute("UPDATE jobs SET status='hidden' WHERE id=?", (job_id,))
        db.log("review", f"Hid {j['title']}")
        return {"ok": True}

    @app.post("/api/jobs/{job_id}/stage")
    def move_stage(job_id: int, body: dict = Body(...)):
        j = _job_or_404(job_id)
        _set_stage(job_id, body.get("stage"), body.get("note"))
        db.log("review", f"Moved {j['title']} to {body.get('stage')}")
        if body.get("stage") == "applied":
            db.log("portal", f"You submitted your application for {j['title']} at {j['company']}.")
            drift.check(db, ai)
        return {"ok": True}

    @app.post("/api/jobs/{job_id}/tailor")
    def do_tailor(job_id: int):
        j = _job_or_404(job_id)
        res = tailor.tailor(db, ai, job_id)
        row = db.one("SELECT stage FROM applications WHERE job_id=?", (job_id,))
        if not row or row["stage"] == "saved":
            _set_stage(job_id, "ready")
        db.log("review", f"Tailored for {j['title']}")
        return {"ok": True, **res}

    @app.get("/api/jobs/{job_id}/resume")
    def get_resume(job_id: int):
        j = _job_or_404(job_id)
        s = dashboard._latest_scores(db).get(job_id)
        return {
            "job": {"id": j["id"], "title": j["title"], "company": j["company"], "score": s["score"] if s else None, "applyUrl": j["apply_url"] or j["url"]},
            "resume": tailor.latest(db, job_id),
            "questions": db.query("SELECT * FROM resume_questions WHERE job_id=? ORDER BY id", (job_id,)),
            "master": profile.facts(db),
            **tailor.review(db, j),
        }

    @app.post("/api/jobs/{job_id}/resume/profile")
    def set_resume_profile(job_id: int, body: dict = Body(...)):
        _job_or_404(job_id)
        key = body.get("profile")
        if key not in resume_rules.PROFILES:
            raise HTTPException(400, "Pick Germany, India service company or India product company.")
        db.set_setting(f"resume_profile_{job_id}", key)
        return {"ok": True, "message": f"Set to {resume_rules.PROFILES[key]['label']}. Press Tailor again to apply it."}

    @app.post("/api/jobs/{job_id}/resume/word")
    def fix_resume_word(job_id: int, body: dict = Body(...)):
        _job_or_404(job_id)
        return tailor.fix_word(db, job_id, int(body.get("line", -1)), str(body.get("word") or ""), "keep" if body.get("action") == "keep" else "swap")

    @app.get("/api/jobs/{job_id}/resume.docx")
    def resume_docx(job_id: int, force: bool = False):
        j = _job_or_404(job_id)
        rv = tailor.review(db, j)
        if not force and not rv["ready"]:
            failing = "; ".join(c["item"] for c in rv["checks"] if not c["ok"]) or "Tailor the resume first"
            raise HTTPException(409, f"Not ready yet: {failing}.")
        data = tailor.to_docx(db, job_id)
        name = "".join(ch for ch in f"Resume {j['company']} {j['title']}" if ch.isalnum() or ch in " -_")[:80].strip() + ".docx"
        return Response(data, media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                        headers={"Content-Disposition": f'attachment; filename="{name}"'})

    @app.post("/api/questions/{qid}")
    def answer_question(qid: int, body: dict = Body(...)):
        return tailor.answer(db, ai, qid, bool(body.get("yes")), body.get("text"))

    @app.post("/api/jobs/{job_id}/outreach")
    def make_outreach(job_id: int, body: dict = Body(default={})):
        _job_or_404(job_id)
        return {"ok": True, **outreach.draft(db, ai, job_id, body.get("kind") or "Connection note", body.get("recipient") or "Hiring manager")}

    @app.patch("/api/outreach/{oid}")
    def edit_outreach(oid: int, body: dict = Body(...)):
        if "text" in body:
            db.execute("UPDATE outreach SET text=? WHERE id=?", (str(body["text"]), oid))
        if "status" in body:
            db.execute("UPDATE outreach SET status=? WHERE id=?", (str(body["status"]), oid))
        return {"ok": True}

    @app.post("/api/suggestions/{sid}")
    def answer_suggestion(sid: int, body: dict = Body(...)):
        return {"ok": True, "message": drift.resolve(db, sid, body.get("action") or "no")}

    # ------------------------------------------------------------------ your data
    @app.get("/api/export")
    def export():
        out: dict[str, Any] = {"exported_at": now_iso()}
        for t in ["settings", "profile_facts", "jobs", "job_scores", "applications", "resumes", "resume_questions", "outreach", "activity_log", "ai_calls", "suggestions"]:
            out[t] = db.query(f"SELECT * FROM {t}")
        return Response(json.dumps(out, indent=1, default=str), media_type="application/json",
                        headers={"Content-Disposition": f'attachment; filename="seekwise-export-{date.today()}.json"'})

    @app.post("/api/reset")
    def reset(body: dict = Body(...)):
        if body.get("confirm") != "DELETE":
            raise ValueError("Type DELETE to confirm.")
        db.wipe()
        for k in ("ai_api_key", "email_password"):
            set_secret(k, None)
        return {"ok": True, "message": "Everything deleted, including stored keys."}

    # ------------------------------------------------------------------ scheduler
    def _scheduler():
        while True:
            try:
                prefs = pipeline.prefs_of(db)
                last = db.get_setting("last_run") or ""
                now = datetime.now()
                has_profile = db.one("SELECT 1 FROM profile_facts WHERE active=1 LIMIT 1")
                if has_profile and pipeline.is_due(prefs, last, now) and not pipeline.status["running"]:
                    res = pipeline.run(db, ai, "scheduled", transport=http_transport)
                    if (db.get_setting("sources") or {}).get("email", {}).get("enabled"):
                        _safe_email_scan()
                    db.set_setting("last_run_result", res)
            except Exception as e:
                db.log("run", f"Scheduled run failed: {e}")
            time.sleep(60)

    if scheduler and not os.environ.get("SEEKWISE_NO_SCHEDULER"):
        threading.Thread(target=_scheduler, daemon=True, name="seekwise-scheduler").start()

    # ------------------------------------------------------------------ the dashboard itself
    if FRONTEND_DIR.exists():
        app.mount("/", StaticFiles(directory=str(FRONTEND_DIR), html=True), name="frontend")
    return app
