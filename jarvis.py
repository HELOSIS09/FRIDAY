"""
F.R.I.D.A.Y — Tourism Ops Assistant
------------------------------------
A Jarvis-style desktop assistant tuned for outbound-travel / DMC backend work
(Vietnam bookings, quotes, currency, destination weather, quick links).

Same dependencies as your original file — nothing new to install:
    pip install sounddevice soundfile SpeechRecognition pyttsx3 requests

Design choices vs. your original:
1. Dropped the downloaded GIF background (slow, needs internet, can silently
   fail). Replaced with a canvas-drawn animated HUD (radar sweep + pulsing
   rings) — instant load, zero network dependency, more "Jarvis" than a gif.
2. Voice: auto-picks the most natural installed TTS voice, non-overlapping
   speech via a lock, and slightly slower/warmer rate for clarity.
3. Command engine rebuilt as a table of (keywords -> handler) so you can keep
   bolting on TravelOS-relevant commands without touching the core loop.
4. Added tourism/ops-specific commands: Vietnam time, INR<->VND/USD
   conversion, destination weather, quick links to your TVDMC tools, and a
   stub `booking_lookup()` you can wire to your Prisma/TravelOS API later.
"""

import tkinter as tk
from tkinter.scrolledtext import ScrolledText
import datetime
import webbrowser
import threading
import math
import re
import requests

import sounddevice as sd
import soundfile as sf
import speech_recognition as sr
import pyttsx3

# ==================================================================
# CONFIG
# ==================================================================

MIC_INDEX = 1
SAMPLE_RATE = 16000
DURATION = 5

# Fill these in as your ops toolkit grows
LINKS = {
    "company website": "thevietnamdmc.com",  # swap for your DMC website
    "quote generator": "https://helosis09.github.io/Quote-generator-2.0/",  # swap for your Quote-generator GitHub Pages link if hosted
    "github": "https://github.com/HELOSIS09",
    "youtube": "https://youtube.com",
    "google": "https://google.com",
    "linkedin": "www.linkedin.com/in/apurva-aniket-851a141ba",
}

# ==================================================================
# SPEECH (fluent-as-possible on-device TTS, no new packages)
# ==================================================================

engine = pyttsx3.init()
_speak_lock = threading.Lock()


def _pick_best_voice():
    """Prefer a female/neural-sounding en-US/en-IN voice if the OS has one."""
    voices = engine.getProperty("voices")
    ranked = []
    for v in voices:
        name = (v.name or "").lower()
        score = 0
        if "en" in (v.id or "").lower() or "english" in name:
            score += 1
        if any(k in name for k in ["zira", "aria", "jenny", "susan", "female", "samantha"]):
            score += 3
        if "india" in name or "en-in" in (v.id or "").lower():
            score += 1
        ranked.append((score, v.id))
    ranked.sort(reverse=True)
    if ranked and ranked[0][0] > 0:
        engine.setProperty("voice", ranked[0][1])


_pick_best_voice()
engine.setProperty("rate", 182)     # brisk but clear
engine.setProperty("volume", 1.0)


def speak(text: str):
    def _run():
        with _speak_lock:
            engine.say(text)
            engine.runAndWait()
    threading.Thread(target=_run, daemon=True).start()


# ==================================================================
# WINDOW
# ==================================================================

root = tk.Tk()
root.title("F.R.I.D.A.Y — Tourism Ops")
root.geometry("1000x700")
root.configure(bg="black")
root.resizable(False, False)

canvas = tk.Canvas(root, width=1000, height=700, bg="black", highlightthickness=0)
canvas.place(x=0, y=0)

# ---- animated HUD (radar sweep + pulsing rings), pure canvas, no assets ----

CX, CY, R = 500, 330, 150
angle = 0
pulse = 0


