# print('helo')
#
# import sounddevice as sd
# import soundfile as sf
# import speech_recognition as sr
#
# MIC_INDEX = 1
# SAMPLE_RATE = 16000
# DURATION = 5
#
# print("🎙️ F.R.I.D.A.Y: Listening...")
#
# audio = sd.rec(
#     int(DURATION * SAMPLE_RATE),
#     samplerate=SAMPLE_RATE,
#     channels=1,
#     dtype="float32",
#     device=MIC_INDEX
# )
#
#
# sd.wait()
#
# sf.write("voice.wav", audio, SAMPLE_RATE)
#
# recognizer = sr.Recognizer()
#
# with sr.AudioFile("voice.wav") as source:
#     recorded_audio = recognizer.record(source)
#
# print("🧠 F.R.I.D.A.Y: Processing...")
#
# try:
#     text = recognizer.recognize_google(recorded_audio)
#
#     print("YOU:", text)
#
# except sr.UnknownValueError:
#     print("F.R.I.D.A.Y: Sorry, I couldn't understand you.")
#
# except sr.RequestError as error:
#     print("F.R.I.D.A.Y: Speech service error:", error)

import tkinter as tk
from tkinter.scrolledtext import ScrolledText
from PIL import Image, ImageTk, ImageSequence
import requests
from io import BytesIO
import datetime
import webbrowser
import threading

import sounddevice as sd
import soundfile as sf
import speech_recognition as sr
import pyttsx3

# -------------------- SETTINGS --------------------

GIF_URL = "https://i.pinimg.com/originals/2e/7e/7c/2e7e7c7eed6cf07b08285139ae987827.gif"

MIC_INDEX = 1          # Your microphone index
SAMPLE_RATE = 16000
DURATION = 5

# -------------------- SPEECH --------------------

engine = pyttsx3.init()
engine.setProperty("rate", 175)

def speak(text):
    engine.say(text)
    engine.runAndWait()

# -------------------- WINDOW --------------------

root = tk.Tk()
root.title("F.R.I.D.A.Y AI")
root.geometry("1000x700")
root.resizable(False, False)

# -------------------- GIF BACKGROUND --------------------

response = requests.get("https://i.pinimg.com/originals/2e/7e/7c/2e7e7c7eed6cf07b08285139ae987827.gif")
gif = Image.open(BytesIO(response.content))

frames = []
for frame in ImageSequence.Iterator(gif):
    frame = frame.resize((1000,700))
    frames.append(ImageTk.PhotoImage(frame))

bg = tk.Label(root)
bg.place(x=0, y=0, relwidth=1, relheight=1)

def animate(i=0):
    bg.config(image=frames[i])
    root.after(45, animate, (i+1) % len(frames))

animate()

# -------------------- TITLE --------------------

title = tk.Label(
    root,
    text="F.R.I.D.A.Y AI SYSTEM",
    font=("Consolas",26,"bold"),
    fg="#00F7FF",
    bg="black"
)
title.place(relx=0.5, y=20, anchor="n")

clock = tk.Label(
    root,
    font=("Consolas",14),
    fg="cyan",
    bg="black"
)
clock.place(x=860, y=25)

def update_clock():
    clock.config(text=datetime.datetime.now().strftime("%H:%M:%S"))
    root.after(1000, update_clock)

update_clock()

# -------------------- PANEL --------------------

panel = tk.Frame(root, bg="#050505", highlightbackground="cyan", highlightthickness=1)
panel.place(relx=0.5, rely=0.62, anchor="center", width=820, height=270)

status = tk.Label(
    panel,
    text="● SYSTEM ONLINE",
    fg="lime",
    bg="#050505",
    font=("Consolas",11,"bold")
)
status.place(x=15, y=8)

output = ScrolledText(
    panel,
    bg="black",
    fg="cyan",
    insertbackground="white",
    font=("Consolas",11),
    bd=0
)
output.place(x=10, y=35, width=800, height=150)

entry = tk.Entry(
    panel,
    bg="#101010",
    fg="white",
    insertbackground="cyan",
    font=("Consolas",12)
)
entry.place(x=10, y=200, width=610, height=35)

# -------------------- AI --------------------

def log(msg):
    output.insert(tk.END, msg + "\n")
    output.see(tk.END)

def execute(command):
    cmd = command.lower().strip()
    log(f"You : {command}")

    if "hello" in cmd:
        reply = "Hello Apurv. How can I help you?"

    elif "time" in cmd:
        reply = "Current time is " + datetime.datetime.now().strftime("%I:%M %p")

    elif "date" in cmd:
        reply = datetime.datetime.now().strftime("%d %B %Y")

    elif "open youtube" in cmd:
        webbrowser.open("https://youtube.com")
        reply = "Opening YouTube"

    elif "open google" in cmd:
        webbrowser.open("https://google.com")
        reply = "Opening Google"

    elif "open github" in cmd:
        webbrowser.open("https://github.com")
        reply = "Opening GitHub"

    elif "open linkedin" in cmd:
        webbrowser.open("https://linkedin.com")
        reply = "Opening LinkedIn"

    elif cmd.startswith("open "):
        site = cmd.replace("open ","")
        webbrowser.open(f"https://{site}.com")
        reply = f"Opening {site}"

    elif "clear" in cmd:
        output.delete("1.0", tk.END)
        return

    elif "exit" in cmd:
        speak("Goodbye")
        root.destroy()
        return

    else:
        reply = "Sorry, I don't understand that command."

    log("F.R.I.D.A.Y : " + reply)
    threading.Thread(target=speak, args=(reply,), daemon=True).start()

def send_text():
    text = entry.get()
    if text:
        execute(text)
        entry.delete(0, tk.END)

# -------------------- VOICE --------------------

def listen():
    status.config(text="🎙 LISTENING...", fg="yellow")
    root.update()

    try:
        audio = sd.rec(
            int(DURATION * SAMPLE_RATE),
            samplerate=SAMPLE_RATE,
            channels=1,
            dtype="float32",
            device=MIC_INDEX
        )
        sd.wait()

        sf.write("voice.wav", audio, SAMPLE_RATE)

        status.config(text="🧠 PROCESSING...", fg="cyan")
        root.update()

        r = sr.Recognizer()

        with sr.AudioFile("voice.wav") as source:
            data = r.record(source)

        text = r.recognize_google(data)

        entry.delete(0, tk.END)
        entry.insert(0, text)

        execute(text)

    except Exception:
        log("F.R.I.D.A.Y : Microphone or speech recognition error.")

    status.config(text="● SYSTEM ONLINE", fg="lime")

def voice_thread():
    threading.Thread(target=listen, daemon=True).start()

# -------------------- BUTTONS --------------------

send = tk.Button(
    panel,
    text="EXECUTE",
    bg="cyan",
    fg="black",
    font=("Consolas",11,"bold"),
    command=send_text
)
send.place(x=640, y=198, width=80, height=35)

voice = tk.Button(
    panel,
    text="🎤 TALK",
    bg="#00FFD5",
    fg="black",
    font=("Consolas",11,"bold"),
    command=voice_thread
)
voice.place(x=730, y=198, width=80, height=35)

entry.bind("<Return>", lambda e: send_text())

log("F.R.I.D.A.Y initialized.")
log("Try: hello, time, open youtube, open github")

root.mainloop()