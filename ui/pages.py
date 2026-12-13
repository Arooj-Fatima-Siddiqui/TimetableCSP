"""
pages.py  -  One class per page of the app (the sidebar switches between them).

    DashboardPage   KPIs, constraint check, charts and AI insights
    GeneratePage    choose the algorithm, watch the search live, optimize
    TimetablePage   look at / move classes (with "why not?" explanations), export
    ReschedulePage  a teacher is absent or a room is closed -> repair
    ComparePage     experiments: algorithms, optimizers, scalability
    QueensPage      N-Queens test (proof that the solver works)
    DataPage        the CSV data
"""

import os
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure

import compare
import exporter
import queens
from csp import Solver
from local_search import simulated_annealing
from reschedule import EVENT_TYPES, apply_event, repair
from timetable import DAYS, SLOTS, TimetableCSP, grid_for, names_for
from ui import charts
from ui.theme import FONT, MONO
from ui.anim import animate, confetti, load_scaled
from ui.widgets import Card, FlatButton, KpiTile, LiveMatrix, TimetableGrid, autowrap

OPTIMIZERS = ["None", "Hill Climbing", "Simulated Annealing", "Simulated Annealing + Hill Climbing"]


def when(data, val):
    d, t, r = val
    return "%s %s, %s" % (DAYS[d][:3], SLOTS[t], data.rooms[r][0])


class Page(tk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, bg=app.p.bg)
        self.app, self.p = app, app.p

    def refresh(self):
        pass

    def label(self, parent, text, size=10, bold=False, color=None, **kw):
        bg = kw.pop("bg", self.p.card)
        return tk.Label(parent, text=text, bg=bg, fg=color or self.p.text,
                        font=(FONT, size, "bold" if bold else "normal"), **kw)

    def figure(self, parent, w, h):
        fig = Figure(figsize=(w, h), dpi=100)
        canvas = FigureCanvasTkAgg(fig, master=parent)
        canvas.get_tk_widget().configure(bg=self.p.card, highlightthickness=0)
        canvas.get_tk_widget().pack(fill="both", expand=True)
        return fig, canvas

    def table(self, parent, columns, widths, height=6):
        frame = tk.Frame(parent, bg=self.p.card)
        tree = ttk.Treeview(frame, columns=columns, show="headings", height=height)
        for c, w in zip(columns, widths):
            tree.heading(c, text=c)
            tree.column(c, width=w, anchor="w" if w >= 150 else "center", stretch=w >= 150)
        bar = ttk.Scrollbar(frame, command=tree.yview)
        tree.configure(yscrollcommand=bar.set)
        bar.pack(side="right", fill="y")
        tree.pack(side="left", fill="both", expand=True)
        return frame, tree


# =========================================================================== Dashboard
class DashboardPage(Page):
    def __init__(self, parent, app):
        super().__init__(parent, app)
        p = self.p
        self.empty = Card(self, app, "No timetable yet")
        tk.Label(self.empty.body, image=app.img("empty_state"), bg=p.card).pack(pady=(10, 6))
        self.label(self.empty.body, "Go to the Generate page and press 'Generate timetable'.\n"
                                    "The dashboard will then show the results, checks and charts.",
                   color=p.muted, justify="center").pack(pady=(0, 12))
        FlatButton(self.empty.body, app, "Go to Generate  →", lambda: app.show("generate")).pack(pady=(0, 16))

        self.main = tk.Frame(self, bg=p.bg)
        row = tk.Frame(self.main, bg=p.bg)
        row.pack(fill="x")
        self.tiles = {}
        for i, (key, caption) in enumerate((("placed", "Classes placed"), ("hard", "Hard violations"),
                                            ("soft", "Soft penalty"), ("time", "Solve time"),
                                            ("effort", "Search effort"), ("util", "Room utilisation"))):
            tile = KpiTile(row, app, caption)
            tile.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else 10, 0))
            row.columnconfigure(i, weight=1, uniform="kpi")
            self.tiles[key] = tile

        lower = tk.Frame(self.main, bg=p.bg)
        lower.pack(fill="both", expand=True, pady=(12, 0))
        right = tk.Frame(lower, bg=p.bg, width=330)
        right.pack(side="right", fill="y", padx=(12, 0))
        right.pack_propagate(False)
        chart = Card(lower, app, "Analytics")
        chart.pack(side="left", fill="both", expand=True)
        self.fig, self.canvas = self.figure(chart.body, 7, 4)
        small = app.winfo_screenheight() < 860
        pad = 5 if small else 10
        self.hard_card = Card(right, app, "Hard constraints check", pady=pad)
        self.hard_card.pack(fill="x")
        self.soft_card = Card(right, app, "Soft constraints", pady=pad)
        self.soft_card.pack(fill="x", pady=pad)
        self.insight_card = Card(right, app, "AI insights", pady=pad)
        self.insight_card.pack(fill="both", expand=True)

    def _rows(self, card, rows, icons=None):
        for w in card.body.winfo_children():
            w.destroy()
        for i, (left, right, color) in enumerate(rows):
            line = tk.Frame(card.body, bg=self.p.card)
            line.pack(fill="x", pady=0)
            if icons:
                tk.Label(line, image=self.app.img(icons[i]), bg=self.p.card).pack(side="left", padx=(0, 6))
            self.label(line, left, 9, color=color or self.p.text).pack(side="left")
            self.label(line, right, 9, True, color=color or self.p.text).pack(side="right")

    def refresh(self):
        app, p = self.app, self.p
        if not app.assignment:
            self.main.pack_forget()
            self.empty.pack(fill="x")
            return
        self.empty.pack_forget()
        self.main.pack(fill="both", expand=True)
        csp, a, info = app.csp, app.assignment, app.info
        report = csp.hard_report(a)
        soft = csp.soft_breakdown(a)
        an = csp.analytics(a)
        hard = sum(n for _, n in report)
        total = len(app.data.sessions)
        self.tiles["placed"].set("", "all classes scheduled", p.success if len(a) == total else p.danger,
                                 count=(len(a), "{:.0f} / %d" % total))
        self.tiles["hard"].set(str(hard), "target is 0" if hard == 0 else "timetable is NOT valid",
                               p.success if hard == 0 else p.danger)
        before = info.get("soft_before")
        self.tiles["soft"].set("", "was %d before" % before
                               if before is not None and before != soft["penalty"] else "lower is better", p.warning,
                               count=(soft["penalty"], "{:.0f}"))
        short = info.get("algorithm", "").replace("Backtracking", "BT").replace(" (local search)", "")
        self.tiles["time"].set("", short, p.accent, count=(info.get("time", 0), "{:.2f} s"))
        bt = info.get("backtracks")
        self.tiles["effort"].set("", "nodes, %s backtracks" % ("no" if not bt else bt), p.accent,
                                 count=(info.get("nodes", 0), "{:.0f}"))
        self.tiles["util"].set("", "of open room slots", p.accent, count=(an["utilisation"], "{:.0f}%"))

        ok = lambda n: (p.success if n == 0 else p.danger)
        self._rows(self.hard_card, [(name, str(n), ok(n)) for name, n in report],
                   icons=["icon_check" if n == 0 else "icon_cross" for _, n in report])
        self._rows(self.soft_card, [
            ("Free gaps between classes", "%d  x 2" % soft["gaps"], None),
            ("Outside teacher's preferred time", "%d  x 1" % soft["preference"], None),
            ("Same course twice on one day", "%d  x 3" % soft["repeats"], None),
            ("Total soft penalty", str(soft["penalty"]), p.accent),
        ])
        day = max(range(len(DAYS)), key=lambda d: an["day_load"][d])
        teacher, load = an["teacher_load"].most_common(1)[0]
        lines = [
            ("Busiest day", "%s (%d classes)" % (DAYS[day], an["day_load"][day]), None),
            ("Most used room", "%s (%.0f%% full)" % an["busiest_room"], None),
            ("Busiest teacher", "%s (%d classes)" % (teacher, load), None),
            ("Free lab slots left", str(an["lab_free"]), None),
            ("Algorithm", short[:32], None),
        ]
        if app.events:
            lines.append(("Changes applied", str(len(app.events)), p.warning))
        self._rows(self.insight_card, lines)
        charts.draw_dashboard(self.fig, app.data, an, p)
        self.canvas.draw_idle()


