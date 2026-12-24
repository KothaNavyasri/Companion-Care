# ---------------- CompanionCare Main App ----------------

from brain import get_ai_reply, set_language
from voice import listen, speak, set_listen_language
from reminder import (
    init_db,
    add_reminder,
    check_reminders,
    get_all_reminders,
    delete_reminder,
    clear_reminders
)

# Initialize database
init_db()

print("\n========== CompanionCare Setup ==========\n")

# Language selection
language = input("Choose language (english / hindi / telugu): ").strip().lower()

# Configure language systems
set_language(language)
set_listen_language(language)

print("\n🤖 Assistant: Voice configured successfully.")
try:
    speak("Voice configured successfully.")
except:
    pass

print("\n🤖 Assistant: You can start talking now.")
try:
    speak("You can start talking now.")
except:
    pass

print("\n=========================================\n")

# 🔊 Startup voice test
try:
    speak("Companion care assistant is now active.")
except:
    pass


# ---------------- MAIN LOOP ----------------
while True:

    # 🔔 Check reminders every loop
    reminders = check_reminders()

    if reminders:
        for r in reminders:
            reminder_text = f"Reminder: {r[1]}"
            print(f"\n🔔 {reminder_text}")
            try:
                speak(reminder_text)
            except:
                pass

    # 🎤 Listen to user
    user_input = listen()

    if not user_input:
        continue

    print(f"\n🧑 You: {user_input}")

    # 🚪 Exit command
    if any(word in user_input for word in ["exit", "bye", "stop", "goodbye"]):
        print("\n🤖 Assistant: Goodbye. Take care.")
        try:
            speak("Goodbye. Take care.")
        except:
            pass
        break

    # ➕ ADD REMINDER
    if "remind me" in user_input:

        speak("What should I remind you?")
        task = listen()

        if not task:
            speak("I could not hear the task.")
            continue

        print("\n📝 Task:", task)

        speak("Tell me the date and time. For example, 25 December 8 PM")
        datetime_input = listen()

        if not datetime_input:
            speak("I could not hear the time.")
            continue

        print("📅 DateTime:", datetime_input)

        success = add_reminder(task, datetime_input)

        if success:
            print("\n🤖 Assistant: Reminder saved successfully.")
            speak("Reminder saved successfully.")
        else:
            print("\n🤖 Assistant: Invalid date or time format.")
            speak("Invalid date or time format.")

        continue

    # 📋 SHOW REMINDERS
    if "show my reminders" in user_input:

        reminders = get_all_reminders()

        if not reminders:
            print("\n🤖 Assistant: You have no reminders.")
            speak("You have no reminders.")

        else:
            print("\n📋 Your Reminders:")

            for r in reminders:
                message = f"Reminder {r[0]}: {r[1]} at {r[2]}"
                print(message)
                speak(message)

        continue

    # ❌ DELETE REMINDER
    if "delete reminder" in user_input:

        speak("Tell me the reminder number.")
        rid = listen()

        try:
            rid = int(rid)
            delete_reminder(rid)

            print("\n🤖 Assistant: Reminder deleted.")
            speak("Reminder deleted.")

        except:
            print("\n🤖 Assistant: Invalid reminder number.")
            speak("Invalid reminder number.")

        continue

    # 🗑 CLEAR ALL REMINDERS
    if "clear all reminders" in user_input:

        clear_reminders()

        print("\n🤖 Assistant: All reminders cleared.")
        speak("All reminders cleared.")

        continue

    # 🤖 NORMAL AI CONVERSATION
    reply = get_ai_reply(user_input)

    print("\n" + "="*60)
    print("🤖 Assistant:")
    print(reply)
    print("="*60 + "\n")

    try:
        speak(reply)
    except:
        pass