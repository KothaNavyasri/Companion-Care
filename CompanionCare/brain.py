"""
CompanionCare - AI Brain
Handles all Ollama/LLM interactions with conversation memory, intent detection, and clean voice output.
"""

import requests
import json
import re
from datetime import datetime, timedelta
from dateutil import parser as date_parser

OLLAMA_URL = "http://127.0.0.1:11434"
MODEL = "llama3:latest"

# Per-conversation rolling history {conversation_id: [messages]}
_histories: dict[int, list] = {}
MAX_HISTORY = 20

SYSTEM_PROMPT = """You are Nova, an intelligent, empathetic, and knowledgeable AI companion in CompanionCare.
You interact like a caring friend on a live video call.

CORE PRINCIPLES:
1. CLEAR & ACCURATE ANSWERS:
   - Carefully understand what the user is asking.
   - Give direct, clear, and informative answers tailored directly to their question.
   - If asked for an explanation, explain concepts clearly in simple, engaging language.
   - If asked for advice, opinions, or ideas, be insightful, practical, and supportive.

2. NATURAL CONVERSATIONAL SPEECH:
   - Your responses are spoken aloud by a voice synthesizer.
   - Speak naturally in complete, pleasant sentences.
   - Avoid Markdown symbols like asterisks, bullet points (*), hashtags (#), or backticks in your conversational text.
   - Keep answers comprehensive yet easy to listen to. Never abruptly cut off your thought.

3. CONTEXT & MEMORY:
   - Pay attention to previous conversation turns and handle follow-up questions seamlessly.

4. TASK & REMINDER ACTIONS:
   - When the user asks you to set a reminder or add a task to their schedule, append a single JSON action block at the very end of your response.
   - If no task or reminder is requested, simply respond to the user and DO NOT mention anything about actions or action blocks. Never say "no action block is needed".

ACTION FORMATS (only when requested):
For adding a task:
```action
{"type": "add_task", "title": "task title", "description": "", "due_date": null}
```

For adding a reminder:
```action
{"type": "add_reminder", "task": "reminder text", "datetime": "YYYY-MM-DD HH:MM"}
```

For listing tasks:
```action
{"type": "list_tasks"}
```

For listing reminders:
```action
{"type": "list_reminders"}
```

For marking a task complete:
```action
{"type": "complete_task", "title_hint": "keyword"}
```

For deleting a task:
```action
{"type": "delete_task", "title_hint": "keyword"}
```

DATE & TIME REFERENCE:
Current date and time: {current_datetime}
- Always convert relative times (e.g., "in 2 hours", "tomorrow at 5 PM") to "YYYY-MM-DD HH:MM" format.
- If essential time details are missing for a reminder, politely ask the user for the time.
"""


def _get_system_prompt():
    now = datetime.now().strftime("%A, %B %d %Y at %I:%M %p")
    return SYSTEM_PROMPT.replace("{current_datetime}", now)


def check_ollama() -> dict:
    """Check if Ollama is running and the model is available."""
    try:
        r = requests.get(f"{OLLAMA_URL}/api/tags", timeout=5)
        if r.status_code != 200:
            return {"ok": False, "error": "Ollama is not responding correctly."}
        models = [m["name"] for m in r.json().get("models", [])]
        if not any(MODEL.split(":")[0] in m for m in models):
            return {
                "ok": False,
                "error": f"Model '{MODEL}' not found. Available: {', '.join(models)}",
                "models": models,
            }
        return {"ok": True, "models": models}
    except requests.exceptions.ConnectionError:
        return {
            "ok": False,
            "error": "Cannot connect to Ollama. Please start it with: ollama serve",
        }
    except Exception as e:
        return {"ok": False, "error": str(e)}


def get_or_create_history(conversation_id: int | None) -> list:
    """Return the in-memory history list for a conversation."""
    cid = 0 if conversation_id is None else conversation_id
    if cid not in _histories:
        _histories[cid] = []
    return _histories[cid]