# =========================================================================== Generate
class GeneratePage(Page):
    def __init__(self, parent, app):
        super().__init__(parent, app)
        p, st = self.p, app.settings
        left = tk.Frame(self, bg=p.bg, width=300)
        left.pack(side="left", fill="y", padx=(0, 12))
        left.pack_propagate(False)

        c = Card(left, app, "1. Search algorithm")
        c.pack(fill="x")
        self.algo = tk.StringVar(self, st["algo"])
        ttk.Radiobutton(c.body, text="Backtracking search", value="bt", variable=self.algo,
                        command=self._sync).pack(anchor="w")
        self.flags = {}
        self.flag_boxes = []
        for key, text in (("fc", "Forward Checking"), ("mrv", "MRV  (fewest values first)"),
                          ("lcv", "LCV  (least harmful value first)"), ("ac3", "AC-3  (prune before search)")):
            self.flags[key] = tk.BooleanVar(self, st[key])
            box = ttk.Checkbutton(c.body, text=text, variable=self.flags[key])
            box.pack(anchor="w", padx=(22, 0))
            self.flag_boxes.append(box)
        ttk.Radiobutton(c.body, text="Min-Conflicts  (local search)", value="mc", variable=self.algo,
                        command=self._sync).pack(anchor="w", pady=(4, 0))

        c = Card(left, app, "2. Soft-constraint optimizer")
        c.pack(fill="x", pady=10)
        self.opt = tk.StringVar(self, st["opt"])
        ttk.Combobox(c.body, textvariable=self.opt, values=OPTIMIZERS, state="readonly").pack(fill="x")

        c = Card(left, app, "3. Live visualisation")
        c.pack(fill="x")
        self.animate = tk.BooleanVar(self, st["animate"])
        ttk.Checkbutton(c.body, text="Watch the AI search step by step", variable=self.animate).pack(anchor="w")
        row = tk.Frame(c.body, bg=p.card)
        row.pack(fill="x", pady=(4, 0))
        self.label(row, "Speed", 9, color=p.muted).pack(side="left")
        self.speed = tk.DoubleVar(self, st["speed"])
        ttk.Scale(row, from_=1, to=120, variable=self.speed).pack(side="left", fill="x", expand=True, padx=8)

        self.go = FlatButton(left, app, "▶  Generate timetable", self.generate)
        self.go.pack(fill="x", pady=(12, 6))
        self.stop = FlatButton(left, app, "■  Stop", self.stop_clicked, kind="secondary")
        self.stop.pack(fill="x")
        self.stop.set_enabled(False)
        app.task_buttons.append(self.go)
        app.stop_buttons.append(self.stop)

        right = tk.Frame(self, bg=p.bg)
        right.pack(side="left", fill="both", expand=True)
        live = Card(right, app, "Live search", "Each row is a section, each column a time slot. Coloured = class placed, "
                                               "red flash = backtrack (the AI undoes a choice).")
        live.pack(fill="both", expand=True)
        self.matrix = LiveMatrix(live.body, app, on_hover=self._hover)
        self.matrix.pack(fill="both", expand=True)
        bar = tk.Frame(live.body, bg=p.card)
        bar.pack(fill="x", pady=(6, 0))
        self.counters = self.label(bar, "Ready.", 9, True, color=p.text)
        self.counters.pack(side="left")
        self.hover_text = self.label(bar, "", 9, color=p.muted)
        self.hover_text.pack(side="right")
        self.progress = ttk.Progressbar(live.body, maximum=100)
        self.progress.pack(fill="x", pady=(6, 0))

        bottom = tk.Frame(right, bg=p.bg, height=250 if app.winfo_screenheight() >= 860 else 205)
        bottom.pack(fill="x", pady=(12, 0))
        bottom.pack_propagate(False)
        chart = Card(bottom, app, "Optimization: soft penalty per iteration", pady=6)
        chart.pack(side="left", fill="both", expand=True)
        self.fig, self.canvas = self.figure(chart.body, 4, 2.2)
        logcard = Card(bottom, app, "Log", pady=6)
        logcard.pack(side="left", fill="both", expand=True, padx=(12, 0))
        self.log = tk.Text(logcard.body, wrap="word", font=(MONO, 9), bg=p.card, fg=p.text, relief="flat",
                           insertbackground=p.text, highlightthickness=0, height=8)
        self.log.pack(fill="both", expand=True)
        for line in app.log_lines:
            self.log.insert("end", line + "\n")
        self.log.see("end")
        self.log.configure(state="disabled")
        self.job = None
        self._sync()

    # ---------------------------------------------------------------- helpers
    def append_log(self, text):
        self.log.configure(state="normal")
        self.log.insert("end", text + "\n")
        self.log.see("end")
        self.log.configure(state="disabled")

    def _sync(self):
        state = ["!disabled"] if self.algo.get() == "bt" else ["disabled"]
        for box in self.flag_boxes:
            box.state(state)

    def _save_settings(self):
        st = self.app.settings
        st["algo"], st["opt"] = self.algo.get(), self.opt.get()
        st["animate"], st["speed"] = self.animate.get(), self.speed.get()
        for k, v in self.flags.items():
            st[k] = v.get()

    def _hover(self, section, day, slot, vars_):
        data = self.app.data
        if not vars_:
            text = "%s, %s slot %d: free" % (section, DAYS[day][:3], slot + 1)
        else:
            text = "%s, %s slot %d: %s" % (section, DAYS[day][:3], slot + 1,
                                           " + ".join("%s (%s)" % (data.sessions[v].name, data.sessions[v].teacher)
                                                      for v in vars_))
            if len(vars_) > 1:
                text += "  CLASH!"
        self.hover_text.configure(text=text)

    def refresh(self):
        if self.app.data and self.matrix.data is not self.app.data:
            self.matrix.set_data(self.app.data, self.app.colors)
            if self.app.assignment:
                self.matrix.load(self.app.assignment)
        charts.draw_history(self.fig, self.app.history_series, self.p)
        self.canvas.draw_idle()

    # --------------------------------------------------------------- generate
    def generate(self):
        app = self.app
        if not app.data:
            return
        self._save_settings()
        problems = app.csp.diagnose()
        if problems:
            app.log("The data can never give a timetable because:")
            for line in problems:
                app.log("  - " + line)
            messagebox.showwarning("Conflicts in the data", "\n".join(problems[:12]))
            return
        algo, opt, animate = self.algo.get(), self.opt.get(), self.animate.get()
        options = "minconf" if algo == "mc" else {k: v.get() for k, v in self.flags.items()}
        record = [] if animate else None
        data = app.data

        def work():
            csp, a, st, name = compare.solve_with(data, options, app.stop_flag.is_set, record=record)
            series, before, after = {}, None, None
            if a:
                before = csp.soft_penalty(a)
                if opt.startswith("Simulated"):
                    series["Simulated Annealing"] = []
                    a = simulated_annealing(csp, a, should_stop=app.stop_flag.is_set,
                                            history=series["Simulated Annealing"])
                if opt.endswith("Hill Climbing"):
                    hc = []
                    offset = series["Simulated Annealing"][-1][0] if "Simulated Annealing" in series else 0
                    a = csp.improve(a, should_stop=app.stop_flag.is_set, history=hc)
                    series["Hill Climbing"] = [(offset + i, c) for i, c in hc]
                after = csp.soft_penalty(a)
            return csp, a, st, name, before, after, series

        app.log("Running: %s%s ..." % ("Min-Conflicts" if algo == "mc" else
                                       Solver(app.csp, **options).name(), "" if opt == "None" else " + " + opt))
        self.counters.configure(text="Searching...")
        app.run_task(work, lambda r: self._done(r, record))

    def _done(self, result, record):
        app = self.app
        csp, a, st, name, before, after, series = result
        bt = st.backtracks
        if not a:
            app.log("No timetable found: " + st.note)
            self.counters.configure(text="No timetable found (%s)" % st.note)
            app.set_status("No timetable found")
            return
        info = {"algorithm": name, "nodes": st.nodes, "backtracks": bt, "time": st.time,
                "soft_before": before, "ac3_removed": st.ac3_removed}
        app.set_solution(csp, a, info)
        app.history_series = series
        app.log("  Placed %d classes | %d nodes | %s backtracks | %.3f s | hard violations %d"
                % (len(a), st.nodes, "-" if bt is None else bt, st.time, csp.hard_violations(a)))
        if before is not None and before != after:
            app.log("  Soft penalty %d -> %d after optimizing" % (before, after))
        charts.draw_history(self.fig, series, self.p)
        self.canvas.draw_idle()
        if record:
            self._replay(record, a)
        else:
            self.matrix.load(a)
            self._finish_text(a)

    def _finish_text(self, a):
        hard = self.app.csp.hard_violations(a)
        if hard == 0:
            confetti(self.matrix)
            self.app.toast("Timetable ready: %d classes, 0 clashes!" % len(a))
        self.progress["value"] = 100
        self.counters.configure(text="Done: %d classes placed, %d hard violations. Open the Timetable page to see it."
                                % (len(a), self.app.csp.hard_violations(a)))

    # ----------------------------------------------------------------- replay
    def _replay(self, record, final):
        self.matrix.clear()
        self.events, self.pos, self.undos, self.final = record, 0, 0, final
        self.app.replaying = True
        self.stop.set_enabled(True)
        self._tick()

    def _tick(self):
        if not self.winfo_exists():
            return
        self.matrix.end_tick()
        for _ in range(max(1, int(self.speed.get()))):
            if self.pos >= len(self.events):
                return self._replay_done()
            kind, var, val = self.events[self.pos]
            self.pos += 1
            if kind == "A":
                self.matrix.add(var, val)
            else:
                self.matrix.remove(var, val)
                self.undos += 1
        total = len(self.app.data.sessions)
        placed = self.matrix.placed()
        self.progress["value"] = 100.0 * min(placed, total) / total
        self.counters.configure(text="Step %d of %d  |  placed %d / %d  |  backtracks so far %d"
                                % (self.pos, len(self.events), placed, total, self.undos))
        self.job = self.after(30, self._tick)

    def _replay_done(self):
        self.matrix.load(self.final)
        self.app.replaying = False
        self.stop.set_enabled(self.app.busy)
        self._finish_text(self.final)

    def stop_clicked(self):
        if self.app.replaying:
            if self.job:
                self.after_cancel(self.job)
            self._replay_done()
        else:
            self.app.stop_flag.set()


