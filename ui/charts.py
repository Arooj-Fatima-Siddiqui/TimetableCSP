"""
charts.py  -  All matplotlib charts. They take a palette so they match the
light or dark theme. No Tkinter in here, so compare.py can also use them.
"""

from timetable import DAYS
from ui.theme import LIGHT

SERIES = ["#4F6BED", "#12A575", "#E8A317", "#E5484D", "#9B59B6", "#17A2B8"]


def _style(fig, p):
    fig.set_facecolor(p.card)
    for ax in fig.axes:
        ax.set_facecolor(p.card)
        for side, spine in ax.spines.items():
            spine.set_visible(side in ("left", "bottom"))
            spine.set_color(p.border)
        ax.tick_params(colors=p.muted, labelsize=8)
        ax.title.set_color(p.text)
        ax.title.set_fontsize(10)
        ax.xaxis.label.set_color(p.muted)
        ax.yaxis.label.set_color(p.muted)
        ax.grid(axis="y", color=p.border, linewidth=0.6)
        ax.set_axisbelow(True)


def _empty(fig, p, text):
    fig.clear()
    ax = fig.add_subplot(111)
    ax.axis("off")
    ax.text(0.5, 0.5, text, ha="center", va="center", color=p.muted, fontsize=10, transform=ax.transAxes)
    fig.set_facecolor(p.card)


def draw_compare(fig, rows, p=LIGHT):
    """Bar charts: nodes explored and time for each algorithm."""
    if not rows:
        return _empty(fig, p, "Press 'Run comparison' to fill this chart.")
    fig.clear()
    names = [r["name"].replace("Plain Backtracking (baseline)", "Plain BT\n(baseline)")
             .replace("Forward Checking", "FC").replace(" (local search)", "\n(local search)")
             .replace(" + ", "\n+ ") for r in rows]
    colors = [p.danger if not r["solved"] else (SERIES[1] if r["backtracks"] is None else p.accent) for r in rows]
    for i, (key, title) in enumerate((("nodes", "Search effort: nodes / repair steps (log scale)"),
                                      ("time", "Time in seconds"))):
        ax = fig.add_subplot(1, 2, i + 1)
        values = [r[key] for r in rows]
        bars = ax.bar(range(len(rows)), values, color=colors, width=0.62)
        if key == "nodes":
            ax.set_yscale("symlog")
        for bar, v in zip(bars, values):
            ax.annotate(("%.3f" % v) if key == "time" else str(v), (bar.get_x() + bar.get_width() / 2, v),
                        ha="center", va="bottom", fontsize=8, color=p.text)
        ax.set_xticks(range(len(rows)))
        ax.set_xticklabels(names, fontsize=7)
        ax.set_title(title)
    _style(fig, p)
    fig.tight_layout()


def draw_optimizers(fig, result, p=LIGHT):
    if not result:
        return _empty(fig, p, "Press 'Run optimizers' to fill this chart.")
    fig.clear()
    ax = fig.add_subplot(1, 2, 1)
    for (name, curve), color in zip(result["curves"].items(), SERIES):
        if curve:
            ax.plot([c[0] for c in curve], [c[1] for c in curve], label=name, color=color, linewidth=1.6)
    ax.set_title("Soft penalty while optimizing (run 1)")
    ax.set_xlabel("iterations")
    ax.set_ylabel("penalty (lower is better)")
    leg = ax.legend(fontsize=8, frameon=False)
    for t in leg.get_texts():
        t.set_color(p.text)
    ax2 = fig.add_subplot(1, 2, 2)
    rows = result["rows"]
    x = range(len(rows))
    ax2.bar([i - 0.2 for i in x], [r["average"] for r in rows], width=0.4, color=p.accent, label="average")
    ax2.bar([i + 0.2 for i in x], [r["best"] for r in rows], width=0.4, color=SERIES[1], label="best")
    for i, r in enumerate(rows):
        ax2.annotate("%.1f" % r["average"], (i - 0.2, r["average"]), ha="center", va="bottom", fontsize=8, color=p.text)
        ax2.annotate(str(r["best"]), (i + 0.2, r["best"]), ha="center", va="bottom", fontsize=8, color=p.text)
    ax2.set_xticks(list(x))
    ax2.set_xticklabels([r["name"].replace(" + ", "\n+ ") for r in rows], fontsize=8)
    ax2.set_title("Final soft penalty (start was %d)" % result["start"])
    leg = ax2.legend(fontsize=8, frameon=False)
    for t in leg.get_texts():
        t.set_color(p.text)
    _style(fig, p)
    fig.tight_layout()


