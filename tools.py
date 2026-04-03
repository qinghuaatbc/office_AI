"""
Office agent tools — email drafting, task management, calendar,
document analysis, data analysis, meeting notes.
All data persisted in data/ as JSON files.
"""
from __future__ import annotations
import json
import uuid
import datetime
from pathlib import Path
import pandas as pd
import io

DATA = Path(__file__).parent / "data"
DATA.mkdir(exist_ok=True)

TASKS_FILE    = DATA / "tasks.json"
CALENDAR_FILE = DATA / "calendar.json"
NOTES_FILE    = DATA / "notes.json"
CONTACTS_FILE = DATA / "contacts.json"


def _load(path: Path) -> list:
    if path.exists():
        return json.loads(path.read_text())
    return []

def _save(path: Path, data):
    path.write_text(json.dumps(data, indent=2, default=str))


# ─────────────────────────────────────────────────────────────────────────────
#  EMAIL
# ─────────────────────────────────────────────────────────────────────────────

def draft_email(to: str, subject: str, context: str, tone: str = "professional") -> dict:
    """Return a drafted email for review before sending."""
    return {
        "to": to,
        "subject": subject,
        "context": context,
        "tone": tone,
        "status": "drafted",
        "note": "Draft ready. Say 'send it' to send via Gmail.",
    }


def send_email(to: str, subject: str, body: str) -> dict:
    """Send an email via Gmail. Gmail must be connected first."""
    try:
        from gmail_auth import send_email as gmail_send, is_connected
        if not is_connected():
            return {"error": "Gmail not connected. Please go to http://localhost:8001/auth to connect your Gmail account."}
        return gmail_send(to=to, subject=subject, body=body)
    except Exception as e:
        return {"error": str(e)}


# ─────────────────────────────────────────────────────────────────────────────
#  TASKS
# ─────────────────────────────────────────────────────────────────────────────

def create_task(title: str, description: str = "", due_date: str = "", priority: str = "medium") -> dict:
    tasks = _load(TASKS_FILE)
    task = {
        "id": str(uuid.uuid4())[:8],
        "title": title,
        "description": description,
        "due_date": due_date,
        "priority": priority,
        "status": "open",
        "created_at": datetime.datetime.now().isoformat(),
    }
    tasks.append(task)
    _save(TASKS_FILE, tasks)
    return task

def list_tasks(status: str = "open") -> list:
    tasks = _load(TASKS_FILE)
    if status == "all":
        return tasks
    return [t for t in tasks if t["status"] == status]

def complete_task(task_id: str) -> dict:
    tasks = _load(TASKS_FILE)
    for t in tasks:
        if t["id"] == task_id:
            t["status"] = "done"
            t["completed_at"] = datetime.datetime.now().isoformat()
            _save(TASKS_FILE, tasks)
            return t
    return {"error": f"Task {task_id} not found"}

def delete_task(task_id: str) -> dict:
    tasks = _load(TASKS_FILE)
    tasks = [t for t in tasks if t["id"] != task_id]
    _save(TASKS_FILE, tasks)
    return {"deleted": task_id}


# ─────────────────────────────────────────────────────────────────────────────
#  CALENDAR / MEETINGS
# ─────────────────────────────────────────────────────────────────────────────

def schedule_meeting(title: str, date: str, time: str, attendees: str, duration_mins: int = 60, notes: str = "") -> dict:
    events = _load(CALENDAR_FILE)
    event = {
        "id": str(uuid.uuid4())[:8],
        "title": title,
        "date": date,
        "time": time,
        "duration_mins": duration_mins,
        "attendees": attendees,
        "notes": notes,
        "created_at": datetime.datetime.now().isoformat(),
    }
    events.append(event)
    _save(CALENDAR_FILE, events)
    return event

def list_meetings(date: str = "") -> list:
    events = _load(CALENDAR_FILE)
    if date:
        return [e for e in events if e.get("date", "").startswith(date)]
    # Default: upcoming (today onwards)
    today = datetime.date.today().isoformat()
    return [e for e in events if e.get("date", "") >= today]

def cancel_meeting(meeting_id: str) -> dict:
    events = _load(CALENDAR_FILE)
    events = [e for e in events if e["id"] != meeting_id]
    _save(CALENDAR_FILE, events)
    return {"cancelled": meeting_id}