# =========================================================================== Timetable
class TimetablePage(Page):
    def __init__(self, parent, app):
        super().__init__(parent, app)
        p = self.p
        bar = tk.Frame(self, bg=p.bg)
        bar.pack(fill="x", pady=(0, 10))
        self.label(bar, "Show timetable of", bg=p.bg).pack(side="left")
        self.view = tk.StringVar(self, app.settings["view"])
        box = ttk.Combobox(bar, textvariable=self.view, values=("Section", "Teacher", "Room"), state="readonly", width=9)
        box.pack(side="left", padx=8)
        box.bind("<<ComboboxSelected>>", lambda e: self._new_view())
        self.name = tk.StringVar(self, app.settings["view_name"])
        self.name_box = ttk.Combobox(bar, textvariable=self.name, state="readonly", width=13)
        self.name_box.pack(side="left")
        self.name_box.bind("<<ComboboxSelected>>", lambda e: self._changed_name())
        FlatButton(bar, app, "Export PDF", lambda: self.export("pdf"), kind="secondary").pack(side="right")
        FlatButton(bar, app, "Export Excel", lambda: self.export("xlsx"), kind="secondary").pack(side="right", padx=8)
        self.undo_btn = FlatButton(bar, app, "↶  Undo", app.undo, kind="secondary")
        self.undo_btn.pack(side="right")

        body = tk.Frame(self, bg=p.bg)
        body.pack(fill="both", expand=True)
        side = tk.Frame(body, bg=p.bg, width=320)
        side.pack(side="right", fill="y", padx=(12, 0))
        side.pack_propagate(False)
        card = Card(body, app, padx=8, pady=8)
        card.pack(side="left", fill="both", expand=True)
        self.grid_view = TimetableGrid(card.body, app, on_click=self.on_cell)
        self.grid_view.pack(fill="both", expand=True)
        self.inspector = Card(side, app, "Inspector")
        self.inspector.pack(fill="both", expand=True)
        self.selected = None
        self.note = None

    def on_show(self):
        self.note = None
        self._reveal = True

    def _new_view(self):
        self.note = None
        self.app.settings["view"] = self.view.get()
        self.app.settings["view_name"] = ""
        self._reveal = True
        self.refresh()

    def _changed_name(self):
        self.app.settings["view_name"] = self.name.get()
        self._reveal = True
        self.draw()

    def refresh(self):
        app = self.app
        if not app.data:
            return
        names = names_for(app.data, self.view.get())
        self.name_box.configure(values=names)
        if self.name.get() not in names:
            self.name.set(names[0] if names else "")
        app.settings["view_name"] = self.name.get()
        if self.selected is not None and (not app.assignment or self.selected not in app.assignment):
            self.selected = None
        self.undo_btn.set_enabled(bool(app.undo_stack))
        self.draw()

    def _grid(self):
        return grid_for(self.app.data, self.app.assignment, self.view.get(), self.name.get(), with_var=True)

    def draw(self):
        app = self.app
        if not app.assignment:
            self.grid_view.show({}, message="No timetable yet.\nGo to Generate and press 'Generate timetable'.")
            self._inspector()
            return
        g = self._grid()
        cells = {}
        for key, (text, code, var) in g.items():
            title, sub = (text.split("\n") + [""])[:2]
            cells[key] = (title, sub, app.colors.get(code, self.p.empty), "★" if var in app.changed else "")
        overlays, selected_key = {}, None
        if self.selected is not None:
            cur = app.assignment[self.selected]
            if any(v == self.selected for _, _, v in g.values()):
                selected_key = (cur[0], cur[1])
            for d in range(len(DAYS)):
                for t in range(len(SLOTS)):
                    if (d, t) == (cur[0], cur[1]):
                        continue
                    ok, room, reasons, change = app.csp.explain(self.selected, d, t, app.assignment)
                    overlays[(d, t)] = ("ok", "move here\nsoft %+d" % change) if ok else ("bad", "✕")
        self.grid_view.show(cells, overlays, selected_key, reveal=getattr(self, "_reveal", False))
        self._reveal = False
        self._inspector()

    def on_cell(self, key):
        app = self.app
        if not app.assignment:
            return
        g = self._grid()
        occupant = g[key][2] if key in g else None
        d, t = key
        if self.selected is None:
            if occupant is not None:
                self.selected, self.note = occupant, None
            else:
                self.note = ("info", "This slot is free. First click a class, then click where it should go.")
        elif occupant == self.selected:
            self.selected, self.note = None, None
        else:
            ok, room, reasons, change = app.csp.explain(self.selected, d, t, app.assignment)
            s = app.data.sessions[self.selected]
            if ok:
                before = app.csp.soft_penalty(app.assignment)
                app.push_undo("move")
                new = dict(app.assignment)
                new[self.selected] = (d, t, room)
                app.update_assignment(new)
                app.toast("Moved %s to %s" % (s.name, when(app.data, new[self.selected])))
                self.note = ("ok", "Moved %s (%s) to %s.\nSoft penalty %d → %d."
                             % (s.name, s.section, when(app.data, new[self.selected]), before,
                                app.csp.soft_penalty(new)))
                self.selected = None
            else:
                self.note = ("bad", "%s cannot move to %s slot %d because:" % (s.name, DAYS[d], t + 1),
                             reasons, occupant)
        self.refresh()

    def _inspector(self):
        p, app = self.p, self.app
        body = self.inspector.body
        for w in body.winfo_children():
            w.destroy()
        if self.selected is not None and app.assignment:
            s = app.data.sessions[self.selected]
            val = app.assignment[self.selected]
            box = tk.Frame(body, bg=app.colors.get(s.code, p.accent_soft))
            box.pack(fill="x")
            tk.Label(box, text=s.name, bg=box["bg"], fg=p.cell_text, font=(FONT, 12, "bold"),
                     wraplength=270, justify="left").pack(anchor="w", padx=10, pady=(8, 0))
            tk.Label(box, text="%s  |  %s" % (s.kind, s.code), bg=box["bg"], fg=p.cell_text,
                     font=(FONT, 9)).pack(anchor="w", padx=10, pady=(0, 8))
            for k, v in (("Section", "%s (%d students)" % (s.section, app.data.section_size[s.section])),
                         ("Teacher", s.teacher), ("When", "%s %s" % (DAYS[val[0]], SLOTS[val[1]])),
                         ("Room", "%s (%d seats)" % app.data.rooms[val[2]][:2]),
                         ("Soft cost", str(app.csp.local_cost(self.selected, val, app.assignment)))):
                line = tk.Frame(body, bg=p.card)
                line.pack(fill="x", pady=1)
                self.label(line, k, 9, color=p.muted, width=9, anchor="w").pack(side="left")
                self.label(line, v, 9, True).pack(side="left")
            self.label(body, "Green slots: the class can move there (number = change in soft penalty).\n"
                             "Red slots: not allowed - click one to see why.", 9, color=p.muted,
                       wraplength=280, justify="left").pack(anchor="w", pady=(8, 4))
            FlatButton(body, app, "Clear selection", self._clear, kind="secondary").pack(anchor="w")
        else:
            self.label(body, "Click any class in the timetable to select it.\n\n"
                             "The AI then checks every other time slot and shows where the class may move "
                             "(green) and where it may not (red). Click a red slot and the AI explains why.\n\n"
                             "★ = class moved by the Reschedule page.",
                       9, color=p.muted, wraplength=280, justify="left").pack(anchor="w")
        if self.note:
            kind = self.note[0]
            color = {"ok": p.success, "bad": p.danger, "info": p.muted}[kind]
            frame = tk.Frame(body, bg=p.card, highlightthickness=1, highlightbackground=color)
            frame.pack(fill="x", pady=(12, 0))
            self.label(frame, self.note[1], 9, True, color=color, wraplength=270, justify="left").pack(
                anchor="w", padx=8, pady=(6, 2))
            if kind == "bad":
                for reason in self.note[2]:
                    self.label(frame, "• " + reason, 9, wraplength=270, justify="left").pack(anchor="w", padx=8)
                if self.note[3] is not None:
                    other = self.note[3]
                    FlatButton(frame, app, "Select %s instead" % app.data.sessions[other].name,
                               lambda o=other: self._select(o), kind="ghost").pack(anchor="w", padx=2, pady=4)
            self.label(frame, "", 2).pack()

    def _select(self, var):
        self.selected, self.note = var, None
        self.draw()

    def _clear(self):
        self.selected, self.note = None, None
        self.draw()

    def export(self, kind):
        app = self.app
        if not app.assignment:
            messagebox.showinfo("Nothing to export", "Generate a timetable first.")
            return
        folder = os.path.join(app.here, "output")
        os.makedirs(folder, exist_ok=True)
        path = filedialog.asksaveasfilename(initialdir=folder, initialfile="timetable." + kind,
                                            defaultextension="." + kind,
                                            filetypes=[(kind.upper() + " file", "*." + kind)])
        if not path:
            return
        try:
            save = exporter.export_pdf if kind == "pdf" else exporter.export_excel
            save(app.data, app.assignment, path, app.summary_lines())
        except Exception as error:
            messagebox.showerror("Export failed", "%s\n\n(If the file is open in another program, close it.)" % error)
            return
        app.set_status("Saved: " + path)
        app.toast("Exported: " + os.path.basename(path))


