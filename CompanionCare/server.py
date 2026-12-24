"""
CompanionCare - FastAPI Backend Server
Serves the frontend and all API endpoints.
"""

import os
import logging
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from database import (
    init_db,
    add_task, get_all_tasks, update_task, delete_task, get_task,
    add_reminder, get_all_reminders, delete_reminder, dismiss_reminder, get_due_reminders,
    create_conversation, get_conversation, get_all_conversations,
    rename_conversation, delete_conversation,
    add_chat_message, get_conversation_messages, delete_conversation_messages,
)
from brain import get_ai_reply, check_ollama, get_or_create_history, clear_history, parse_datetime_nlp

# ─── Logging ───────────────────────────────────────────────────
logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
log = logging.getLogger("companioncare")


# ─── Lifespan ──────────────────────────────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI):
    log.info("CompanionCare starting up…")
    init_db()
    log.info("Database initialized.")
    yield
    log.info("CompanionCare shutting down.")


# ─── App ───────────────────────────────────────────────────────
app = FastAPI(title="CompanionCare", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Serve static files (frontend)
STATIC_DIR = os.path.join(os.path.dirname(__file__), "static")
os.makedirs(STATIC_DIR, exist_ok=True)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


# ─── Pydantic models ───────────────────────────────────────────

class ChatRequest(BaseModel):
    message: str
    conversation_id: Optional[int] = None


class TaskCreate(BaseModel):
    title: str
    description: Optional[str] = ""
    due_date: Optional[str] = None


class TaskUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    due_date: Optional[str] = None
    status: Optional[str] = None


class ReminderCreate(BaseModel):
    task: str
    datetime_str: str  # natural language OR ISO "YYYY-MM-DD HH:MM"


class ReminderUpdate(BaseModel):
    task: Optional[str] = None
    datetime_str: Optional[str] = None


# ─── Root ──────────────────────────────────────────────────────

@app.get("/", response_class=HTMLResponse)
async def root():
    index = os.path.join(STATIC_DIR, "index.html")
    if os.path.exists(index):
        with open(index, encoding="utf-8") as f:
            return f.read()
    return "<h1>CompanionCare</h1><p>Frontend not found. Place index.html in /static/</p>"


# ─── Health / Ollama ───────────────────────────────────────────

@app.get("/api/health")
async def health():
    return {"status": "ok"}


@app.get("/api/ollama/status")
async def ollama_status():
    return check_ollama()


# ─── Chat ──────────────────────────────────────────────────────

@app.post("/api/chat")
async def chat(req: ChatRequest):
    if not req.message.strip():
        raise HTTPException(status_code=400, detail="Message cannot be empty.")

    # Get or create conversation
    cid = req.conversation_id
    if not cid:
        convo = create_conversation("New Chat")
        cid = convo["id"]
    else:
        convo = get_conversation(cid)
        if not convo:
            raise HTTPException(status_code=404, detail="Conversation not found.")

    # Persist user message
    add_chat_message(cid, "user", req.message)

    result = get_ai_reply(req.message, conversation_id=cid)

    # Auto-execute actions returned by the LLM
    action_result = None
    action = result.get("action")

    if action:
        action_type = action.get("type")
        log.info("LLM action: %s", action)

        try:
            if action_type == "add_task":
                task = add_task(
                    title=action.get("title", "Untitled task"),
                    description=action.get("description", ""),
                    due_date=action.get("due_date"),
                )
                action_result = {"type": "add_task", "task": task}

            elif action_type == "list_tasks":
                tasks = get_all_tasks()
                action_result = {"type": "list_tasks", "tasks": tasks}

            elif action_type == "complete_task":
                hint = action.get("title_hint", "").lower()
                tasks = get_all_tasks()
                matched = next(
                    (t for t in tasks if hint in t["title"].lower() and t["status"] != "completed"),
                    None,
                )
                if matched:
                    updated = update_task(matched["id"], status="completed")
                    action_result = {"type": "complete_task", "task": updated}
                else:
                    action_result = {"type": "complete_task", "error": "Task not found"}

            elif action_type == "delete_task":
                hint = action.get("title_hint", "").lower()
                tasks = get_all_tasks()
                matched = next(
                    (t for t in tasks if hint in t["title"].lower()), None
                )
                if matched:
                    delete_task(matched["id"])
                    action_result = {"type": "delete_task", "deleted_id": matched["id"]}
                else:
                    action_result = {"type": "delete_task", "error": "Task not found"}

            elif action_type == "add_reminder":
                raw_dt = action.get("datetime", "")
                # If already in ISO format, use directly; else try NLP parse
                import re as _re
                if _re.match(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}", raw_dt):
                    parsed_dt = raw_dt
                else:
                    parsed_dt = parse_datetime_nlp(raw_dt)

                if not parsed_dt:
                    action_result = {
                        "type": "add_reminder",
                        "error": "Could not parse datetime: " + raw_dt,
                    }
                else:
                    reminder = add_reminder(action.get("task", "Reminder"), parsed_dt)
                    action_result = {"type": "add_reminder", "reminder": reminder}

            elif action_type == "list_reminders":
                reminders = get_all_reminders()
                action_result = {"type": "list_reminders", "reminders": reminders}

        except Exception as e:
            log.error("Action execution error: %s", e)
            action_result = {"type": action_type, "error": str(e)}

    # Auto-name conversation from first user message
    if convo and convo["title"] == "New Chat" and req.message:
        short_title = req.message.strip()[:45]
        rename_conversation(cid, short_title)

    # Persist assistant reply
    add_chat_message(cid, "assistant", result["reply"])

    return {
        "reply": result["reply"],
        "action": action,
        "action_result": action_result,
        "conversation_id": cid,
    }


@app.post("/api/chat/clear")
async def clear_chat(conversation_id: Optional[int] = None):
    if conversation_id:
        clear_history(conversation_id)
        delete_conversation_messages(conversation_id)
    else:
        clear_history(None)
    return {"status": "ok"}


# ─── Conversations ─────────────────────────────────────────────

@app.get("/api/conversations")
async def list_conversations():
    return get_all_conversations()


@app.post("/api/conversations", status_code=201)
async def new_conversation():
    return create_conversation("New Chat")


@app.get("/api/conversations/{cid}")
async def get_convo(cid: int):
    convo = get_conversation(cid)
    if not convo:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    return convo


@app.get("/api/conversations/{cid}/messages")
async def get_messages(cid: int):
    return get_conversation_messages(cid)


@app.patch("/api/conversations/{cid}")
async def rename_convo(cid: int, body: dict):
    title = body.get("title", "").strip()
    if not title:
        raise HTTPException(status_code=400, detail="Title required.")
    convo = rename_conversation(cid, title)
    if not convo:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    return convo


@app.delete("/api/conversations/{cid}", status_code=204)
async def remove_conversation(cid: int):
    clear_history(cid)
    if not delete_conversation(cid):
        raise HTTPException(status_code=404, detail="Conversation not found.")


# ─── Tasks ─────────────────────────────────────────────────────

@app.get("/api/tasks")
async def list_tasks():
    return get_all_tasks()


@app.post("/api/tasks", status_code=201)
async def create_task(req: TaskCreate):
    task = add_task(req.title, req.description or "", req.due_date)
    return task


@app.get("/api/tasks/{task_id}")
async def read_task(task_id: int):
    task = get_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found.")
    return task


@app.patch("/api/tasks/{task_id}")
async def patch_task(task_id: int, req: TaskUpdate):
    task = get_task(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found.")
    updates = req.model_dump(exclude_none=True)
    updated = update_task(task_id, **updates)
    return updated


@app.delete("/api/tasks/{task_id}", status_code=204)
async def remove_task(task_id: int):
    if not delete_task(task_id):
        raise HTTPException(status_code=404, detail="Task not found.")


# ─── Reminders ─────────────────────────────────────────────────

@app.get("/api/reminders")
async def list_reminders():
    return get_all_reminders()


@app.post("/api/reminders", status_code=201)
async def create_reminder(req: ReminderCreate):
    parsed = parse_datetime_nlp(req.datetime_str)
    if not parsed:
        raise HTTPException(status_code=422, detail="Could not parse the date/time. Please use a clearer format.")
    reminder = add_reminder(req.task, parsed)
    return reminder


@app.patch("/api/reminders/{rid}/dismiss")
async def dismiss(rid: int):
    if not dismiss_reminder(rid):
        raise HTTPException(status_code=404, detail="Reminder not found.")
    return {"status": "dismissed"}


@app.delete("/api/reminders/{rid}", status_code=204)
async def remove_reminder(rid: int):
    if not delete_reminder(rid):
        raise HTTPException(status_code=404, detail="Reminder not found.")


@app.get("/api/reminders/due")
async def due_reminders():
    return get_due_reminders()
