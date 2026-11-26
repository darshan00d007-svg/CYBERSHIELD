import tkinter as tk
from tkinter import scrolledtext
import threading
import queue
import datetime
import webbrowser
import urllib.parse
import subprocess
import requests
import speech_recognition as sr
import pyttsx3

# ---------------- SETTINGS ----------------

MODEL = "llama3.2:3b"
OLLAMA_URL = "http://localhost:11434/api/chat"

BG = "#07111f"
PANEL = "#0c1b2e"
BLUE = "#20cfff"
WHITE = "#e8f6ff"
GREEN = "#5affb0"

# ---------------- VOICE ----------------

engine = pyttsx3.init()
engine.setProperty("rate", 175)

events = queue.Queue()
listening = False
busy = False
history = []

def speak(text):
    # Keep speech operations on one worker thread.
    events.put(("speak", text))

def listen_once():
    global listening, busy

    if busy:
        return

    busy = True
    status.set("LISTENING...")
    events.put(("log", "JARVIS: Listening for your voice..."))

    def worker():
        global busy
        try:
            recognizer = sr.Recognizer()

            with sr.Microphone() as source:
                recognizer.adjust_for_ambient_noise(
                    source, duration=0.5
                )
                audio = recognizer.listen(
                    source, timeout=5, phrase_time_limit=10
                )

            # This speech-to-text step requires internet.
            text = recognizer.recognize_google(audio)

            events.put(("heard", text))

        except sr.WaitTimeoutError:
            events.put(("error", "I didn't hear anything. Try again."))
        except sr.UnknownValueError:
            events.put(("error", "Sorry, I couldn't understand that."))
        except sr.RequestError:
            events.put(("error", "Speech recognition needs internet."))
        except Exception as exc:
            events.put(("error", f"Microphone error: {exc}"))
        finally:
            busy = False
            events.put(("ready", None))

    threading.Thread(target=worker, daemon=True).start()

# ---------------- AI ----------------

def ask_ai(question):
    global history

    history.append({"role": "user", "content": question})
    history = history[-12:]

    messages = [
        {
            "role": "system",
            "content": (
                "You are JARVIS, a friendly desktop voice assistant. "
                "Answer clearly and briefly because your answer "
                "will be spoken aloud. Never claim you performed "
                "an action unless it actually happened."
            )
        }
    ] + history

    try:
        response = requests.post(
            OLLAMA_URL,
            json={
                "model": MODEL,
                "messages": messages,
                "stream": False
            },
            timeout=180
        )
        response.raise_for_status()
        answer = response.json()["message"]["content"].strip()

        history.append({"role": "assistant", "content": answer})
        history = history[-12:]
        events.put(("reply", answer))

    except requests.exceptions.ConnectionError:
        events.put((
            "error",
            "I can't connect to Ollama. Open Ollama and check "
            "that the model is installed."
        ))
    except Exception as exc:
        events.put(("error", f"AI error: {exc}"))

# ---------------- COMMANDS ----------------

def handle_command(text):
    question = text.strip()
    lower = question.lower()

    if not question:
        return

    events.put(("log", "YOU: " + question))

    if lower in ("exit", "quit jarvis", "goodbye jarvis"):
        events.put(("reply", "Goodbye! See you later."))
        root.after(1800, root.destroy)
        return

    if lower in ("hello", "hello jarvis", "hi jarvis", "hey jarvis"):
        events.put(("reply", "Hello! JARVIS is online and ready."))
        return

    if "what time" in lower or lower == "time":
        now = datetime.datetime.now().strftime("%I:%M %p")
        events.put(("reply", "The time is " + now))
        return

    if "what date" in lower or lower == "date":
        today = datetime.date.today().strftime("%d %B %Y")
        events.put(("reply", "Today's date is " + today))
        return

    if "open notepad" in lower:
        try:
            subprocess.Popen(["notepad.exe"])
            events.put(("reply", "Opening Notepad."))
        except Exception as exc:
            events.put(("error", str(exc)))
        return

    if "open calculator" in lower:
        try:
            subprocess.Popen(["calc.exe"])
            events.put(("reply", "Opening Calculator."))
        except Exception as exc:
            events.put(("error", str(exc)))
        return

    if "open youtube" in lower:
        webbrowser.open("https://www.youtube.com")
        events.put(("reply", "Opening YouTube."))
        return

    if "open google" in lower:
        webbrowser.open("https://www.google.com")
        events.put(("reply", "Opening Google."))
        return

    if lower.startswith("search web for "):
        query = question[len("search web for "):].strip()
        if query:
            url = "https://www.google.com/search?q=" + urllib.parse.quote(query)
            webbrowser.open(url)
            events.put(("reply", "I opened web search results for " + query))
        return

    # All other questions go to your local AI model.
    threading.Thread(
        target=ask_ai, args=(question,), daemon=True
    ).start()