# =========================================================================== Reschedule
class ReschedulePage(Page):
    def __init__(self, parent, app):
        super().__init__(parent, app)
        p = self.p
        left = tk.Frame(self, bg=p.bg, width=350)
        left.pack(side="left", fill="y", padx=(0, 12))
        left.pack_propagate(False)
        c = Card(left, app, "What happened?", "The timetable is already published. Something changes...")
        c.pack(fill="x")
        self.kind = tk.StringVar(self, EVENT_TYPES[0])
        for k in EVENT_TYPES:
            ttk.Radiobutton(c.body, text=k, value=k, variable=self.kind, command=self._sync).pack(anchor="w")
        self.who_label = self.label(c.body, "Teacher", 9, color=p.muted)
        self.who_label.pack(anchor="w", pady=(8, 0))
        self.who = tk.StringVar(self)
        self.who_box = ttk.Combobox(c.body, textvariable=self.who, state="readonly")
        self.who_box.pack(fill="x")
        self.label(c.body, "Day", 9, color=p.muted).pack(anchor="w", pady=(8, 0))
        self.day = tk.StringVar(self, DAYS[2])
        self.day_box = ttk.Combobox(c.body, textvariable=self.day, values=DAYS, state="readonly")
        self.day_box.pack(fill="x")
        self.go = FlatButton(c.body, app, "↻  Apply and repair timetable", self.apply)
        self.go.pack(fill="x", pady=(12, 0))
        app.task_buttons.append(self.go)

        c = Card(left, app, "How the AI repairs it")
        c.pack(fill="both", expand=True, pady=(12, 0))
        self.label(c.body, "Making a new timetable would confuse everybody, so the AI changes as LITTLE as possible:\n\n"
                           "Level 1  only the affected classes move.\n"
                           "Level 2  classes of the same teachers and sections may also move.\n"
                           "Level 3  every class may move, but each prefers its old place.\n\n"
                           "It stops at the first level that works (backtracking with FC + MRV).",
                   9, color=p.muted, wraplength=310, justify="left").pack(anchor="w")

        right = tk.Frame(self, bg=p.bg)
        right.pack(side="left", fill="both", expand=True)
        self.result = Card(right, app, "Result")
        self.result.pack(fill="x")
        self.summary = autowrap(self.label(self.result.body, "No change applied yet.", 11, True, justify="left", anchor="w"))
        self.summary.pack(fill="x")
        self.detail = autowrap(self.label(self.result.body, "", 9, color=p.muted, justify="left", anchor="w"))
        self.detail.pack(fill="x", pady=(2, 8))
        row = tk.Frame(self.result.body, bg=p.card)
        row.pack(anchor="w")
        FlatButton(row, app, "Show in timetable", lambda: app.show("timetable"), kind="secondary").pack(side="left")
        self.undo_btn = FlatButton(row, app, "↶  Undo last change", app.undo, kind="secondary")
        self.undo_btn.pack(side="left", padx=8)

        c = Card(right, app, "Classes that moved")
        c.pack(fill="both", expand=True, pady=12)
        frame, self.tree = self.table(c.body, ("Class", "Section", "Teacher", "Before", "After"),
                                      (170, 80, 70, 160, 160), 8)
        frame.pack(fill="both", expand=True)
        c = Card(right, app, "Changes applied so far")
        c.pack(fill="x")
        self.history = self.label(c.body, "", 9, justify="left")
        self.history.pack(anchor="w")
        self._sync()

    def _sync(self):
        app = self.app
        if not app.data:
            return
        teacher = self.kind.get() == EVENT_TYPES[0]
        self.who_label.configure(text="Teacher" if teacher else "Room")
        values = names_for(app.data, "Teacher" if teacher else "Room")
        self.who_box.configure(values=values)
        if self.who.get() not in values:
            self.who.set(values[2] if len(values) > 2 else values[0])
        self.day_box.state(["disabled"] if self.kind.get() == EVENT_TYPES[2] else ["!disabled"])

    def refresh(self):
        self._sync()
        app = self.app
        self.undo_btn.set_enabled(bool(app.undo_stack))
        r = app.reschedule_result
        self.tree.delete(*self.tree.get_children())
        if r:
            self.summary.configure(text=r["title"], fg=self.p.success if r["ok"] else self.p.danger)
            self.detail.configure(text=r["message"])
            for row in r["rows"]:
                self.tree.insert("", "end", values=row)
        self.history.configure(text="\n".join("%d. %s" % (i + 1, e) for i, e in enumerate(app.events))
                               or "None yet.", fg=self.p.text if app.events else self.p.muted)

    def apply(self):
        app = self.app
        if not app.assignment:
            messagebox.showinfo("No timetable", "Generate a timetable first.")
            return
        day = DAYS.index(self.day.get())
        new_data, text = apply_event(app.data, self.kind.get(), self.who.get(),
                                     None if self.kind.get() == EVENT_TYPES[2] else day)
        old = dict(app.assignment)
        app.log("Reschedule: " + text)
        app.run_task(lambda: repair(new_data, old, app.stop_flag.is_set),
                     lambda r: self._done(r, new_data, text, old))

    def _done(self, r, new_data, text, old):
        app = self.app
        if r["assignment"] is None:
            app.reschedule_result = {"ok": False, "title": text + ": cannot be repaired", "message": r["message"], "rows": []}
            app.toast("Cannot repair: " + r["message"], "bad")
            app.log("  " + r["message"])
            self.refresh()
            return
        app.push_undo("reschedule")
        app.data = new_data
        app.csp = TimetableCSP(new_data)
        app.update_assignment(r["assignment"])
        app.changed = set(r["moved"])
        app.events.append(text)
        S = new_data.sessions
        rows = [(S[v].name + (" [Lab]" if S[v].kind == "Lab" and not S[v].name.rstrip().lower().endswith("lab") else ""), S[v].section, S[v].teacher,
                 when(new_data, old[v]), when(new_data, r["assignment"][v])) for v in r["moved"]]
        hard = app.csp.hard_violations(r["assignment"])
        app.reschedule_result = {"ok": True, "title": "✔  " + text, "rows": rows,
                                 "message": r["message"] + " Hard violations: %d." % hard}
        app.log("  " + r["message"])
        app.set_status(text + " - repaired, %d class(es) moved" % len(r["moved"]))
        app.toast("Repaired! Only %d class(es) had to move." % len(r["moved"]))
        self.refresh()


