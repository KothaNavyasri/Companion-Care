import sqlite3
from datetime import datetime
import re

# ---------------- DATABASE INIT ----------------

def init_db():
    conn = sqlite3.connect("database.db")
    c = conn.cursor()

    c.execute("""
        CREATE TABLE IF NOT EXISTS reminders(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            task TEXT,
            datetime TEXT
        )
    """)

    conn.commit()
    conn.close()


# ---------------- SMART DATETIME PARSER ----------------

def parse_datetime(user_input):
    try:
        user_input = user_input.lower().strip()
        user_input = user_input.replace(".", "")
        user_input = user_input.replace("p m", "pm")
        user_input = user_input.replace("a m", "am")

        # Try multiple formats

        possible_formats = [
            "%d %B %Y %I %M %p",
            "%d %B %Y %I:%M %p",
            "%d/%m/%Y %I:%M %p",
            "%d/%m/%Y %I %p",
            "%B %d %Y %I:%M %p",
            "%B %d %Y %I %p",
            "%I %M %p",
            "%I:%M %p",
            "%I %p"
        ]

        for fmt in possible_formats:
            try:
                parsed = datetime.strptime(user_input, fmt)

                # If no date provided → use today
                if parsed.year == 1900:
                    now = datetime.now()
                    parsed = parsed.replace(
                        year=now.year,
                        month=now.month,
                        day=now.day
                    )

                return parsed.strftime("%Y-%m-%d %H:%M")

            except:
                continue

        return None

    except:
        return None


# ---------------- ADD REMINDER ----------------

def add_reminder(task, datetime_input):
    parsed_datetime = parse_datetime(datetime_input)

    if parsed_datetime is None:
        return False

    conn = sqlite3.connect("database.db")
    c = conn.cursor()

    c.execute("INSERT INTO reminders (task, datetime) VALUES (?, ?)",
              (task, parsed_datetime))

    conn.commit()
    conn.close()
    return True


# ---------------- GET ALL REMINDERS ----------------

def get_all_reminders():
    conn = sqlite3.connect("database.db")
    c = conn.cursor()

    c.execute("SELECT id, task, datetime FROM reminders")
    reminders = c.fetchall()

    conn.close()
    return reminders


# ---------------- DELETE REMINDER ----------------

def delete_reminder(reminder_id):
    conn = sqlite3.connect("database.db")
    c = conn.cursor()

    c.execute("DELETE FROM reminders WHERE id=?", (reminder_id,))
    conn.commit()
    conn.close()


def clear_reminders():
    conn = sqlite3.connect("database.db")
    c = conn.cursor()

    c.execute("DELETE FROM reminders")
    conn.commit()
    conn.close()


# ---------------- CHECK REMINDERS ----------------

def check_reminders():
    conn = sqlite3.connect("database.db")
    c = conn.cursor()

    now = datetime.now().strftime("%Y-%m-%d %H:%M")

    c.execute("SELECT id, task FROM reminders WHERE datetime=?", (now,))
    reminders = c.fetchall()

    conn.close()
    return reminders