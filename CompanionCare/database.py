"""
CompanionCare - Unified Database Module
Handles SQLite persistence for tasks and reminders.
"""

import sqlite3
import os
from datetime import datetime

DB_PATH = os.path.join(os.path.dirname(__file__), "database.db")


def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """Create all tables if they don't exist."""
    conn = get_conn()
    c = conn.cursor()

    # Reminders table — keep existing schema, add dismissed column
    c.execute("""
        CREATE TABLE IF NOT EXISTS reminders (
            id        INTEGER PRIMARY KEY AUTOINCREMENT,
            task      TEXT    NOT NULL,
            datetime  TEXT    NOT NULL,
            dismissed INTEGER NOT NULL DEFAULT 0
        )
    """)

    # Add dismissed column if upgrading from old schema
    try:
        c.execute("ALTER TABLE reminders ADD COLUMN dismissed INTEGER NOT NULL DEFAULT 0")
    except sqlite3.OperationalError:
        pass  # Column already exists

    # Tasks table
    c.execute("""
        CREATE TABLE IF NOT EXISTS tasks (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            title       TEXT    NOT NULL,
            description TEXT    DEFAULT '',
            due_date    TEXT    DEFAULT NULL,
            status      TEXT    NOT NULL DEFAULT 'pending',
            created_at  TEXT    NOT NULL
        )
    """)

    # Conversations table (ChatGPT-style sessions)
    c.execute("""
        CREATE TABLE IF NOT EXISTS conversations (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            title      TEXT    NOT NULL DEFAULT 'New Chat',
            created_at TEXT    NOT NULL,
            updated_at TEXT    NOT NULL
        )
    """)

    # Chat messages table (persistent per-conversation history)
    c.execute("""
        CREATE TABLE IF NOT EXISTS chat_messages (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            conversation_id INTEGER NOT NULL,
            role            TEXT    NOT NULL,
            content         TEXT    NOT NULL,
            created_at      TEXT    NOT NULL,
            FOREIGN KEY(conversation_id) REFERENCES conversations(id) ON DELETE CASCADE
        )
    """)

    conn.commit()
    conn.close()


# ─────────────────────── CONVERSATIONS ───────────────────────────

def create_conversation(title: str = "New Chat") -> dict:
    conn = get_conn()
    c = conn.cursor()
    now = datetime.now().isoformat(timespec="seconds")
    c.execute(
        "INSERT INTO conversations (title, created_at, updated_at) VALUES (?,?,?)",
        (title, now, now),
    )
    conn.commit()
    cid = c.lastrowid
    conn.close()
    return get_conversation(cid)


def get_conversation(cid: int) -> dict | None:
    conn = get_conn()
    c = conn.cursor()
    c.execute("SELECT * FROM conversations WHERE id=?", (cid,))
    row = c.fetchone()
    conn.close()
    return dict(row) if row else None


def get_all_conversations() -> list:
    conn = get_conn()
    c = conn.cursor()
    c.execute("SELECT * FROM conversations ORDER BY updated_at DESC")
    rows = c.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def rename_conversation(cid: int, title: str) -> dict | None:
    now = datetime.now().isoformat(timespec="seconds")
    conn = get_conn()
    conn.execute(
        "UPDATE conversations SET title=?, updated_at=? WHERE id=?",
        (title, now, cid),
    )
    conn.commit()
    conn.close()
    return get_conversation(cid)


def delete_conversation(cid: int) -> bool:
    conn = get_conn()
    cur = conn.execute("DELETE FROM conversations WHERE id=?", (cid,))
    conn.commit()
    conn.close()
    return cur.rowcount > 0


def touch_conversation(cid: int):
    """Update updated_at timestamp (called when a new message is added)."""
    now = datetime.now().isoformat(timespec="seconds")
    conn = get_conn()
    conn.execute("UPDATE conversations SET updated_at=? WHERE id=?", (now, cid))
    conn.commit()
    conn.close()


# ─────────────────────── CHAT MESSAGES ────────────────────────────