# ─────────────────────────────────────────────────────────────────────────────
#  NOTES / DOCUMENTS
# ─────────────────────────────────────────────────────────────────────────────

def save_note(title: str, content: str, tags: str = "") -> dict:
    notes = _load(NOTES_FILE)
    note = {
        "id": str(uuid.uuid4())[:8],
        "title": title,
        "content": content,
        "tags": tags,
        "created_at": datetime.datetime.now().isoformat(),
    }
    notes.append(note)
    _save(NOTES_FILE, notes)
    return note

def search_notes(query: str) -> list:
    notes = _load(NOTES_FILE)
    q = query.lower()
    return [n for n in notes if q in n["title"].lower() or q in n["content"].lower() or q in n.get("tags","").lower()]

def list_notes() -> list:
    return _load(NOTES_FILE)


# ─────────────────────────────────────────────────────────────────────────────
#  DATA ANALYSIS (CSV / Excel)
# ─────────────────────────────────────────────────────────────────────────────

def analyze_data(file_content: str, filename: str, question: str = "") -> dict:
    """Parse CSV/Excel and return summary stats + answer to question."""
    try:
        if filename.endswith(".csv"):
            df = pd.read_csv(io.StringIO(file_content))
        elif filename.endswith((".xlsx", ".xls")):
            df = pd.read_excel(io.BytesIO(file_content.encode("latin1")))
        else:
            return {"error": "Unsupported file type. Use CSV or Excel."}

        summary = {
            "rows": len(df),
            "columns": list(df.columns),
            "dtypes": {c: str(t) for c, t in df.dtypes.items()},
            "numeric_summary": json.loads(df.describe().to_json()),
            "missing_values": df.isnull().sum().to_dict(),
            "sample": json.loads(df.head(5).to_json(orient="records")),
        }
        return summary
    except Exception as e:
        return {"error": str(e)}


# ─────────────────────────────────────────────────────────────────────────────
#  CONTACTS
# ─────────────────────────────────────────────────────────────────────────────

def add_contact(name: str, email: str, phone: str = "", company: str = "", notes: str = "") -> dict:
    contacts = _load(CONTACTS_FILE)
    contact = {
        "id": str(uuid.uuid4())[:8],
        "name": name,
        "email": email,
        "phone": phone,
        "company": company,
        "notes": notes,
        "created_at": datetime.datetime.now().isoformat(),
    }
    contacts.append(contact)
    _save(CONTACTS_FILE, contacts)
    return contact

def search_contacts(query: str) -> list:
    contacts = _load(CONTACTS_FILE)
    q = query.lower()
    return [c for c in contacts if q in c["name"].lower() or q in c["email"].lower() or q in c.get("company","").lower()]

def list_contacts() -> list:
    return _load(CONTACTS_FILE)


# ─────────────────────────────────────────────────────────────────────────────
#  Tool registry for Claude
# ─────────────────────────────────────────────────────────────────────────────

