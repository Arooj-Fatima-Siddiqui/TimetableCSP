"""
widgets.py  -  Small re-usable pieces of the window:

    Card            a white (or dark) box with a title
    FlatButton      a modern flat button with hover effect
    KpiTile         a big number with a caption (used on the dashboard)
    TimetableGrid   the 5 x 6 timetable drawn on a Canvas (clickable)
    LiveMatrix      sections x 30 time slots, used to animate the search
"""

import math
import tkinter as tk
from collections import defaultdict

from timetable import DAYS, SLOTS
from ui.theme import FONT


def autowrap(label, pad=4):
    """Makes a Label wrap its text to its own width (so text is never cut off)."""
    label.bind("<Configure>", lambda e: label.configure(wraplength=max(60, e.width - pad)))
    return label


class Card(tk.Frame):
    def __init__(self, parent, app, title=None, subtitle=None, padx=14, pady=10):
        p = app.p
        super().__init__(parent, bg=p.card, highlightthickness=1, highlightbackground=p.border,
                         highlightcolor=p.border, bd=0)
        if title:
            head = tk.Frame(self, bg=p.card)
            head.pack(fill="x", padx=padx, pady=(pady, 0))
            tk.Label(head, text=title, bg=p.card, fg=p.text, font=(FONT, 11, "bold")).pack(side="left")
            self.head = head
            if subtitle:
                autowrap(tk.Label(self, text=subtitle, bg=p.card, fg=p.muted, font=(FONT, 9), justify="left",
                                  anchor="w")).pack(fill="x", padx=padx)
        self.body = tk.Frame(self, bg=p.card)
        self.body.pack(fill="both", expand=True, padx=padx, pady=pady)


class FlatButton(tk.Label):
    def __init__(self, parent, app, text, command, kind="primary", **kw):
        p = app.p
        self.colors = {
            "primary": (p.accent, "#FFFFFF", p.accent_hover),
            "secondary": (p.secondary, p.text, p.secondary_hover),
            "danger": (p.danger, "#FFFFFF", p.danger),
            "ghost": (kw.pop("bg", p.card), p.accent, p.accent_soft),
        }[kind]
        self.app, self.command, self.enabled = app, command, True
        bg, fg, _ = self.colors
        super().__init__(parent, text=text, bg=bg, fg=fg, font=(FONT, 10, "bold"), padx=14, pady=7,
                         cursor="hand2", **kw)
        self.bind("<Enter>", lambda e: self.enabled and self._fade(self.colors[0], self.colors[2]))
        self.bind("<Leave>", lambda e: self.enabled and self._fade(self.colors[2], self.colors[0]))

    def _fade(self, a, b):
        from ui.anim import animate, lerp_color
        if a.startswith("#") and b.startswith("#") and len(a) == len(b) == 7:
            animate(self, 140, lambda t: self.enabled and self.configure(bg=lerp_color(a, b, t)))
        else:
            self.configure(bg=b)
        self.bind("<Button-1>", lambda e: self.enabled and self.command())

    def set_enabled(self, on):
        self.enabled = on
        self.configure(bg=self.colors[0] if on else self.app.p.border,
                       fg=self.colors[1] if on else self.app.p.muted, cursor="hand2" if on else "arrow")


class KpiTile(tk.Frame):
    def __init__(self, parent, app, caption):
        p = app.p
        self.app = app
        super().__init__(parent, bg=p.card, highlightthickness=1, highlightbackground=p.border)
        self.strip = tk.Frame(self, bg=p.accent, width=4)
        self.strip.pack(side="left", fill="y")
        inner = tk.Frame(self, bg=p.card)
        inner.pack(side="left", fill="both", expand=True, padx=12, pady=8)
        tk.Label(inner, text=caption.upper(), bg=p.card, fg=p.muted, font=(FONT, 8, "bold")).pack(anchor="w")
        self.value = tk.Label(inner, text="-", bg=p.card, fg=p.text, font=(FONT, 20, "bold"))
        self.value.pack(anchor="w")
        self.sub = autowrap(tk.Label(inner, text="", bg=p.card, fg=p.muted, font=(FONT, 8), justify="left", anchor="w"))
        self.sub.pack(fill="x")

    def set(self, value, sub="", color=None, count=None):
        """count=(number, format) makes the value count up from 0 (animation)."""
        if count is not None:
            from ui.anim import count_up
            count_up(self.value, count[0], count[1])
        else:
            self.value.configure(text=value)
        self.sub.configure(text=sub)
        self.strip.configure(bg=color or self.app.p.accent)