# =========================================================================== Compare
class ComparePage(Page):
    def __init__(self, parent, app):
        super().__init__(parent, app)
        p = self.p
        nb = ttk.Notebook(self)
        nb.pack(fill="both", expand=True)
        self.tabs = []
        for title in ("Search algorithms", "Soft-constraint optimizers", "Scalability test"):
            f = tk.Frame(nb, bg=p.card, padx=14, pady=12)
            nb.add(f, text=title)
            self.tabs.append(f)

        # --- tab 1
        t = self.tabs[0]
        bar = tk.Frame(t, bg=p.card)
        bar.pack(fill="x")
        b = FlatButton(bar, app, "▶  Run comparison", self.run_algorithms)
        b.pack(side="left")
        app.task_buttons.append(b)
        self.note1 = self.label(t, "Solves the same data with 6 algorithms: plain backtracking first, then "
                                   "with each heuristic added, and Min-Conflicts local search.",
                                9, color=p.muted, justify="left", anchor="w")
        autowrap(self.note1).pack(fill="x", pady=(8, 0))
        frame, self.tree1 = self.table(t, ("Algorithm", "Solved", "Nodes / steps", "Backtracks", "Time (s)",
                                           "Hard violations", "Soft penalty"), (260, 80, 110, 100, 90, 120, 110), 6)
        frame.pack(fill="x", pady=10)
        self.fig1, self.canvas1 = self.figure(t, 9, 3.2)

        # --- tab 2
        t = self.tabs[1]
        bar = tk.Frame(t, bg=p.card)
        bar.pack(fill="x")
        b = FlatButton(bar, app, "▶  Run optimizers (5 runs each)", self.run_optimizers)
        b.pack(side="left")
        app.task_buttons.append(b)
        autowrap(self.label(t, "All start from the same valid timetable. Hill Climbing only accepts better moves and "
                               "gets stuck in a local optimum; Simulated Annealing sometimes accepts worse moves "
                               "and escapes.", 9, color=p.muted, justify="left", anchor="w")).pack(fill="x", pady=(8, 0))
        frame, self.tree2 = self.table(t, ("Optimizer", "Start", "Best", "Average", "Worst", "Avg time (s)",
                                           "Hard violations"), (240, 80, 80, 90, 80, 110, 120), 3)
        frame.pack(fill="x", pady=10)
        self.fig2, self.canvas2 = self.figure(t, 9, 3.4)

        # --- tab 3
        t = self.tabs[2]
        bar = tk.Frame(t, bg=p.card)
        bar.pack(fill="x")
        b = FlatButton(bar, app, "▶  Run scalability test", self.run_scalability)
        b.pack(side="left")
        app.task_buttons.append(b)
        s = FlatButton(bar, app, "■  Stop", app.stop_flag.set, kind="secondary")
        s.pack(side="left", padx=8)
        s.set_enabled(False)
        app.stop_buttons.append(s)
        autowrap(self.label(t, "Builds universities 1x to 5x bigger (90 to 450 classes). Takes about 40 seconds "
                               "because plain backtracking may try up to 100,000 nodes before it gives up.",
                            9, color=p.muted, justify="left", anchor="w")).pack(fill="x", pady=(8, 0))
        frame, self.tree3 = self.table(t, ("Size", "Classes", "Algorithm", "Solved", "Time (s)", "Note"),
                                       (60, 80, 200, 80, 90, 260), 6)
        frame.pack(fill="x", pady=10)
        self.fig3, self.canvas3 = self.figure(t, 9, 3.2)

    def refresh(self):
        app = self.app
        self._fill1()
        self._fill2()
        self._fill3()
        charts.draw_compare(self.fig1, app.compare_rows, self.p)
        charts.draw_optimizers(self.fig2, app.opt_result, self.p)
        charts.draw_scalability(self.fig3, app.scale_rows, self.p)
        for c in (self.canvas1, self.canvas2, self.canvas3):
            c.draw_idle()

    def _fill1(self):
        self.tree1.delete(*self.tree1.get_children())
        dash = lambda v: "-" if v is None else v
        for r in self.app.compare_rows:
            self.tree1.insert("", "end", values=(r["name"], "Yes" if r["solved"] else "No", r["nodes"],
                                                 dash(r["backtracks"]), "%.3f" % r["time"],
                                                 dash(r["violations"]), dash(r["soft"])))
        if len(self.app.compare_rows) == len(compare.CONFIGS):
            self.note1.configure(text=compare.reduction_text(self.app.compare_rows), fg=self.p.success)

    def _fill2(self):
        self.tree2.delete(*self.tree2.get_children())
        for r in (self.app.opt_result or {}).get("rows", []):
            self.tree2.insert("", "end", values=(r["name"], r["start"], r["best"], "%.1f" % r["average"],
                                                 r["worst"], "%.2f" % r["time"], r["violations"]))

    def _fill3(self):
        self.tree3.delete(*self.tree3.get_children())
        for r in self.app.scale_rows:
            self.tree3.insert("", "end", values=("x%d" % r["scale"], r["sessions"], r["name"],
                                                 "Yes" if r["solved"] else "No", "%.2f" % r["time"], r["note"]))

    def run_algorithms(self):
        app = self.app
        app.compare_rows = []
        self.refresh()

        def row(r):
            app.compare_rows.append(r)
            self._fill1()
        app.run_task(lambda: compare.run_comparison(app.data, on_row=lambda r: app.post(row, r),
                                                    should_stop=app.stop_flag.is_set),
                     lambda rows: (self.refresh(), app.log("Comparison: " + compare.reduction_text(rows)),
                                   app.toast("Comparison finished")))

    def run_optimizers(self):
        app = self.app

        def done(result):
            app.opt_result = result
            self.refresh()
            app.toast("Optimizer experiment finished")
        app.run_task(lambda: compare.run_optimizers(app.data, should_stop=app.stop_flag.is_set), done)

    def run_scalability(self):
        app = self.app
        app.scale_rows = []
        self.refresh()

        def row(r):
            app.scale_rows.append(r)
            self._fill3()
            app.set_status("Scalability: x%d %s done" % (r["scale"], r["name"]))
        app.run_task(lambda: compare.run_scalability(on_row=lambda r: app.post(row, r),
                                                     should_stop=app.stop_flag.is_set),
                     lambda rows: (self.refresh(), app.toast("Scalability test finished")))


