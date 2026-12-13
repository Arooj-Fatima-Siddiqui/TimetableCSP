"""
splash.py  -  The animated welcome screen shown while the app starts.

A small calendar fills up cell by cell (like the AI placing classes),
a progress bar grows, and status messages change. Then it fades away.
"""

import math
import random
import tkinter as tk

from ui.anim import FRAME, ease_out, load_image
from ui.theme import COURSE_COLORS, FONT

W, H = 560, 340
STEPS = ["Loading the university data...", "Building the constraint graph...",
         "Preparing MRV, LCV, Forward Checking and AC-3...", "Warming up local search...", "Ready!"]


class Splash(tk.Toplevel):
    def __init__(self, root, on_done, ms=2300):
        super().__init__(root)
        self.overrideredirect(True)                       # no title bar
        x = (self.winfo_screenwidth() - W) // 2
        y = (self.winfo_screenheight() - H) // 2
        self.geometry("%dx%d+%d+%d" % (W, H, x, y))
        self.on_done, self.frames = on_done, ms // FRAME
        c = self.c = tk.Canvas(self, width=W, height=H, highlightthickness=0, bg="#111A2E")
        c.pack()
        self.bg = load_image(self, "splash")
        self.logo = load_image(self, "logo_big")
        if self.bg:
            c.create_image(0, 0, image=self.bg, anchor="nw")
        if self.logo:
            self.logo_item = c.create_image(70, 120, image=self.logo)
        c.create_text(140, 98, text="Timetable AI", anchor="w", fill="#FFFFFF", font=(FONT, 26, "bold"))
        c.create_text(142, 136, text="University timetables with Constraint Satisfaction", anchor="w",
                      fill="#B8C2D9", font=(FONT, 11))
        # mini calendar that fills up
        self.cells = []
        x0, y0, cw, ch = 300, 178, 38, 18
        for d in range(5):
            for t in range(6):
                item = c.create_rectangle(x0 + t * (cw + 4), y0 + d * (ch + 4),
                                          x0 + t * (cw + 4) + cw - 2, y0 + d * (ch + 4) + ch,
                                          fill="#26314B", outline="")
                self.cells.append(item)
        for i, day in enumerate(("Mon", "Tue", "Wed", "Thu", "Fri")):
            c.create_text(x0 - 10, y0 + i * (ch + 4) + ch / 2, text=day, anchor="e", fill="#8A96AE", font=(FONT, 8))
        random.seed(7)
        self.order = random.sample(range(30), 22)
        self.status = c.create_text(32, 286, text=STEPS[0], anchor="w", fill="#B8C2D9", font=(FONT, 9))
        c.create_rectangle(32, 304, W - 32, 310, fill="#26314B", outline="")
        self.bar = c.create_rectangle(32, 304, 32, 310, fill="#6E87FF", outline="")
        c.create_text(32, 190, text="AI Semester Project", anchor="w", fill="#6E87FF", font=(FONT, 10, "bold"))
        c.create_text(32, 210, text="BSCS F24-A  |  Air University", anchor="w", fill="#8A96AE", font=(FONT, 9))
        c.create_text(32, 236, text="Backtracking · MRV · LCV · AC-3\nMin-Conflicts · Simulated Annealing",
                      anchor="w", fill="#8A96AE", font=(FONT, 8), justify="left")
        self.i = 0
        self.lift()
        self.after(FRAME, self.tick)

    def tick(self):
        try:
            self.i += 1
            t = min(1.0, self.i / self.frames)
            e = ease_out(t)
            self.c.coords(self.bar, 32, 304, 32 + (W - 64) * e, 310)
            filled = int(len(self.order) * min(1.0, t * 1.15))
            for n, idx in enumerate(self.order[:filled]):
                self.c.itemconfigure(self.cells[idx], fill=COURSE_COLORS[(idx * 7) % len(COURSE_COLORS)])
            self.c.itemconfigure(self.status, text=STEPS[min(len(STEPS) - 1, int(t * len(STEPS)))])
            if self.logo:
                self.c.coords(self.logo_item, 70, 120 + 4 * math.sin(self.i / 6))
            if t < 1:
                self.after(FRAME, self.tick)
            else:
                self.after(250, self.finish)
        except tk.TclError:
            pass

    def finish(self):
        self.destroy()
        self.on_done()
