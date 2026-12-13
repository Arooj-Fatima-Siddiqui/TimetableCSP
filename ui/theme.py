"""
theme.py  -  Colours and fonts for the light and the dark theme.

Every widget takes its colours from the palette, so switching the theme
only means rebuilding the window with the other palette.
"""

FONT = "Segoe UI"
MONO = "Consolas"


class Palette(dict):
    __getattr__ = dict.__getitem__


LIGHT = Palette(
    name="light",
    bg="#F3F5FA", card="#FFFFFF", text="#1B2433", muted="#6B778C", border="#E2E7F0",
    sidebar="#111A2E", sidebar_hover="#1C2843", sidebar_active="#24345A",
    sidebar_text="#B8C2D9", sidebar_title="#FFFFFF",
    accent="#4F6BED", accent_hover="#3D57D6", accent_soft="#E6EAFD",
    success="#12A575", danger="#E5484D", warning="#E8A317",
    header="#1F2F57", header_text="#FFFFFF",
    empty="#F6F8FC", input="#FFFFFF", secondary="#E9EDF5", secondary_hover="#DCE2EE",
    tint_ok="#D3F5E6", tint_bad="#FBE3E4", cell_text="#1B2433",
)

DARK = Palette(
    name="dark",
    bg="#0D1220", card="#161E31", text="#E7EBF3", muted="#8A96AE", border="#26314B",
    sidebar="#080C17", sidebar_hover="#141C30", sidebar_active="#1D2A4A",
    sidebar_text="#A9B4CC", sidebar_title="#FFFFFF",
    accent="#6E87FF", accent_hover="#5872F0", accent_soft="#232F55",
    success="#2BC48F", danger="#FF6369", warning="#F2B53A",
    header="#22305A", header_text="#FFFFFF",
    empty="#1B2439", input="#1E2740", secondary="#253050", secondary_hover="#2E3B60",
    tint_ok="#173D33", tint_bad="#43222B", cell_text="#1B2433",
)

# Every course gets its own soft colour (same colours in GUI, Excel and PDF).
COURSE_COLORS = ["#AEC9F5", "#A9E5C4", "#F9E29C", "#F7B9B4", "#D5C1F2", "#FBD3A0", "#A5E3DA", "#EDB4C8",
                 "#93C4EE", "#F4DD82", "#C9B1E8", "#8FD6AE", "#F4BA8C", "#CBD5DE", "#85D9CC", "#F3A4A6",
                 "#B9CCD6", "#C7EDD2", "#FCEDB8", "#C8DEF5", "#F8CFCB", "#E2D2F0", "#EBC0A0", "#A6DDCF"]


def apply_ttk(root, p):
    """Gives the ttk widgets (combobox, table, tabs...) the colours of the palette."""
    from tkinter import ttk
    s = ttk.Style(root)
    s.theme_use("clam")
    base = (FONT, 10)
    s.configure(".", background=p.card, foreground=p.text, font=base, bordercolor=p.border,
                lightcolor=p.card, darkcolor=p.card, troughcolor=p.border, fieldbackground=p.input,
                selectbackground=p.accent, selectforeground="#FFFFFF", focuscolor=p.accent)
    for w in ("TCheckbutton", "TRadiobutton"):
        s.configure(w, background=p.card, foreground=p.text, indicatorbackground=p.input,
                    indicatorforeground=p.accent, upperbordercolor=p.muted, lowerbordercolor=p.muted,
                    padding=(2, 3))
        s.map(w, background=[("active", p.card)], foreground=[("disabled", p.muted)],
              indicatorbackground=[("selected", p.input), ("active", p.input)])
    s.configure("TCombobox", fieldbackground=p.input, background=p.input, foreground=p.text,
                arrowcolor=p.text, bordercolor=p.border, padding=5)
    s.map("TCombobox", fieldbackground=[("readonly", p.input)], foreground=[("readonly", p.text)],
          selectbackground=[("readonly", p.input)], selectforeground=[("readonly", p.text)],
          bordercolor=[("focus", p.accent)])
    root.option_add("*TCombobox*Listbox.background", p.input)
    root.option_add("*TCombobox*Listbox.foreground", p.text)
    root.option_add("*TCombobox*Listbox.selectBackground", p.accent)
    root.option_add("*TCombobox*Listbox.selectForeground", "#FFFFFF")
    root.option_add("*TCombobox*Listbox.font", base)
    s.configure("TSpinbox", fieldbackground=p.input, foreground=p.text, arrowcolor=p.text,
                background=p.input, padding=5)
    s.configure("Treeview", background=p.card, fieldbackground=p.card, foreground=p.text,
                rowheight=28, borderwidth=0)
    s.map("Treeview", background=[("selected", p.accent_soft)], foreground=[("selected", p.text)])
    s.configure("Treeview.Heading", background=p.secondary, foreground=p.text,
                font=(FONT, 10, "bold"), relief="flat", padding=6)
    s.map("Treeview.Heading", background=[("active", p.secondary_hover)])
    s.configure("Horizontal.TProgressbar", troughcolor=p.border, background=p.accent,
                bordercolor=p.border, lightcolor=p.accent, darkcolor=p.accent, thickness=8)
    s.configure("Horizontal.TScale", background=p.accent, troughcolor=p.border, bordercolor=p.border,
                lightcolor=p.accent, darkcolor=p.accent)
    s.configure("Vertical.TScrollbar", background=p.secondary, troughcolor=p.card, bordercolor=p.card,
                arrowcolor=p.muted, lightcolor=p.secondary, darkcolor=p.secondary)
    s.configure("TNotebook", background=p.bg, borderwidth=0, tabmargins=(0, 0, 0, 0))
    s.configure("TNotebook.Tab", background=p.secondary, foreground=p.muted, padding=(16, 7),
                font=(FONT, 10, "bold"), borderwidth=0)
    s.map("TNotebook.Tab", background=[("selected", p.card)], foreground=[("selected", p.accent)])