TOOL_DEFINITIONS = [
    {
        "name": "draft_email",
        "description": "Draft a professional email. Returns the draft for review before sending.",
        "input_schema": {
            "type": "object",
            "properties": {
                "to":      {"type": "string", "description": "Recipient name or email"},
                "subject": {"type": "string", "description": "Email subject"},
                "context": {"type": "string", "description": "What the email should say / purpose"},
                "tone":    {"type": "string", "description": "Tone: professional, friendly, formal, urgent", "enum": ["professional","friendly","formal","urgent"]},
            },
            "required": ["to", "subject", "context"],
        },
    },
    {
        "name": "send_email",
        "description": "Send an email via Gmail. Use this after drafting or when user confirms to send.",
        "input_schema": {
            "type": "object",
            "properties": {
                "to":      {"type": "string", "description": "Recipient email address"},
                "subject": {"type": "string", "description": "Email subject line"},
                "body":    {"type": "string", "description": "Full email body text"},
            },
            "required": ["to", "subject", "body"],
        },
    },
    {
        "name": "create_task",
        "description": "Create a new task or to-do item.",
        "input_schema": {
            "type": "object",
            "properties": {
                "title":       {"type": "string"},
                "description": {"type": "string"},
                "due_date":    {"type": "string", "description": "ISO date e.g. 2026-04-10"},
                "priority":    {"type": "string", "enum": ["low","medium","high"]},
            },
            "required": ["title"],
        },
    },
    {
        "name": "list_tasks",
        "description": "List tasks. Filter by status: open, done, or all.",
        "input_schema": {
            "type": "object",
            "properties": {
                "status": {"type": "string", "enum": ["open","done","all"]},
            },
        },
    },
    {
        "name": "complete_task",
        "description": "Mark a task as done.",
        "input_schema": {
            "type": "object",
            "properties": {"task_id": {"type": "string"}},
            "required": ["task_id"],
        },
    },
    {
        "name": "delete_task",
        "description": "Delete a task by ID.",
        "input_schema": {
            "type": "object",
            "properties": {"task_id": {"type": "string"}},
            "required": ["task_id"],
        },
    },
    {
        "name": "schedule_meeting",
        "description": "Schedule a meeting or event on the calendar.",
        "input_schema": {
            "type": "object",
            "properties": {
                "title":         {"type": "string"},
                "date":          {"type": "string", "description": "ISO date e.g. 2026-04-10"},
                "time":          {"type": "string", "description": "e.g. 14:00"},
                "attendees":     {"type": "string", "description": "Comma-separated names/emails"},
                "duration_mins": {"type": "integer"},
                "notes":         {"type": "string"},
            },
            "required": ["title", "date", "time", "attendees"],
        },
    },
    {
        "name": "list_meetings",
        "description": "List upcoming meetings. Optionally filter by date (YYYY-MM-DD).",
        "input_schema": {
            "type": "object",
            "properties": {
                "date": {"type": "string", "description": "Filter by date YYYY-MM-DD (optional)"},
            },
        },
    },
    {
        "name": "cancel_meeting",
        "description": "Cancel/delete a meeting by ID.",
        "input_schema": {
            "type": "object",
            "properties": {"meeting_id": {"type": "string"}},
            "required": ["meeting_id"],
        },
    },
    {
        "name": "save_note",
        "description": "Save a note, memo, or document.",
        "input_schema": {
            "type": "object",
            "properties": {
                "title":   {"type": "string"},
                "content": {"type": "string"},
                "tags":    {"type": "string", "description": "Comma-separated tags"},
            },
            "required": ["title", "content"],
        },
    },
    {
        "name": "search_notes",
        "description": "Search saved notes by keyword.",
        "input_schema": {
            "type": "object",
            "properties": {"query": {"type": "string"}},
            "required": ["query"],
        },
    },
    {
        "name": "list_notes",
        "description": "List all saved notes.",
        "input_schema": {"type": "object", "properties": {}},
    },
    {
        "name": "add_contact",
        "description": "Add a contact to the address book.",
        "input_schema": {
            "type": "object",
            "properties": {
                "name":    {"type": "string"},
                "email":   {"type": "string"},
                "phone":   {"type": "string"},
                "company": {"type": "string"},
                "notes":   {"type": "string"},
            },
            "required": ["name", "email"],
        },
    },
    {
        "name": "search_contacts",
        "description": "Search contacts by name, email, or company.",
        "input_schema": {
            "type": "object",
            "properties": {"query": {"type": "string"}},
            "required": ["query"],
        },
    },
    {
        "name": "list_contacts",
        "description": "List all contacts.",
        "input_schema": {"type": "object", "properties": {}},
    },
]

TOOL_MAP = {
    "draft_email":     draft_email,
    "send_email":      send_email,
    "create_task":     create_task,
    "list_tasks":      list_tasks,
    "complete_task":   complete_task,
    "delete_task":     delete_task,
    "schedule_meeting": schedule_meeting,
    "list_meetings":   list_meetings,
    "cancel_meeting":  cancel_meeting,
    "save_note":       save_note,
    "search_notes":    search_notes,
    "list_notes":      list_notes,
    "add_contact":     add_contact,
    "search_contacts": search_contacts,
    "list_contacts":   list_contacts,
}

def execute_tool(name: str, inputs: dict):
    fn = TOOL_MAP.get(name)
    if not fn:
        return {"error": f"Unknown tool: {name}"}
    return fn(**inputs)