def draw_hud():
    canvas.delete("hud")
    global angle, pulse

    # concentric rings
    for i, rad in enumerate([R, R - 40, R - 80]):
        canvas.create_oval(CX - rad, CY - rad, CX + rad, CY + rad,
                            outline="#0af7ff", width=1, tags="hud")

    # crosshair ticks
    for deg in range(0, 360, 30):
        rad = math.radians(deg)
        x1, y1 = CX + (R - 5) * math.cos(rad), CY + (R - 5) * math.sin(rad)
        x2, y2 = CX + (R + 5) * math.cos(rad), CY + (R + 5) * math.sin(rad)
        canvas.create_line(x1, y1, x2, y2, fill="#0af7ff", tags="hud")

    # rotating sweep
    rad = math.radians(angle)
    x2, y2 = CX + R * math.cos(rad), CY + R * math.sin(rad)
    canvas.create_line(CX, CY, x2, y2, fill="#00ffd5", width=2, tags="hud")
    canvas.create_arc(CX - R, CY - R, CX + R, CY + R, start=angle - 40, extent=40,
                       style="pieslice", outline="", fill="#003b3f", tags="hud")

    # pulsing core
    core_r = 14 + 4 * math.sin(pulse)
    canvas.create_oval(CX - core_r, CY - core_r, CX + core_r, CY + core_r,
                        fill="#00ffd5", outline="", tags="hud")

    angle = (angle + 4) % 360
    pulse += 0.15
    root.after(40, draw_hud)


draw_hud()

# ==================================================================
# TITLE / CLOCK
# ==================================================================

canvas.create_text(500, 25, text="F.R.I.D.A.Y — TOURISM OPS SYSTEM",
                    fill="#00f7ff", font=("Consolas", 24, "bold"))

clock = tk.Label(root, font=("Consolas", 13), fg="cyan", bg="black")
clock.place(x=860, y=15)


def update_clock():
    clock.config(text=datetime.datetime.now().strftime("%H:%M:%S"))
    root.after(1000, update_clock)


update_clock()

# ==================================================================
# CONSOLE PANEL
# ==================================================================

panel = tk.Frame(root, bg="#050505", highlightbackground="cyan", highlightthickness=1)
panel.place(relx=0.5, rely=0.83, anchor="center", width=940, height=220)

status = tk.Label(panel, text="● SYSTEM ONLINE", fg="lime", bg="#050505",
                   font=("Consolas", 11, "bold"))
status.place(x=15, y=8)

output = ScrolledText(panel, bg="black", fg="cyan", insertbackground="white",
                       font=("Consolas", 11), bd=0)
output.place(x=10, y=32, width=920, height=130)

entry = tk.Entry(panel, bg="#101010", fg="white", insertbackground="cyan",
                  font=("Consolas", 12))
entry.place(x=10, y=172, width=730, height=35)


def log(msg):
    output.insert(tk.END, msg + "\n")
    output.see(tk.END)


# ==================================================================
# TOURISM / OPS HANDLERS
# ==================================================================

def h_greeting(cmd):
    return "Hello. F.R.I.D.A.Y ops assistant ready — bookings, quotes, currency, or destination weather."


def h_time(cmd):
    return "Current time is " + datetime.datetime.now().strftime("%I:%M %p")


def h_date(cmd):
    return datetime.datetime.now().strftime("%d %B %Y")


def h_vietnam_time(cmd):
    vn_now = datetime.datetime.utcnow() + datetime.timedelta(hours=7)
    return "It's " + vn_now.strftime("%I:%M %p") + " in Vietnam (ICT, UTC+7)."


def h_open(cmd):
    for key, url in LINKS.items():
        if key in cmd:
            webbrowser.open(url)
            return f"Opening {key}."
    site = cmd.replace("open ", "").strip()
    if site:
        webbrowser.open(f"https://{site}.com")
        return f"Opening {site}."
    return "Tell me what to open — e.g. 'open github' or 'open quote generator'."


def h_currency(cmd):
    # e.g. "convert 100 usd to inr" or "convert 500000 vnd to inr"
    m = re.search(r"convert\s+([\d.]+)\s*([a-zA-Z]{3})\s*to\s*([a-zA-Z]{3})", cmd)
    if not m:
        return "Say it like: convert 100 usd to inr."
    amount, frm, to = float(m.group(1)), m.group(2).upper(), m.group(3).upper()
    try:
        resp = requests.get(f"https://api.exchangerate-api.com/v4/latest/{frm}", timeout=5)
        data = resp.json()
        rate = data["rates"].get(to)
        if rate is None:
            return f"I couldn't find a rate for {to}."
        converted = amount * rate
        return f"{amount:,.2f} {frm} is about {converted:,.2f} {to}."
    except Exception:
        return "Currency service is unreachable right now."


