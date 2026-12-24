import speech_recognition as sr
import pyttsx3
import threading

# Initialize recognizer
recognizer = sr.Recognizer()

# Initialize speech engine
engine = pyttsx3.init('sapi5')

voices = engine.getProperty('voices')
engine.setProperty('voice', voices[0].id)

engine.setProperty('rate', 170)
engine.setProperty('volume', 1)

current_lang = "en-IN"


# ---------- SET LISTEN LANGUAGE ----------
def set_listen_language(lang):

    global current_lang

    if lang.lower() == "english":
        current_lang = "en-IN"

    elif lang.lower() == "hindi":
        current_lang = "hi-IN"

    elif lang.lower() == "telugu":
        current_lang = "te-IN"

    else:
        current_lang = "en-IN"


# ---------- SPEECH THREAD ----------
def _speak(text):
    engine.say(text)
    engine.runAndWait()


# ---------- SPEAK FUNCTION ----------
def speak(text):

    print("🤖 Assistant:", text)

    try:
        t = threading.Thread(target=_speak, args=(text,))
        t.start()
    except Exception as e:
        print("Speech Error:", e)


# ---------- LISTEN FUNCTION ----------
def listen():

    with sr.Microphone() as source:

        print("🎤 Listening...")

        recognizer.adjust_for_ambient_noise(source, duration=1)

        try:
            audio = recognizer.listen(source, timeout=5)

            text = recognizer.recognize_google(audio, language=current_lang)

            print("🧑 You:", text)

            return text.lower()

        except sr.UnknownValueError:
            print("❌ Sorry, I did not understand.")
            return ""

        except sr.WaitTimeoutError:
            return ""

        except Exception as e:
            print("Speech Error:", e)
            return ""