class TimetableGrid(tk.Canvas):
    """
    cells    {(day, slot): (title, subtitle, colour, marker)}
    overlays {(day, slot): ("ok" or "bad", short text)}
    """
    LEFT, TOP = 92, 44

    def __init__(self, parent, app, on_click=None):
        super().__init__(parent, bg=app.p.card, highlightthickness=0, cursor="hand2")
        self.app, self.on_click = app, on_click
        self.cells, self.overlays, self.selected, self.message = {}, {}, None, None
        self.hover = None
        self.bind("<Configure>", lambda e: self.redraw())
        self.bind("<Button-1>", self._click)
        self.bind("<Motion>", self._motion)
        self.bind("<Leave>", lambda e: self._set_hover(None))

    def show(self, cells, overlays=None, selected=None, message=None, reveal=False):
        self.cells, self.overlays, self.selected, self.message = cells, overlays or {}, selected, message
        self.redraw(reveal)

    def _geometry(self):
        w, h = max(self.winfo_width(), 200), max(self.winfo_height(), 200)
        return (w - self.LEFT - 4) / len(SLOTS), (h - self.TOP - 4) / len(DAYS)

    def _cell_at(self, x, y):
        cw, ch = self._geometry()
        if x < self.LEFT or y < self.TOP:
            return None
        t, d = int((x - self.LEFT) // cw), int((y - self.TOP) // ch)
        return (d, t) if d < len(DAYS) and t < len(SLOTS) else None

    def _click(self, event):
        key = self._cell_at(event.x, event.y)
        if key and self.on_click:
            self.on_click(key)

    def _motion(self, event):
        self._set_hover(self._cell_at(event.x, event.y))

    def _set_hover(self, key):
        if key != self.hover:
            self.hover = key
            self.delete("hover")
            if key:
                x0, y0, x1, y1 = self._box(key)
                self.create_rectangle(x0, y0, x1, y1, outline=self.app.p.accent, width=2, tags="hover")

    def _box(self, key):
        cw, ch = self._geometry()
        d, t = key
        x0, y0 = self.LEFT + t * cw, self.TOP + d * ch
        return x0 + 3, y0 + 3, x0 + cw - 3, y0 + ch - 3

    def redraw(self, reveal=False):
        p = self.app.p
        self.delete("all")
        cw, ch = self._geometry()
        self.create_rectangle(self.LEFT + 2, 2, self.LEFT + cw * len(SLOTS) + 2, self.TOP - 4, fill=p.header, outline="")
        for t, slot in enumerate(SLOTS):
            x = self.LEFT + t * cw + cw / 2
            self.create_text(x, 15, text="Slot %d" % (t + 1), fill=p.header_text, font=(FONT, 9, "bold"))
            self.create_text(x, 30, text=slot, fill=p.header_text, font=(FONT, 8))
        for d, day in enumerate(DAYS):
            y = self.TOP + d * ch + ch / 2
            self.create_text(self.LEFT - 10, y, text=day, fill=p.text, font=(FONT, 10, "bold"), anchor="e")
        for d in range(len(DAYS)):
            for t in range(len(SLOTS)):
                key = (d, t)
                x0, y0, x1, y1 = self._box(key)
                cell = self.cells.get(key)
                over = self.overlays.get(key)
                fill = cell[2] if cell else p.empty
                if over and not cell:
                    fill = p.tint_ok if over[0] == "ok" else p.tint_bad
                rect = self.create_rectangle(x0, y0, x1, y1, fill=fill, outline=p.border)
                if cell:
                    title, sub, _, marker = cell
                    tag = "cell%d_%d" % key
                    self._cell_text(x0, y0, x1, y1, (marker + " " if marker else "") + title, sub, p.cell_text, tag)
                    if reveal:                         # cells appear one after another (a wave)
                        self.itemconfigure(rect, fill=p.empty)
                        self.itemconfigure(tag, state="hidden")
                        self.after(30 * (d + t), lambda r=rect, g=tag, c=fill: self._pop(r, g, c))
                    if marker:
                        self.create_rectangle(x0 + 1, y0 + 1, x1 - 1, y1 - 1, outline=p.warning, width=2)
                if over:
                    color = p.success if over[0] == "ok" else p.danger
                    if cell:
                        self.create_rectangle(x0 + 2, y0 + 2, x1 - 2, y1 - 2, outline=color, width=3)
                    else:
                        self.create_text((x0 + x1) / 2, (y0 + y1) / 2, text=over[1], fill=color,
                                         font=(FONT, 9, "bold"), width=x1 - x0 - 8, justify="center")
                if key == self.selected:
                    self.create_rectangle(x0 - 1, y0 - 1, x1 + 1, y1 + 1, outline=p.accent, width=4)
        if self.message:
            w, h = self.winfo_width(), self.winfo_height()
            self.create_rectangle(self.LEFT + 3, self.TOP + 3, w - 4, h - 4, fill=p.card, outline="")
            pic = self.app.img("empty_state")
            if pic:
                self.create_image((w + self.LEFT) / 2, h / 2 - 40, image=pic)
            self.create_text((w + self.LEFT) / 2, h / 2 + 85, text=self.message, fill=p.muted, font=(FONT, 11),
                             width=440, justify="center")
        self.hover = None

    def _cell_text(self, x0, y0, x1, y1, title, sub, color, tag):
        """Draws title + sub-line stacked and centred inside the cell, never overlapping.
        Shrinks the font, then shortens the text, if the cell is too small."""
        width, avail = x1 - x0 - 10, y1 - y0 - 8
        cx, gap = (x0 + x1) / 2, 3
        for tsize, ssize in ((9, 8), (8, 7), (7, 7)):
            t_id = self.create_text(cx, y0, text=title, fill=color, font=(FONT, tsize, "bold"),
                                    width=width, justify="center", anchor="n", tags=tag)
            s_id = self.create_text(cx, y0, text=sub, fill="#3A4558", font=(FONT, ssize),
                                    width=width, justify="center", anchor="n", tags=tag)
            th = self._height(t_id)
            sh = self._height(s_id)
            if th + gap + sh <= avail or tsize == 7:
                break
            self.delete(t_id, s_id)
        # still too tall at the smallest font -> trim the title, then the sub-line
        for item, other in ((t_id, s_id), (s_id, t_id)):
            text = self.itemcget(item, "text")
            while self._height(item) + gap + self._height(other) > avail and len(text) > 4:
                text = text[:-2].rstrip()
                self.itemconfigure(item, text=text + "…")
        th, sh = self._height(t_id), self._height(s_id)
        top = y0 + 4 + max(0, (avail - th - gap - sh) / 2)
        self.coords(t_id, cx, top)
        self.coords(s_id, cx, top + th + gap)

    def _height(self, item):
        box = self.bbox(item)
        return (box[3] - box[1]) if box else 0

    def _pop(self, rect, tag, color):
        from ui.anim import animate, lerp_color
        try:
            self.itemconfigure(tag, state="normal")
            start = self.app.p.empty
            animate(self, 160, lambda t: self.itemconfigure(rect, fill=lerp_color(start, color, t)))
        except tk.TclError:
            pass


class LiveMatrix(tk.Canvas):
    """One row per section, one column per time slot (5 days x 6 slots)."""
    LEFT, TOP = 88, 34

    def __init__(self, parent, app, on_hover=None):
        super().__init__(parent, bg=app.p.card, highlightthickness=0, height=250)
        self.app, self.on_hover = app, on_hover
        self.data = None
        self.rows, self.colors = [], {}
        self.content = defaultdict(list)          # (row, col) -> [var, ...]
        self.items, self.flash = {}, set()
        self.bind("<Configure>", lambda e: self.redraw())
        self.bind("<Motion>", self._motion)

    def set_data(self, data, colors):
        self.data, self.colors = data, colors
        self.rows = sorted(data.section_size)
        self.clear()

    def clear(self):
        self.content = defaultdict(list)
        self.flash = set()
        self.redraw()

    def _key(self, var, val):
        s = self.data.sessions[var]
        return self.rows.index(s.section), val[0] * len(SLOTS) + val[1]

    def add(self, var, val):
        key = self._key(var, val)
        self.content[key].append(var)
        self._paint(key)

    def remove(self, var, val, flash=True):
        key = self._key(var, val)
        if var in self.content[key]:
            self.content[key].remove(var)
        if flash:
            self.flash.add(key)
        self._paint(key)

    def end_tick(self):
        """Red 'backtrack' flashes last only one animation frame."""
        old, self.flash = self.flash, set()
        for key in old:
            self._paint(key)

    def load(self, assignment):
        self.content = defaultdict(list)
        for var, val in assignment.items():
            self.content[self._key(var, val)].append(var)
        self.flash = set()
        self.redraw()

    def placed(self):
        return sum(len(v) for v in self.content.values())

    def clashes(self):
        return sum(len(v) - 1 for v in self.content.values() if len(v) > 1)

    def _fill(self, key):
        p = self.app.p
        vars_ = self.content.get(key, [])
        if key in self.flash and not vars_:
            return p.danger
        if len(vars_) > 1:
            return p.danger
        if vars_:
            return self.colors.get(self.data.sessions[vars_[0]].code, p.accent)
        return p.empty

    def _paint(self, key):
        item = self.items.get(key)
        if item:
            self.itemconfigure(item, fill=self._fill(key))

    def _geometry(self):
        w = max(self.winfo_width(), 300)
        h = max(self.winfo_height(), 120)
        gap = 6
        cw = (w - self.LEFT - 4 - gap * (len(DAYS) - 1)) / (len(DAYS) * len(SLOTS))
        rh = (h - self.TOP - 4) / max(1, len(self.rows))
        return cw, rh, gap

    def _xy(self, row, col):
        cw, rh, gap = self._geometry()
        x = self.LEFT + col * cw + (col // len(SLOTS)) * gap
        y = self.TOP + row * rh
        return x, y, x + cw, y + rh

    def redraw(self):
        p = self.app.p
        self.delete("all")
        self.items = {}
        if not self.rows:
            return
        cw, rh, gap = self._geometry()
        for d, day in enumerate(DAYS):
            x0, _, _, _ = self._xy(0, d * len(SLOTS))
            _, _, x1, _ = self._xy(0, d * len(SLOTS) + len(SLOTS) - 1)
            self.create_text((x0 + x1) / 2, 10, text=day, fill=p.text, font=(FONT, 9, "bold"))
            for t in range(len(SLOTS)):
                a, _, b, _ = self._xy(0, d * len(SLOTS) + t)
                self.create_text((a + b) / 2, 25, text=str(t + 1), fill=p.muted, font=(FONT, 7))
        # with many sections the rows get thin: shrink the label font, and if they still
        # would overlap, label only every n-th row (hover shows the section anyway)
        size = max(6, min(8, int(rh * 0.75)))
        step = max(1, math.ceil((size * 1.6) / max(rh, 1)))
        for r, name in enumerate(self.rows):
            _, y0, _, y1 = self._xy(r, 0)
            if r % step == 0:
                self.create_text(self.LEFT - 8, (y0 + y1) / 2, text=name, fill=p.text,
                                 font=(FONT, size, "bold"), anchor="e")
            for c in range(len(DAYS) * len(SLOTS)):
                x0, y0, x1, y1 = self._xy(r, c)
                self.items[(r, c)] = self.create_rectangle(x0 + 1, y0 + 1, x1 - 1, y1 - 1, outline="",
                                                           fill=self._fill((r, c)))

    def _motion(self, event):
        if not self.on_hover or not self.rows:
            return
        cw, rh, gap = self._geometry()
        row = int((event.y - self.TOP) // rh)
        for c in range(len(DAYS) * len(SLOTS)):
            x0, _, x1, _ = self._xy(0, c)
            if x0 <= event.x < x1 and 0 <= row < len(self.rows):
                self.on_hover(self.rows[row], c // len(SLOTS), c % len(SLOTS), self.content.get((row, c), []))
                return
