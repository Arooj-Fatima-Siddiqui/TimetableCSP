"""
app.py  -  The main window: sidebar on the left, the current page on the right.

It also holds the "state" of the program (data, timetable, results), runs
slow work in a background thread so the window never freezes, keeps an
undo history, and switches between the light and dark theme.
"""

import os
import queue
import threading
import tkinter as tk
import traceback
from tkinter import messagebox

import matplotlib
matplotlib.use("TkAgg")

import exporter
from timetable import TimetableCSP, TimetableData
from ui import pages
from ui.anim import Spinner, Toast, animate, fade_window, lerp_color, load_image
from ui.splash import Splash
from ui.theme import DARK, FONT, LIGHT, apply_ttk

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

ICONS = {"dashboard": "dashboard", "generate": "generate", "timetable": "timetable", "reschedule": "reschedule",
         "compare": "compare", "queens": "queens", "data": "data"}

PAGES = [
    ("dashboard", "⌂", "Dashboard", pages.DashboardPage,
     "Results of the current timetable at a glance"),
    ("generate", "⚙", "Generate", pages.GeneratePage,
     "Choose the AI techniques, then watch the search build the timetable"),
    ("timetable", "▦", "Timetable", pages.TimetablePage,
     "Click a class to see where it may move - and why it may not move elsewhere"),
    ("reschedule", "↻", "Reschedule", pages.ReschedulePage,
     "Repair the timetable when a teacher is absent or a room is closed"),
    ("compare", "▲", "Compare", pages.ComparePage,
     "Experiments: search algorithms, optimizers and scalability"),
    ("queens", "♛", "N-Queens test", pages.QueensPage,
     "The same solver tested on the classic N-Queens puzzle"),
    ("data", "☰", "Data", pages.DataPage,
     "The CSV files the timetable is built from"),
]