# ---------------- INTERFACE ----------------

root = tk.Tk()
root.title("JARVIS AI")
root.geometry("820x650")
root.minsize(650, 520)
root.configure(bg=BG)

status = tk.StringVar(value="SYSTEM READY")

header = tk.Frame(root, bg=BG)
header.pack(fill="x", padx=22, pady=(18, 6))

tk.Label(
    header, text="J.A.R.V.I.S",
    font=("Segoe UI", 28, "bold"),
    fg=BLUE, bg=BG
).pack(anchor="w")

tk.Label(
    header, text="PERSONAL AI  •  VOICE  •  LOCAL MODEL",
    font=("Consolas", 10),
    fg=GREEN, bg=BG
).pack(anchor="w", pady=(0, 10))

tk.Label(
    root, textvariable=status,
    font=("Consolas", 11, "bold"),
    fg=BLUE, bg=BG
).pack(pady=5)

chat = scrolledtext.ScrolledText(
    root, wrap=tk.WORD,
    font=("Consolas", 11),
    bg=PANEL, fg=WHITE,
    insertbackground=WHITE,
    relief="flat", padx=12, pady=12,
    state="disabled"
)
chat.pack(fill="both", expand=True, padx=22, pady=12)

def log(message):
    chat.configure(state="normal")
    chat.insert(tk.END, message + "\n\n")
    chat.see(tk.END)
    chat.configure(state="disabled")

def send_text(event=None):
    value = entry.get().strip()
    if not value:
        return
    entry.delete(0, tk.END)
    handle_command(value)

def voice_button():
    listen_once()

def process_events():
    global listening

    try:
        while True:
            kind, value = events.get_nowait()

            if kind == "log":
                log(value)

            elif kind == "heard":
                handle_command(value)

            elif kind == "reply":
                log("JARVIS: " + value)
                status.set("SPEAKING...")
                speak(value)

            elif kind == "speak":
                def speech_worker(message=value):
                    try:
                        engine.say(message)
                        engine.runAndWait()
                    except Exception:
                        pass
                    events.put(("spoken", None))

                threading.Thread(
                    target=speech_worker, daemon=True
                ).start()

            elif kind == "spoken":
                status.set("SYSTEM READY")

            elif kind == "error":
                log("SYSTEM: " + value)
                status.set("CHECK SYSTEM")

            elif kind == "ready":
                if status.get() == "LISTENING...":
                    status.set("SYSTEM READY")

    except queue.Empty:
        pass

    root.after(100, process_events)

entry_row = tk.Frame(root, bg=BG)
entry_row.pack(fill="x", padx=22, pady=(0, 20))

entry = tk.Entry(
    entry_row, font=("Segoe UI", 12),
    bg=PANEL, fg=WHITE, insertbackground=WHITE,
    relief="flat"
)
entry.pack(side="left", fill="x", expand=True, ipady=12, padx=(0, 8))
entry.bind("<Return>", send_text)

tk.Button(
    entry_row, text="SEND",
    command=send_text, bg=BLUE, fg=BG,
    font=("Segoe UI", 10, "bold"),
    relief="flat", padx=15
).pack(side="left", padx=4)

tk.Button(
    entry_row, text="🎙 SPEAK",
    command=voice_button, bg=GREEN, fg=BG,
    font=("Segoe UI", 10, "bold"),
    relief="flat", padx=15
).pack(side="left", padx=4)

log("JARVIS: Systems initialized. How can I help you?")
process_events()
root.mainloop()