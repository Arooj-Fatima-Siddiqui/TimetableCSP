"""
anim.py  -  Small animation helpers for Tkinter.

Tkinter has no built-in animations, so we make them ourselves:
we change something a little bit every 16 milliseconds (about 60 frames
per second) using widget.after(). Every helper stops safely if the widget
is closed in the middle of an animation.
"""

import math
import os
import random
import tkinter as tk

from ui.theme import FONT

FRAME = 16                                   # milliseconds per frame (about 60 fps)


def ease_out(t):
    """Starts fast, ends slowly - feels natural."""
    return 1 - (1 - t) ** 3


def ease_in_out(t):
    return 3 * t * t - 2 * t * t * t


def lerp_color(c1, c2, t):
    """Mixes two colours: t=0 gives c1, t=1 gives c2."""
    a = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(c2[i:i + 2], 16) for i in (1, 3, 5)]
    return "#%02x%02x%02x" % tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def animate(widget, ms, step, done=None, easing=ease_out):
    """Calls step(progress) with progress going from 0 to 1 during 'ms' milliseconds."""
    frames = max(1, ms // FRAME)
    state = {"i": 0}

    def tick():
        try:
            if not widget.winfo_exists():
                return
            state["i"] += 1
            t = min(1.0, state["i"] / frames)
            step(easing(t))
            if t < 1:
                widget.after(FRAME, tick)
            elif done:
                done()
        except tk.TclError:
            pass                              # the widget was destroyed meanwhile
    widget.after(0, tick)


def fade_window(win, start, end, ms=220, done=None):
    """Fades the whole window (works on Windows; silently ignored where unsupported)."""
    try:
        win.attributes("-alpha", start)
    except tk.TclError:
        if done:
            done()
        return

    def step(t):
        try:
            win.attributes("-alpha", start + (end - start) * t)
        except tk.TclError:
            pass
    animate(win, ms, step, done)


def count_up(label, target, fmt="{:.0f}", ms=700):
    """A number that counts from 0 up to target (used on the dashboard)."""
    animate(label, ms, lambda t: label.configure(text=fmt.format(target * t)))


def confetti(canvas, count=90, ms=1700):
    """A small party on a Canvas when the timetable is ready."""
    w, h = max(canvas.winfo_width(), 200), max(canvas.winfo_height(), 150)
    colors = ["#4F6BED", "#12A575", "#F2B53A", "#E5484D", "#8E5CF7", "#17A2B8", "#F78FB3"]
    parts = []
    for _ in range(count):
        x, y = random.uniform(w * 0.3, w * 0.7), random.uniform(h * 0.35, h * 0.6)
        angle = random.uniform(-math.pi * 0.95, -math.pi * 0.05)
        speed = random.uniform(5, 13)
        size = random.uniform(4, 8)
        shape = canvas.create_rectangle if random.random() < 0.6 else canvas.create_oval
        item = shape(x, y, x + size, y + size * random.uniform(0.5, 1.2), fill=random.choice(colors),
                     outline="", tags="confetti")
        parts.append([item, math.cos(angle) * speed, math.sin(angle) * speed])
    frames = ms // FRAME
    state = {"i": 0}

    def tick():
        try:
            if not canvas.winfo_exists():
                return
            state["i"] += 1
            for p in parts:
                p[2] += 0.45                    # gravity
                p[1] *= 0.985                   # air
                canvas.move(p[0], p[1], p[2])
            if state["i"] < frames:
                canvas.after(FRAME, tick)
            else:
                canvas.delete("confetti")
        except tk.TclError:
            pass
    tick()


class Spinner(tk.Canvas):
    """A turning circle that shows the app is working (a green dot when idle)."""

    def __init__(self, parent, app, size=14):
        super().__init__(parent, width=size, height=size, bg=app.p.card, highlightthickness=0)
        self.app, self.size, self.angle, self.running = app, size, 0, False
        self._draw_idle()

    def _draw_idle(self):
        self.delete("all")
        s = self.size
        self.create_oval(3, 3, s - 3, s - 3, fill=self.app.p.success, outline="")

    def start(self):
        if not self.running:
            self.running = True
            self._spin()

    def stop(self):
        self.running = False
        self._draw_idle()

    def _spin(self):
        if not self.running or not self.winfo_exists():
            return
        s = self.size
        self.delete("all")
        self.create_oval(1, 1, s - 1, s - 1, outline=self.app.p.border, width=2)
        self.create_arc(1, 1, s - 1, s - 1, start=self.angle, extent=110, style="arc",
                        outline=self.app.p.accent, width=2)
        self.angle = (self.angle - 18) % 360
        self.after(30, self._spin)


class Toast:
    """A small message that slides in at the bottom right and slides away again."""

    def __init__(self, app, parent):
        self.app, self.parent, self.frame = app, parent, None

    def show(self, text, kind="ok", ms=2600):
        p = self.app.p
        if self.frame is not None:
            try:
                self.frame.destroy()
            except tk.TclError:
                pass
        color = {"ok": p.success, "bad": p.danger, "info": p.accent}[kind]
        frame = tk.Frame(self.parent, bg=p.card, highlightthickness=1, highlightbackground=color)
        tk.Frame(frame, bg=color, width=5).pack(side="left", fill="y")
        img = self.app.img("icon_" + {"ok": "check", "bad": "cross", "info": "info"}[kind])
        tk.Label(frame, image=img, bg=p.card).pack(side="left", padx=(10, 6), pady=10)
        tk.Label(frame, text=text, bg=p.card, fg=p.text, font=(FONT, 10, "bold"), wraplength=340,
                 justify="left").pack(side="left", padx=(0, 16), pady=10)
        self.frame = frame
        start, end = 30, -46

        frame.place(relx=1.0, rely=1.0, x=-24, y=start, anchor="se")
        animate(frame, 260, lambda t: frame.place_configure(y=start + (end - start) * t))
        frame.after(ms, lambda: self._hide(frame, end))

    def _hide(self, frame, end):
        try:
            if not frame.winfo_exists():
                return
        except tk.TclError:
            return
        animate(frame, 220, lambda t: frame.place_configure(y=end + 90 * t), done=frame.destroy,
                easing=lambda t: t * t)


def load_image(master, name):
    """Loads a PNG from the assets folder (Tk 8.6+ reads PNG by itself)."""
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    path = os.path.join(here, "assets", name + ".png")
    try:
        return tk.PhotoImage(master=master, file=path)
    except tk.TclError:
        return None


def load_scaled(master, name, size):
    """Loads a PNG resized to size x size (uses Pillow, which comes with matplotlib)."""
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    try:
        from PIL import Image, ImageTk
        img = Image.open(os.path.join(here, "assets", name + ".png")).resize((size, size), Image.LANCZOS)
        return ImageTk.PhotoImage(img, master=master)
    except Exception:
        return None