class App(tk.Tk):
    def __init__(self, splash=True):
        super().__init__()
        self.title("Timetable AI  -  University Timetable Allocation using Constraint Satisfaction")
        w = min(1320, self.winfo_screenwidth() - 40)
        h = min(800, self.winfo_screenheight() - 90)
        self.geometry("%dx%d+10+10" % (w, h))
        self.minsize(min(1100, w), min(640, h))
        self.here = HERE
        self.p = LIGHT
        self.images = {}
        icon = self.img("app_icon")
        if icon:
            self.iconphoto(True, icon)

        # ---- program state (survives a theme change) ----
        self.data = self.csp = self.assignment = None
        self.info = {}
        self.colors = {}
        self.changed = set()               # classes moved by the last reschedule
        self.events = []                   # descriptions of reschedule events
        self.undo_stack = []
        self.compare_rows, self.opt_result, self.scale_rows = [], None, []
        self.queens_result = None
        self.reschedule_result = None
        self.history_series = {}
        self.log_lines = []
        self.settings = {"algo": "bt", "fc": True, "mrv": True, "lcv": True, "ac3": True,
                         "opt": pages.OPTIMIZERS[3], "animate": True, "speed": 12,
                         "view": "Section", "view_name": "", "queens_n": 8}
        self.current = "generate"
        self.busy = self.replaying = False
        self.inbox = queue.Queue()
        self.stop_flag = threading.Event()

        self.load_data(os.path.join(HERE, "data"), build=False)
        self.build_ui()
        self.after(80, self._poll)
        if splash:
            self.withdraw()                         # hide the window while the splash plays
            Splash(self, self._after_splash)
        else:
            self._maximize()

    def _maximize(self):
        if os.name == "nt":
            try:
                self.state("zoomed")                # open maximized on Windows
            except tk.TclError:
                pass

    def _after_splash(self):
        self.deiconify()
        self._maximize()
        fade_window(self, 0.0, 1.0, 350)
        self.after(500, lambda: self.toast("Welcome! Press 'Generate timetable' to start.", "info"))

    def img(self, name):
        """PNG pictures from the assets folder (loaded once, then kept)."""
        if name not in self.images:
            self.images[name] = load_image(self, name)
        return self.images[name]

    # ============================================================== building
    def build_ui(self):
        for w in self.winfo_children():
            if not isinstance(w, tk.Toplevel):
                w.destroy()
        p = self.p
        apply_ttk(self, p)
        self.configure(bg=p.bg)
        self.task_buttons, self.stop_buttons, self.nav = [], [], {}

        side = self.side = tk.Frame(self, bg=p.sidebar, width=220)
        side.pack(side="left", fill="y")
        side.pack_propagate(False)
        logo = tk.Frame(side, bg=p.sidebar)
        logo.pack(fill="x", padx=16, pady=(18, 20))
        tk.Label(logo, image=self.img("logo"), bg=p.sidebar).pack(side="left")
        names = tk.Frame(logo, bg=p.sidebar)
        names.pack(side="left", padx=10)
        tk.Label(names, text="Timetable AI", bg=p.sidebar, fg=p.sidebar_title, font=(FONT, 13, "bold")).pack(anchor="w")
        tk.Label(names, text="CSP Solver", bg=p.sidebar, fg=p.sidebar_text, font=(FONT, 8)).pack(anchor="w")
        for key, icon, label, _, _ in PAGES:
            item = tk.Label(side, text="   " + label, image=self.img("icon_" + ICONS[key]), compound="left",
                            anchor="w", bg=p.sidebar, fg=p.sidebar_text, font=(FONT, 11), padx=16, pady=9,
                            cursor="hand2")
            item.pack(fill="x", padx=10, pady=1)
            item.bind("<Button-1>", lambda e, k=key: self.show(k))
            item.bind("<Enter>", lambda e, k=key: self._hover(k, True))
            item.bind("<Leave>", lambda e, k=key: self._hover(k, False))
            self.nav[key] = item
        self.indicator = tk.Frame(side, bg=p.accent, width=4)       # the sliding bar
        self.indicator_y = None
        foot = tk.Frame(side, bg=p.sidebar)
        foot.pack(side="bottom", fill="x", padx=18, pady=16)
        dark = p is LIGHT
        toggle = tk.Label(foot, text="  " + ("Dark mode" if dark else "Light mode"),
                          image=self.img("icon_moon_active" if dark else "icon_sun_active"), compound="left",
                          bg=p.sidebar_active, fg=p.sidebar_title, font=(FONT, 10, "bold"), pady=6, cursor="hand2")
        toggle.pack(fill="x")
        toggle.bind("<Button-1>", lambda e: self.toggle_theme())
        tk.Label(foot, text="AI Semester Project\nBSCS F24-A  |  Air University", bg=p.sidebar, fg=p.sidebar_text,
                 font=(FONT, 8), justify="left").pack(anchor="w", pady=(12, 0))

        main = self.main = tk.Frame(self, bg=p.bg)
        main.pack(side="left", fill="both", expand=True)
        head = tk.Frame(main, bg=p.bg)
        head.pack(fill="x", padx=22, pady=(16, 10))
        titles = tk.Frame(head, bg=p.bg)
        titles.pack(side="left")
        self.page_title = tk.Label(titles, text="", bg=p.bg, fg=p.text, font=(FONT, 18, "bold"))
        self.page_title.pack(anchor="w")
        self.page_sub = tk.Label(titles, text="", bg=p.bg, fg=p.muted, font=(FONT, 10))
        self.page_sub.pack(anchor="w")
        self.chip = tk.Label(head, text="", bg=p.accent_soft, fg=p.accent, font=(FONT, 9, "bold"), padx=12, pady=5)
        self.chip.pack(side="right")

        self.status_var = tk.StringVar(self, "Ready")
        status = tk.Frame(main, bg=p.card, highlightthickness=1, highlightbackground=p.border)
        status.pack(side="bottom", fill="x")
        self.spinner = Spinner(status, self)
        self.spinner.pack(side="left", padx=(12, 6))
        tk.Label(status, textvariable=self.status_var, bg=p.card, fg=p.muted, font=(FONT, 9), anchor="w").pack(
            side="left", fill="x", pady=4)

        self.holder = holder = tk.Frame(main, bg=p.bg)
        holder.pack(fill="both", expand=True, padx=22, pady=(0, 14))
        self.pages = {key: cls(holder, self) for key, _, _, cls, _ in PAGES}
        self._toast = Toast(self, main)
        self._update_chip()
        self.show(self.current, slide=False)

    def _hover(self, key, inside):
        """Smooth colour change when the mouse moves over a sidebar item."""
        if key == self.current:
            return
        p, item = self.p, self.nav[key]
        a, b = (p.sidebar, p.sidebar_hover) if inside else (p.sidebar_hover, p.sidebar)
        animate(item, 120, lambda t: key != self.current and item.configure(bg=lerp_color(a, b, t)))

    def _move_indicator(self):
        item = self.nav[self.current]
        self.update_idletasks()
        y, h = item.winfo_y() + 6, item.winfo_height() - 12
        start = self.indicator_y if self.indicator_y is not None else y
        self.indicator_y = y
        self.indicator.place(x=10, y=start, height=h, width=4)
        animate(self.indicator, 260, lambda t: self.indicator.place_configure(y=start + (y - start) * t))

    def show(self, key, slide=True):
        p = self.p
        for k, page in self.pages.items():
            page.place_forget()
            self.nav[k].configure(bg=p.sidebar, fg=p.sidebar_text, font=(FONT, 11),
                                  image=self.img("icon_" + ICONS[k]))
        self.current = key
        self.nav[key].configure(bg=p.sidebar_active, fg=p.sidebar_title, font=(FONT, 11, "bold"),
                                image=self.img("icon_%s_active" % ICONS[key]))
        entry = next(e for e in PAGES if e[0] == key)
        self.page_title.configure(text=entry[2])
        self.page_sub.configure(text=entry[4])
        page = self.pages[key]
        page.place(x=0, y=0, relwidth=1, relheight=1)
        if hasattr(page, "on_show"):
            page.on_show()
        self.update_idletasks()
        page.refresh()
        self._move_indicator()
        if slide:                                   # the new page slides in from the right
            animate(page, 220, lambda t: page.place_configure(x=int(40 * (1 - t))))

    def toggle_theme(self):
        if self.busy or self.replaying:
            self.set_status("Please wait until the current task has finished.")
            return
        self.p = DARK if self.p is LIGHT else LIGHT
        self.build_ui()

    def toast(self, text, kind="ok"):
        if hasattr(self, "_toast"):
            self._toast.show(text, kind)

    def _update_chip(self):
        if self.data:
            d = self.data
            self.chip.configure(text="%d classes  ·  %d sections  ·  %d teachers  ·  %d rooms"
                                % (len(d.sessions), len(d.section_size), len(d.teacher_days), len(d.rooms)))

    # ================================================================= state
    def load_data(self, folder, build=True):
        try:
            data = TimetableData(folder)
            csp = TimetableCSP(data)
        except Exception as error:
            messagebox.showerror("Could not load data", "%s\n\nFolder: %s" % (error, folder))
            return
        self.data, self.csp, self.assignment = data, csp, None
        self.info, self.changed, self.events, self.undo_stack = {}, set(), [], []
        self.compare_rows, self.opt_result, self.scale_rows = [], None, []
        self.reschedule_result, self.history_series = None, {}
        self.colors = exporter.course_colors(data)
        self.log("Loaded: " + data.summary())
        if build:
            for page in self.pages.values():
                if hasattr(page, "matrix"):
                    page.matrix.data = None
            self._update_chip()
            self.show(self.current)

    def set_solution(self, csp, assignment, info):
        self.csp, self.assignment, self.info = csp, assignment, info
        self.changed, self.undo_stack = set(), []
        self.info["soft_after"] = csp.soft_penalty(assignment)
        self.set_status("Timetable ready: %d classes, %d hard violations, soft penalty %d"
                        % (len(assignment), csp.hard_violations(assignment), self.info["soft_after"]))

    def update_assignment(self, assignment):
        self.assignment = assignment
        self.changed = set()
        self.info["soft_after"] = self.csp.soft_penalty(assignment)

    def push_undo(self, label):
        self.undo_stack.append((self.data, self.csp, dict(self.assignment), set(self.changed),
                                list(self.events), label))
        self.undo_stack = self.undo_stack[-30:]

    def undo(self):
        if not self.undo_stack:
            return
        self.data, self.csp, self.assignment, self.changed, self.events, label = self.undo_stack.pop()
        self.info["soft_after"] = self.csp.soft_penalty(self.assignment)
        if label == "reschedule":
            self.reschedule_result = None
        self.set_status("Undone: last %s" % label)
        self.toast("Undone: last %s" % label, "info")
        self.show(self.current)

    def summary_lines(self):
        info, a = self.info, self.assignment
        lines = ["Algorithm: %s" % info.get("algorithm", "-"),
                 "Classes placed: %d    Nodes: %s    Backtracks: %s    Time: %.2f s"
                 % (len(a), info.get("nodes", "-"), info.get("backtracks", "-"), info.get("time", 0)),
                 "Hard-constraint violations: %d    Soft penalty: %d"
                 % (self.csp.hard_violations(a), self.csp.soft_penalty(a))]
        for e in self.events:
            lines.append("Change applied: " + e)
        return lines

    def log(self, text):
        self.log_lines.append(text)
        page = getattr(self, "pages", {}).get("generate")
        if page is not None and page.winfo_exists():
            page.append_log(text)

    def set_status(self, text):
        if hasattr(self, "status_var"):
            self.status_var.set(text)

    # ======================================================= background work
    def run_task(self, work, done):
        """Runs work() in a thread, then done(result) in the window thread."""
        if self.busy:
            return
        self.busy = True
        self.stop_flag.clear()
        self._busy_ui(True)

        def target():
            try:
                self.inbox.put(("done", done, work()))
            except Exception:
                self.inbox.put(("error", None, traceback.format_exc()))
        threading.Thread(target=target, daemon=True).start()

    def post(self, fn, *args):
        """Called from the worker thread to run fn(*args) in the window thread."""
        self.inbox.put(("call", fn, args))

    def _busy_ui(self, busy):
        for b in self.task_buttons:
            if b.winfo_exists():
                b.set_enabled(not busy)
        for b in self.stop_buttons:
            if b.winfo_exists():
                b.set_enabled(busy or self.replaying)
        if busy:
            self.spinner.start()
        else:
            self.spinner.stop()
        if busy:
            self.set_status("Working...")

    def _poll(self):
        try:
            while True:
                kind, fn, payload = self.inbox.get_nowait()
                if kind == "call":
                    fn(*payload)
                    continue
                self.busy = False
                self._busy_ui(False)
                if kind == "done":
                    fn(payload)
                    if self.status_var.get() == "Working...":
                        self.set_status("Done")
                else:
                    self.log("ERROR:\n" + payload)
                    messagebox.showerror("Something went wrong", payload[-1500:])
        except queue.Empty:
            pass
        self.after(80, self._poll)


def run():
    App(splash=True).mainloop()
