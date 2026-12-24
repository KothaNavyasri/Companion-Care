import asyncio
import edge_tts
import os
import winsound

VOICES = {
    "english_female": "en-US-JennyNeural",
    "english_male": "en-US-GuyNeural",
    "hindi_female": "hi-IN-SwaraNeural",
    "hindi_male": "hi-IN-MadhurNeural",
    "telugu_female": "te-IN-ShrutiNeural",
    "telugu_male": "te-IN-MohanNeural"
}

current_voice = VOICES["english_female"]

def set_voice(language, gender):
    global current_voice
    key = f"{language}_{gender}"
    if key in VOICES:
        current_voice = VOICES[key]
        print("Voice changed to:", key)

async def speak_async(text):
    filename = "voice.wav"

    communicate = edge_tts.Communicate(text, current_voice, rate="+10%")
    await communicate.save(filename)

    # Play using Windows native audio system
    winsound.PlaySound(filename, winsound.SND_FILENAME)

    try:
        os.remove(filename)
    except:
        pass

def speak(text):
    asyncio.run(speak_async(text))