# =========================================================================== N-Queens
class QueensPage(Page):
    def __init__(self, parent, app):
        super().__init__(parent, app)
        p = self.p
        left = tk.Frame(self, bg=p.bg, width=500)
        left.pack(side="left", fill="y", padx=(0, 12))
        left.pack_propagate(False)
        c = Card(left, app, "N-Queens test", "Place N queens so that no two attack each other. The SAME solver "
                                             "code is used, so if the queens are safe, the solver is correct.")
        c.pack(fill="both", expand=True)
        row = tk.Frame(c.body, bg=p.card)
        row.pack(fill="x", pady=(0, 8))
        self.label(row, "Board size N").pack(side="left")
        self.n = tk.StringVar(self, str(app.settings["queens_n"]))
        ttk.Spinbox(row, from_=4, to=1000, textvariable=self.n, width=7).pack(side="left", padx=8)
        b = FlatButton(row, app, "▶  Solve", self.solve)
        b.pack(side="left")
        app.task_buttons.append(b)
        autowrap(self.label(c.body, "Tip: try N = 8, then N = 25, then N = 1000. Backtracking is only run up to "
                                    "N = 24; Min-Conflicts still solves N = 1000 in under a second.", 9,
                            color=p.muted, justify="left", anchor="w")).pack(fill="x")
        frame, self.tree = self.table(c.body, ("Algorithm", "Result", "Steps", "Backtr.", "Secs"),
                                      (178, 55, 70, 72, 55), 6)
        frame.pack(fill="x", pady=8)
        self.total = self.label(c.body, "", 10, True, color=p.success, justify="left")
        self.total.pack(anchor="w")
        card = Card(self, app, "Board")
        card.pack(side="left", fill="both", expand=True)
        self.board = tk.Canvas(card.body, bg=p.card, highlightthickness=0)
        self.board.pack(fill="both", expand=True)
        self.board.bind("<Configure>", lambda e: self.draw())

    def solve(self):
        try:
            n = max(4, min(1000, int(self.n.get())))
        except ValueError:
            n = 8
        self.n.set(str(n))
        self.app.settings["queens_n"] = n

        def work():
            rows, solution = [], None
            for opts in ({}, {"fc": True}, {"fc": True, "mrv": True}, {"fc": True, "mrv": True, "lcv": True, "ac3": True}):
                solver = Solver(queens.make_queens(n), time_limit=5, **opts)
                if n > 24:
                    rows.append((solver.name().replace("Backtracking", "BT"), "skipped", "-", "-", "-"))
                    continue
                sol = solver.solve()
                st = solver.stats
                rows.append((solver.name().replace("Backtracking", "BT"), "valid" if sol and queens.is_valid(sol) else "gave up",
                             st.nodes, st.backtracks, "%.3f" % st.time))
                solution = sol or solution
            sol, st, name = queens.solve_queens_min_conflicts(n)
            rows.append(("Min-Conflicts", "valid" if sol and queens.is_valid(sol) else "gave up", st.nodes, "-",
                         "%.3f" % st.time))
            solution = sol or solution
            total = queens.count_all_solutions(n) if n <= 9 else None
            return n, rows, solution, total

        self.app.run_task(work, self._done)

    def _done(self, result):
        self.app.queens_result = result
        self._drop = True                      # play the "queens fall into place" animation
        self.refresh()
        n, rows = result[0], result[1]
        if result[2]:
            self.app.toast("%d-Queens solved by %s" % (n, "every algorithm" if n <= 24 else "Min-Conflicts"))

    def refresh(self):
        r = self.app.queens_result
        self.tree.delete(*self.tree.get_children())
        if not r:
            self.draw()
            return
        n, rows, solution, total = r
        for row in rows:
            self.tree.insert("", "end", values=row)
        self.total.configure(text=("All solutions for N=%d: %d%s" % (n, total, "  (the known answer is 92)"
                                                                       if n == 8 else "")) if total else "")
        self.draw()

    def draw(self):
        c, p = self.board, self.p
        c.delete("all")
        r = self.app.queens_result
        if not r or not r[2]:
            pic = self.app.img("queen")
            if pic:
                c.create_image(c.winfo_width() / 2, c.winfo_height() / 2 - 30, image=pic)
            c.create_text(c.winfo_width() / 2, c.winfo_height() / 2 + 60, text="Choose N and press Solve",
                          fill=p.muted, font=(FONT, 12))
            return
        n, sol = r[0], r[2]
        size = (min(c.winfo_width(), c.winfo_height()) - 20) / n
        ox = (c.winfo_width() - size * n) / 2
        if n > 40:
            c.create_rectangle(ox, 10, ox + size * n, 10 + size * n, fill=p.empty, outline=p.border)
            for col, row in sol.items():
                x, y = ox + col * size, 10 + row * size
                c.create_rectangle(x, y, x + max(1.5, size), y + max(1.5, size), fill=p.accent, outline="")
            c.create_text(ox + 8, 22, anchor="w", text="%d x %d board - each dot is a queen" % (n, n),
                          fill=p.text, font=(FONT, 10, "bold"))
            return
        for col in range(n):
            for row in range(n):
                x, y = ox + col * size, 10 + row * size
                c.create_rectangle(x, y, x + size, y + size, outline="",
                                   fill="#EED9B6" if (col + row) % 2 == 0 else "#B98B60")
        self.queen_img = load_scaled(c, "queen", max(8, int(size * 0.86)))
        drop = getattr(self, "_drop", False) and n <= 16
        self._drop = False
        for col in range(n):
            x = ox + col * size + size / 2
            y = 10 + sol[col] * size + size / 2
            if self.queen_img:
                item = c.create_image(x, -size if drop else y, image=self.queen_img)
            else:
                item = c.create_oval(x - size * 0.3, (-size if drop else y) - size * 0.3,
                                     x + size * 0.3, (-size if drop else y) + size * 0.3, fill="#1B2433")
            if drop:                           # each queen falls into its row, one after another
                c.after(110 * col, lambda it=item, yy=y, sz=size: self._fall(it, yy, sz))

    def _fall(self, item, y, size):
        c = self.board
        try:
            start = c.coords(item)[1]
        except (tk.TclError, IndexError):
            return

        def bounce(t):                         # falls down and bounces a little at the end
            if t < 0.75:
                yy = start + (y - start) * (t / 0.75) ** 2
            else:
                k = (t - 0.75) / 0.25
                yy = y - size * 0.12 * (1 - abs(2 * k - 1))
            coords = c.coords(item)
            if coords:
                c.move(item, 0, yy - coords[1])
        animate(c, 420, bounce, easing=lambda t: t)


