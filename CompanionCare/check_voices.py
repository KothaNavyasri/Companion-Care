import pyttsx3

engine = pyttsx3.init()
voices = engine.getProperty('voices')

print("Available Voices:\n")

for i, v in enumerate(voices):
    print(i, "-", v.name)