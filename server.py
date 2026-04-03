"""
Office AI Agent — Web Server
Run: python3 server.py
Open: http://localhost:8001
"""
from __future__ import annotations
import json
import uuid
import io
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, UploadFile, File, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from pydantic import BaseModel
import gmail_auth

from agent import OfficeAgent
from tools import list_tasks, list_meetings, list_notes, list_contacts

_agent: OfficeAgent | None = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global _agent
    try:
        _agent = OfficeAgent()
    except ValueError as e:
        print(f"WARNING: {e} — agent disabled until key is set.")
    yield


app = FastAPI(title="Office AI Agent", lifespan=lifespan)


class ChatRequest(BaseModel):
    session_id: str
    message: str


@app.post("/api/chat")
async def chat(req: ChatRequest):
    if _agent is None:
        return JSONResponse({"reply": "⚠️ ANTHROPIC_API_KEY not configured. Add it to .env and restart the server."}, status_code=200)
    try:
        reply = _agent.chat(req.session_id, req.message)
        return {"reply": reply, "session_length": _agent.get_session_length(req.session_id)}
    except Exception as e:
        return JSONResponse({"reply": f"⚠️ {str(e)}"}, status_code=200)


@app.post("/api/chat/file")
async def chat_with_file(
    session_id: str = Form(...),
    message: str = Form(...),
    file: UploadFile = File(...),
):
    if _agent is None:
        raise HTTPException(503, "ANTHROPIC_API_KEY not configured.")

    content = await file.read()
    filename = file.filename or "file"

    # Decode text files; binary files get a placeholder
    try:
        text = content.decode("utf-8")
    except Exception:
        try:
            text = content.decode("latin1")
        except Exception:
            text = "[Binary file — cannot display as text]"

    # PDF extraction
    if filename.endswith(".pdf"):
        try:
            import PyPDF2
            reader = PyPDF2.PdfReader(io.BytesIO(content))
            text = "\n".join(page.extract_text() or "" for page in reader.pages)
        except Exception:
            pass

    try:
        reply = _agent.chat(session_id, message, file_text=text, filename=filename)
        return {"reply": reply}
    except Exception as e:
        return JSONResponse({"reply": f"⚠️ {str(e)}"}, status_code=200)


@app.post("/api/session/clear")
async def clear_session(req: ChatRequest):
    if _agent:
        _agent.clear_session(req.session_id)
    return {"cleared": True}


@app.get("/api/dashboard")
def dashboard_data():
    """Summary data for the sidebar dashboard panels."""
    tasks    = list_tasks("open")
    meetings = list_meetings()
    notes    = list_notes()
    contacts = list_contacts()
    return {
        "open_tasks":      len(tasks),
        "upcoming_meetings": len(meetings),
        "notes":           len(notes),
        "contacts":        len(contacts),
        "tasks":           tasks[:5],
        "meetings":        meetings[:5],
    }


@app.get("/api/gmail/status")
def gmail_status():
    connected = gmail_auth.is_connected()
    email = None
    if connected:
        try:
            profile = gmail_auth.get_profile()
            email = profile.get("emailAddress")
        except Exception:
            pass
    return {"connected": connected, "email": email}


class GmailConnectRequest(BaseModel):
    client_id: str
    client_secret: str

@app.post("/api/gmail/connect")
def gmail_connect(req: GmailConnectRequest):
    url = gmail_auth.get_auth_url(req.client_id, req.client_secret)
    return {"auth_url": url}


@app.post("/api/gmail/disconnect")
def gmail_disconnect():
    from pathlib import Path
    token = Path(__file__).parent / "data" / "gmail_token.json"
    token.unlink(missing_ok=True)
    return {"disconnected": True}


@app.get("/auth/callback")
def auth_callback(request: Request):
    code = request.query_params.get("code")
    if not code:
        return HTMLResponse("<h2>Error: no code returned from Google.</h2>")
    success = gmail_auth.handle_callback(code)
    if success:
        return HTMLResponse("""
        <html><body style="font-family:sans-serif;text-align:center;padding:60px">
        <h2 style="color:#16a34a">✅ Gmail connected successfully!</h2>
        <p>You can close this tab and return to the Office AI.</p>
        <script>setTimeout(()=>{ window.opener && window.opener.location.reload(); window.close(); },2000)</script>
        </body></html>
        """)
    return HTMLResponse("<h2 style='color:red'>❌ Authorization failed. Please try again.</h2>")


@app.get("/auth", response_class=HTMLResponse)
def auth_page():
    return (Path(__file__).parent / "auth.html").read_text()


@app.get("/", response_class=HTMLResponse)
def index():
    return (Path(__file__).parent / "index.html").read_text()


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("server:app", host="0.0.0.0", port=8001, reload=False)
