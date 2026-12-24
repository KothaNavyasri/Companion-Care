import pyttsx3

engine = pyttsx3.init()

voices = engine.getProperty('voices')

for i, v in enumerate(voices):
    print(i, v.id)

engine.setProperty('voice', voices[0].id)

engine.say("Hello. This is a voice test.")
engine.runAndWait()