def add_chat_message(conversation_id: int, role: str, content: str) -> dict:
    conn = get_conn()
    c = conn.cursor()
    now = datetime.now().isoformat(timespec="seconds")
    c.execute(
        "INSERT INTO chat_messages (conversation_id, role, content, created_at) VALUES (?,?,?,?)",
        (conversation_id, role, content, now),
    )
    conn.commit()
    mid = c.lastrowid
    touch_conversation(conversation_id)
    conn.close()
    return {"id": mid, "conversation_id": conversation_id, "role": role,
            "content": content, "created_at": now}


def get_conversation_messages(cid: int) -> list:
    conn = get_conn()
    c = conn.cursor()
    c.execute(
        "SELECT * FROM chat_messages WHERE conversation_id=? ORDER BY created_at ASC",
        (cid,),
    )
    rows = c.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def delete_conversation_messages(cid: int):
    conn = get_conn()
    conn.execute("DELETE FROM chat_messages WHERE conversation_id=?", (cid,))
    conn.commit()
    conn.close()


# ─────────────────────────── TASKS ────────────────────────────

def add_task(title: str, description: str = "", due_date: str = None):
    conn = get_conn()
    c = conn.cursor()
    now = datetime.now().isoformat(timespec="seconds")
    c.execute(
        "INSERT INTO tasks (title, description, due_date, status, created_at) VALUES (?,?,?,?,?)",
        (title, description, due_date, "pending", now),
    )
    conn.commit()
    task_id = c.lastrowid
    conn.close()
    return get_task(task_id)


def get_task(task_id: int):
    conn = get_conn()
    c = conn.cursor()
    c.execute("SELECT * FROM tasks WHERE id=?", (task_id,))
    row = c.fetchone()
    conn.close()
    return dict(row) if row else None


def get_all_tasks():
    conn = get_conn()
    c = conn.cursor()
    c.execute("SELECT * FROM tasks ORDER BY created_at DESC")
    rows = c.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def update_task(task_id: int, **kwargs):
    allowed = {"title", "description", "due_date", "status"}
    fields = {k: v for k, v in kwargs.items() if k in allowed}
    if not fields:
        return get_task(task_id)
    set_clause = ", ".join(f"{k}=?" for k in fields)
    values = list(fields.values()) + [task_id]
    conn = get_conn()
    conn.execute(f"UPDATE tasks SET {set_clause} WHERE id=?", values)
    conn.commit()
    conn.close()
    return get_task(task_id)


def delete_task(task_id: int):
    conn = get_conn()
    cur = conn.execute("DELETE FROM tasks WHERE id=?", (task_id,))
    conn.commit()
    conn.close()
    return cur.rowcount > 0


# ──────────────────────────── REMINDERS ───────────────────────

def add_reminder(task: str, dt_str: str):
    conn = get_conn()
    c = conn.cursor()
    c.execute(
        "INSERT INTO reminders (task, datetime, dismissed) VALUES (?,?,0)",
        (task, dt_str),
    )
    conn.commit()
    rid = c.lastrowid
    conn.close()
    return get_reminder(rid)


def get_reminder(rid: int):
    conn = get_conn()
    c = conn.cursor()
    c.execute("SELECT * FROM reminders WHERE id=?", (rid,))
    row = c.fetchone()
    conn.close()
    return dict(row) if row else None


def get_all_reminders():
    conn = get_conn()
    c = conn.cursor()
    c.execute("SELECT * FROM reminders ORDER BY datetime ASC")
    rows = c.fetchall()
    conn.close()
    return [dict(r) for r in rows]


def dismiss_reminder(rid: int):
    conn = get_conn()
    cur = conn.execute("UPDATE reminders SET dismissed=1 WHERE id=?", (rid,))
    conn.commit()
    conn.close()
    return cur.rowcount > 0


def delete_reminder(rid: int):
    conn = get_conn()
    cur = conn.execute("DELETE FROM reminders WHERE id=?", (rid,))
    conn.commit()
    conn.close()
    return cur.rowcount > 0


def get_due_reminders():
    """Return undismissed reminders whose datetime <= now."""
    conn = get_conn()
    c = conn.cursor()
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    c.execute(
        "SELECT * FROM reminders WHERE dismissed=0 AND datetime<=?", (now,)
    )
    rows = c.fetchall()
    conn.close()
    return [dict(r) for r in rows]
