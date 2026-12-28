import ctypes, json, re, time, tkinter as tk
from tkinter import messagebox
from pathlib import Path

AWAY_LIMIT = 120          # seconds away before the block screen
MAX_EXTRA = 15            # most minutes one reason can buy
LOG = Path.home() / "focus_reasons.json"
BAD = ["bored", "tired", "tiktok", "instagram", "just checking", "nothing", "i don't know", "for fun", "game"]
u = ctypes.windll.user32

def active_title():
    h = u.GetForegroundWindow()
    buf = ctypes.create_unicode_buffer(512)
    u.GetWindowTextW(h, buf, 512)
    return buf.value

def load():
    try: return json.loads(LOG.read_text())
    except Exception: return []

def review(reason, task, minutes):
    words = re.findall(r"[a-z']+", reason.lower())
    if not minutes.isdigit() or not 1 <= int(minutes) <= MAX_EXTRA:
        return f"Ask for 1 to {MAX_EXTRA} minutes."
    if len(words) < 8 or len(set(words)) < 6:
        return "Too short. Explain what you're doing in at least 8 real words."
    if any(re.search(rf"\b{re.escape(b)}\b", reason.lower()) for b in BAD):
        return "That sounds like a distraction, not part of the task."
    if not {w for w in re.findall(r"[a-z]+", task.lower()) if len(w) > 3} & set(words):
        return "Say how this helps your task. Use a key word from the task."
    if any(r["reason"].lower() == reason.lower() for r in load()):
        return "You've used that exact reason before."
    return None

class App:
    def __init__(self, root):
        self.root, self.block = root, None
        self.end = self.away = None
        self.allow_until = 0
        root.title("Focus Lock")
        self.task = self.field("What are you working on?")
        self.mins = self.field("For how many minutes?", "60")
        self.key = self.field("Word in the window/tab title (e.g. Pinterest)")
        tk.Button(root, text="Pick window (switch to it within 5s)", command=lambda: root.after(5000, self.pick)).pack(pady=4)
        tk.Button(root, text="Start focusing", command=self.start).pack(pady=4)
        self.status = tk.Label(root, text="Not running")
        self.status.pack(padx=30, pady=8)
        root.protocol("WM_DELETE_WINDOW", self.close)
        self.tick()

    def field(self, label, default=""):
        tk.Label(self.root, text=label).pack(padx=30, pady=(8, 0))
        e = tk.Entry(self.root, width=45)
        e.insert(0, default)
        e.pack(padx=30)
        return e

    def pick(self):
        title = re.split(r" [-—] ", active_title())[0]
        self.key.delete(0, "end")
        self.key.insert(0, title)

    def start(self):
        if self.end: return
        if not (self.task.get().strip() and self.key.get().strip() and self.mins.get().isdigit()):
            return messagebox.showinfo("Focus Lock", "Fill in all three boxes.")
        self.goal, self.word = self.task.get(), self.key.get().lower().strip()
        self.end = time.time() + int(self.mins.get()) * 60
        self.away = None
        self.allow_until = time.time() + 10

    def close(self):
        if self.end: self.root.iconify()
        else: self.root.destroy()

    def tick(self):
        now = time.time()
        if self.end:
            left = int(self.end - now)
            self.status.config(text=f"{left // 60}m {left % 60}s left")
            if left <= 0:
                self.end = None
                self.unblock()
                self.status.config(text="Done. Well done!")
                self.root.deiconify()
                messagebox.showinfo("Focus Lock", "Time is up. You did it.")
            elif self.block:
                self.block.lift()
                self.block.attributes("-topmost", True)
                self.block.focus_force()
            else:
                title = active_title()
                if self.word in title.lower() or title == "Focus Lock" or now < self.allow_until:
                    self.away = None
                else:
                    self.away = self.away or now
                    if now - self.away >= AWAY_LIMIT: self.show_block()
        self.root.after(1000, self.tick)

    def show_block(self):
        b = self.block = tk.Toplevel(self.root, bg="#111")
        x, y, w, h = (u.GetSystemMetrics(i) for i in (76, 77, 78, 79))
        b.overrideredirect(True)
        b.geometry(f"{w}x{h}+{x}+{y}")
        b.protocol("WM_DELETE_WINDOW", lambda: None)
        box = tk.Frame(b, bg="#111")
        box.place(x=-x + u.GetSystemMetrics(0) // 2, y=-y + u.GetSystemMetrics(1) // 2, anchor="center")
        def label(text):
            l = tk.Label(box, text=text, fg="white", bg="#111", font=("Segoe UI", 14), wraplength=700)
            l.pack(pady=8)
            return l
        label(f"What happened? You left: {self.goal}")
        reason = tk.Entry(box, width=70, font=("Segoe UI", 12))
        reason.pack()
        label(f"Minutes needed (max {MAX_EXTRA})")
        mins = tk.Entry(box, width=5, font=("Segoe UI", 12))
        mins.pack()
        verdict = label("")
        def submit():
            text = reason.get().strip()
            problem = review(text, self.goal, mins.get())
            if problem: return verdict.config(text="Rejected: " + problem)
            LOG.write_text(json.dumps(load() + [{"when": time.ctime(), "task": self.goal, "reason": text}], indent=1))
            self.allow_until = time.time() + int(mins.get()) * 60
            self.unblock()
        def back():
            self.allow_until = time.time() + 15
            self.unblock()
        tk.Button(box, text="Submit for review", command=submit).pack(pady=4)
        tk.Button(box, text="Back to work (15s to return)", command=back).pack(pady=4)

    def unblock(self):
        if self.block: self.block.destroy()
        self.block = self.away = None

root = tk.Tk()
App(root)
root.mainloop()