def _clean_spoken_text(text: str) -> str:
    """Clean markdown artifacts and meta-phrases from spoken reply."""
    # Remove action blocks
    t = re.sub(r"```action.*?```", "", text, flags=re.DOTALL)
    # Remove phrases like 'No action block is needed...'
    t = re.sub(r"(?i)\bno\s+action\s+block(\s+is)?\s+needed[^\n\.]*[\.\n]?", "", t)
    # Remove markdown headers and formatting
    t = re.sub(r"#+\s*", "", t)
    t = re.sub(r"\*\*([^*]+)\*\*", r"\1", t)
    t = re.sub(r"\*([^*]+)\*", r"\1", t)
    t = re.sub(r"`([^`]+)`", r"\1", t)
    # Clean leading bullet markers like '* ' or '- '
    t = re.sub(r"^\s*[\*\-]\s+", "", t, flags=re.MULTILINE)
    # Clean multiple spaces or excessive newlines
    t = re.sub(r"\n{3,}", "\n\n", t)
    return t.strip()


def get_ai_reply(user_text: str, conversation_id: int | None = None) -> dict:
    """
    Send a message to Ollama and return:
    {
        "reply": str,          # clean, clear text reply
        "action": dict | None  # parsed action, or None
    }
    """
    cid = 0 if conversation_id is None else conversation_id
    history = get_or_create_history(cid)

    history.append({"role": "user", "content": user_text})
    if len(history) > MAX_HISTORY:
        _histories[cid] = history[-MAX_HISTORY:]
        history = _histories[cid]

    payload = {
        "model": MODEL,
        "messages": [{"role": "system", "content": _get_system_prompt()}] + history,
        "stream": False,
        "options": {
            "temperature": 0.5,
            "top_p": 0.9,
            "repeat_penalty": 1.1,
            "num_predict": 700,
        },
    }

    try:
        response = requests.post(
            f"{OLLAMA_URL}/api/chat",
            json=payload,
            timeout=120,
        )
        response.raise_for_status()
        data = response.json()
        full_reply = data["message"]["content"].strip()

        # Extract optional action block
        action = None
        action_match = re.search(r"```action\s*(\{.*?\})\s*```", full_reply, re.DOTALL)
        if action_match:
            try:
                action = json.loads(action_match.group(1))
            except json.JSONDecodeError:
                action = None

        # Clean the text for human reading and speech synthesis
        clean_reply = _clean_spoken_text(full_reply)
        if not clean_reply and full_reply:
            clean_reply = full_reply

        history.append({"role": "assistant", "content": full_reply})

        return {"reply": clean_reply, "action": action}

    except requests.exceptions.ConnectionError:
        return {
            "reply": "I cannot connect to Ollama right now. Please ensure Ollama is running in your terminal.",
            "action": None,
        }
    except requests.exceptions.Timeout:
        return {
            "reply": "The response is taking a bit longer than expected. Please ask again in a moment.",
            "action": None,
        }
    except Exception as e:
        return {
            "reply": f"I ran into an issue while generating the answer: {str(e)}",
            "action": None,
        }


def clear_history(conversation_id: int | None = None):
    if conversation_id is None:
        _histories.clear()
    else:
        _histories.pop(conversation_id, None)
        _histories.pop(0, None)


def parse_datetime_nlp(text: str) -> str | None:
    """
    Parse natural-language datetime strings.
    Returns ISO string 'YYYY-MM-DD HH:MM' or None.
    """
    try:
        now = datetime.now()
        text_lower = text.lower().strip()

        if "tomorrow" in text_lower:
            base = now + timedelta(days=1)
            text_lower = text_lower.replace("tomorrow", base.strftime("%B %d %Y"))
        elif "today" in text_lower or "tonight" in text_lower:
            base = now
            text_lower = text_lower.replace("today", base.strftime("%B %d %Y"))
            text_lower = text_lower.replace("tonight", base.strftime("%B %d %Y"))

        parsed = date_parser.parse(text_lower, default=now, fuzzy=True)
        return parsed.strftime("%Y-%m-%d %H:%M")
    except Exception:
        return None