def draw_scalability(fig, rows, p=LIGHT, limit=15):
    if not rows:
        return _empty(fig, p, "Press 'Run scalability test' to fill this chart.")
    fig.clear()
    ax = fig.add_subplot(1, 1, 1)
    names = list(dict.fromkeys(r["name"] for r in rows))
    for name, color in zip(names, [p.danger, p.accent, SERIES[1]]):
        mine = [r for r in rows if r["name"] == name]
        ax.plot([r["sessions"] for r in mine], [r["time"] for r in mine], marker="o", color=color,
                linewidth=2, label=name)
        for r in mine:
            if not r["solved"]:
                ax.annotate("gave up", (r["sessions"], r["time"]), textcoords="offset points", xytext=(0, 7),
                            ha="center", fontsize=7, color=p.danger)
    ax.set_yscale("log")
    ax.set_xlabel("number of class sessions")
    ax.set_ylabel("seconds (log scale)")
    ax.set_title("How the algorithms cope with a bigger university")
    leg = ax.legend(fontsize=8, frameon=False)
    for t in leg.get_texts():
        t.set_color(p.text)
    _style(fig, p)
    fig.tight_layout()


def draw_history(fig, series, p=LIGHT):
    """Generate page: soft penalty during the optimizer run."""
    if not series:
        return _empty(fig, p, "Choose an optimizer and generate\nto see the soft penalty go down.")
    fig.clear()
    ax = fig.add_subplot(111)
    for (name, curve), color in zip(series.items(), SERIES):
        if curve:
            ax.plot([c[0] for c in curve], [c[1] for c in curve], color=color, linewidth=1.6, label=name)
    leg = ax.legend(fontsize=7, frameon=False, loc="upper right")
    for t in leg.get_texts():
        t.set_color(p.text)
    _style(fig, p)
    ax.tick_params(labelsize=7)
    fig.subplots_adjust(left=0.11, right=0.98, top=0.96, bottom=0.16)


def draw_dashboard(fig, data, analytics, p=LIGHT):
    fig.clear()
    ax = fig.add_subplot(1, 2, 1)
    grid = analytics["room_day"]
    im = ax.imshow(grid, aspect="auto", cmap="Blues" if p.name == "light" else "viridis", vmin=0, vmax=6)
    ax.set_xticks(range(len(DAYS)))
    ax.set_xticklabels([d[:3] for d in DAYS])
    ax.set_yticks(range(len(data.rooms)))
    ax.set_yticklabels([r[0] for r in data.rooms], fontsize=6 if len(data.rooms) > 14 else 8)
    for r, row in enumerate(grid):
        for d, v in enumerate(row):
            closed = r in data.room_closed or (d, r) in data.room_blocked
            red, green, blue, _ = im.cmap(im.norm(v))                  # pick black or white text
            dark_cell = 0.299 * red + 0.587 * green + 0.114 * blue < 0.55
            ax.text(d, r, "X" if closed else str(v), ha="center", va="center",
                    fontsize=6 if len(data.rooms) > 14 else 8,
                    color="#E5484D" if closed else ("white" if dark_cell else "#1B2433"))
    ax.set_title("Room usage (classes per day, max 6)")
    ax.grid(False)
    cbar = fig.colorbar(im, ax=ax, fraction=0.04, pad=0.02)
    cbar.ax.tick_params(colors=p.muted, labelsize=7)
    cbar.outline.set_edgecolor(p.border)

    ax2 = fig.add_subplot(1, 2, 2)
    load = analytics["teacher_load"]
    teachers = [t for t, _ in load.most_common(14)]             # the 14 busiest teachers
    ax2.barh(range(len(teachers)), [load[t] for t in teachers], color=p.accent, height=0.65)
    ax2.set_yticks(range(len(teachers)))
    ax2.set_yticklabels(teachers, fontsize=7)
    ax2.invert_yaxis()
    ax2.set_title("Busiest teachers (classes / week)", fontsize=9)
    _style(fig, p)
    ax.grid(False)
    ax2.grid(axis="x", color=p.border, linewidth=0.6)
    ax2.grid(axis="y", visible=False)
    fig.tight_layout()