def h_weather(cmd):
    m = re.search(r"weather (?:in|at|for)\s+(.+)", cmd)
    city = m.group(1).strip() if m else None
    if not city:
        return "Say: weather in Hanoi (or Da Nang, Hoi An, etc.)."
    try:
        resp = requests.get(f"https://wttr.in/{city}?format=%C+%t", timeout=5)
        return f"{city.title()}: {resp.text.strip()}"
    except Exception:
        return "Weather service is unreachable right now."


def h_booking_lookup(cmd):
    # Stub — wire this to your TravelOS/Prisma API when it's ready.
    m = re.search(r"booking\s*(?:status|id)?\s*#?\s*(\w+)", cmd)
    ref = m.group(1) if m else None
    if not ref:
        return "Give me a booking reference — e.g. 'booking status BK1042'."
    return f"Booking lookup for {ref} isn't wired to TravelOS yet — connect this handler to your API when it's live."

def h_visa_info(cmd):
    return ("Indian passport holders generally need an e-visa or visa-on-arrival letter for Vietnam. "
            "Always confirm current rules with the embassy or your ground partner before quoting a client.")


def h_clear(cmd):
    output.delete("1.0", tk.END)
    return None


def h_exit(cmd):
    speak("Goodbye")
    root.after(600, root.destroy)
    return None


def h_fallback(cmd):
    return "I didn't catch a command for that. Try 'help' to see what I support."


def h_help(cmd):
    return ("Try: time, date, vietnam time, weather in Hanoi, convert 100 usd to inr, "
            "booking status BK1042, visa info, open quote generator, open github, clear, exit.")


# keyword -> handler, checked in order (first match wins)
ROUTES = [
    (["help"], h_help),
    (["hello", "hi friday", "hey friday"], h_greeting),
    (["vietnam time"], h_vietnam_time),
    (["time"], h_time),
    (["date"], h_date),
    (["convert"], h_currency),
    (["weather"], h_weather),
    (["booking"], h_booking_lookup),
    (["visa"], h_visa_info),
    (["open "], h_open),
    (["clear"], h_clear),
    (["exit", "quit"], h_exit),
]


def execute(command):
    cmd = command.lower().strip()
    log(f"You : {command}")

    for keys, handler in ROUTES:
        if any(k in cmd for k in keys):
            reply = handler(cmd)
            break
    else:
        reply = h_fallback(cmd)

    if reply is None:
        return  # handler already managed its own output (clear/exit)

    log("F.R.I.D.A.Y : " + reply)
    speak(reply)


def send_text():
    text = entry.get()
    if text:
        execute(text)
        entry.delete(0, tk.END)


entry.bind("<Return>", lambda e: send_text())

# ==================================================================
# VOICE INPUT
# ==================================================================

def listen():
    status.config(text="🎙 LISTENING...", fg="yellow")
    root.update()
    try:
        audio = sd.rec(int(DURATION * SAMPLE_RATE), samplerate=SAMPLE_RATE,
                        channels=1, dtype="float32", device=MIC_INDEX)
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


# ==================================================================
# BUTTONS
# ==================================================================

send = tk.Button(panel, text="EXECUTE", bg="cyan", fg="black",
                  font=("Consolas", 11, "bold"), command=send_text)
send.place(x=750, y=172, width=85, height=35)

voice = tk.Button(panel, text="🎤 TALK", bg="#00FFD5", fg="black",
                   font=("Consolas", 11, "bold"), command=voice_thread)
voice.place(x=845, y=172, width=85, height=35)

log("F.R.I.D.A.Y initialized — tourism ops mode.")
log("Try: help, vietnam time, weather in Hanoi, convert 100 usd to inr, booking status BK1042")

root.mainloop()