# =========================================================================== Data
class DataPage(Page):
    def __init__(self, parent, app):
        super().__init__(parent, app)
        p = self.p
        bar = tk.Frame(self, bg=p.bg)
        bar.pack(fill="x", pady=(0, 10))
        self.label(bar, "File", bg=p.bg).pack(side="left")
        self.file = tk.StringVar(self, "courses")
        box = ttk.Combobox(bar, textvariable=self.file, values=("courses", "teachers", "rooms", "sections"),
                           state="readonly", width=12)
        box.pack(side="left", padx=8)
        box.bind("<<ComboboxSelected>>", lambda e: self.refresh())
        FlatButton(bar, app, "Load another data folder...", self.choose, kind="secondary").pack(side="right")
        FlatButton(bar, app, "Reload data", lambda: app.load_data(app.data.folder), kind="secondary").pack(
            side="right", padx=8)
        card = Card(self, app, "Data", "Edit the CSV files in the data folder with Excel, then press 'Reload data'. "
                                       "Sections, courses, teachers and rooms come from the official CS timetable.")
        card.pack(fill="both", expand=True)
        self.frame, self.tree = self.table(card.body, ("a",), (100,), 20)
        self.frame.pack(fill="both", expand=True)

    def choose(self):
        folder = filedialog.askdirectory(title="Folder with teachers.csv, rooms.csv, sections.csv, courses.csv",
                                         initialdir=self.app.here)
        if folder:
            self.app.load_data(folder)

    def refresh(self):
        if not self.app.data:
            return
        frame = self.app.data.frames[self.file.get()]
        self.tree.delete(*self.tree.get_children())
        self.tree.configure(columns=list(frame.columns))
        for c in frame.columns:
            self.tree.heading(c, text=c)
            self.tree.column(c, width=170, anchor="w")
        for row in frame.itertuples(index=False):
            self.tree.insert("", "end", values=list(row))
