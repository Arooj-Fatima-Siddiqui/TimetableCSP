"""
make_assets.py  -  Draws every picture used by the app (icons, logo,
illustrations, chess queen) with Pillow and saves them in assets/.

All pictures are original drawings made by this code, so there is no
copyright problem. You only need to run this again if you change a drawing.
"""

import math
import os

from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "assets")
S = 4                                    # draw 4x bigger, then shrink = smooth edges


def canvas(w, h):
    return Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0))


def save(img, name, w, h):
    img.resize((w, h), Image.LANCZOS).save(os.path.join(OUT, name))


def hex2rgb(h, a=255):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4)) + (a,)


def gradient(w, h, c1, c2, diagonal=True):
    img = Image.new("RGBA", (w, h))
    a, b = hex2rgb(c1), hex2rgb(c2)
    px = img.load()
    for y in range(h):
        for x in range(w):
            t = ((x / w + y / h) / 2) if diagonal else y / h
            px[x, y] = tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(4))
    return img


def rounded_mask(w, h, r):
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, w - 1, h - 1), r, fill=255)
    return m


# ------------------------------------------------------------------ icons
def icon(name, color):
    img = canvas(24, 24)
    d = ImageDraw.Draw(img)
    c = hex2rgb(color)
    k = S
    lw = int(2 * k)
    if name == "dashboard":
        d.rounded_rectangle((3 * k, 3 * k, 11 * k, 13 * k), 2 * k, fill=c)
        d.rounded_rectangle((13 * k, 3 * k, 21 * k, 9 * k), 2 * k, fill=c)
        d.rounded_rectangle((3 * k, 15 * k, 11 * k, 21 * k), 2 * k, fill=c)
        d.rounded_rectangle((13 * k, 11 * k, 21 * k, 21 * k), 2 * k, fill=c)
    elif name == "generate":                                        # AI sparkles
        def star(cx, cy, r):
            pts = []
            for i in range(8):
                ang = math.pi / 4 * i - math.pi / 2
                rr = r if i % 2 == 0 else r * 0.28
                pts.append((cx * k + rr * k * math.cos(ang), cy * k + rr * k * math.sin(ang)))
            d.polygon(pts, fill=c)
        star(10, 13, 8.5)
        star(18.5, 5.5, 4)
        star(19, 18, 2.6)
    elif name == "timetable":
        d.rounded_rectangle((3 * k, 5 * k, 21 * k, 21 * k), 3 * k, outline=c, width=lw)
        d.rectangle((3 * k, 9 * k, 21 * k, 10.5 * k), fill=c)
        d.line((8 * k, 2.5 * k, 8 * k, 7 * k), fill=c, width=lw)
        d.line((16 * k, 2.5 * k, 16 * k, 7 * k), fill=c, width=lw)
        for x in (7, 12, 17):
            for y in (14, 18):
                d.ellipse(((x - 1.3) * k, (y - 1.3) * k, (x + 1.3) * k, (y + 1.3) * k), fill=c)
    elif name == "reschedule":
        box = (4 * k, 4 * k, 20 * k, 20 * k)
        d.arc(box, 200, 340, fill=c, width=lw)
        d.arc(box, 20, 160, fill=c, width=lw)
        d.polygon([(20.5 * k, 6 * k), (21.5 * k, 12 * k), (16 * k, 10 * k)], fill=c)
        d.polygon([(3.5 * k, 18 * k), (2.5 * k, 12 * k), (8 * k, 14 * k)], fill=c)
    elif name == "compare":
        for x, top in ((4, 13), (10, 6), (16, 10)):
            d.rounded_rectangle((x * k, top * k, (x + 4.5) * k, 20 * k), 1.5 * k, fill=c)
        d.line((2.5 * k, 21.5 * k, 21.5 * k, 21.5 * k), fill=c, width=lw)
    elif name == "queens":
        pts = [(4, 18), (3, 8), (8, 12), (12, 5), (16, 12), (21, 8), (20, 18)]
        d.polygon([(x * k, y * k) for x, y in pts], fill=c)
        d.rounded_rectangle((4 * k, 19 * k, 20 * k, 22 * k), k, fill=c)
        for x, y in ((3, 7), (12, 4), (21, 7)):
            d.ellipse(((x - 1.6) * k, (y - 1.6) * k, (x + 1.6) * k, (y + 1.6) * k), fill=c)
    elif name == "data":
        for y in (5, 11, 17):
            d.ellipse((4 * k, (y - 2.5) * k, 20 * k, (y + 2.5) * k), outline=c, width=lw)
        d.line((4 * k, 5 * k, 4 * k, 17 * k), fill=c, width=lw)
        d.line((20 * k, 5 * k, 20 * k, 17 * k), fill=c, width=lw)
    elif name == "moon":
        d.ellipse((3 * k, 3 * k, 21 * k, 21 * k), fill=c)
        d.ellipse((9 * k, 0, 25 * k, 16 * k), fill=(0, 0, 0, 0))
    elif name == "sun":
        d.ellipse((7 * k, 7 * k, 17 * k, 17 * k), fill=c)
        for i in range(8):
            a = math.pi / 4 * i
            d.line((12 * k + 7.5 * k * math.cos(a), 12 * k + 7.5 * k * math.sin(a),
                    12 * k + 10.5 * k * math.cos(a), 12 * k + 10.5 * k * math.sin(a)), fill=c, width=lw)
    elif name == "check":
        d.ellipse((1 * k, 1 * k, 23 * k, 23 * k), fill=c)
        d.line((7 * k, 12.5 * k, 10.5 * k, 16 * k, 17.5 * k, 8.5 * k), fill=(255, 255, 255, 255),
               width=int(2.6 * k), joint="curve")
    elif name == "cross":
        d.ellipse((1 * k, 1 * k, 23 * k, 23 * k), fill=c)
        for a, b in (((8, 8), (16, 16)), ((16, 8), (8, 16))):
            d.line((a[0] * k, a[1] * k, b[0] * k, b[1] * k), fill=(255, 255, 255, 255), width=int(2.6 * k))
    elif name == "info":
        d.ellipse((1 * k, 1 * k, 23 * k, 23 * k), fill=c)
        d.rounded_rectangle((10.8 * k, 10 * k, 13.2 * k, 18 * k), k, fill=(255, 255, 255, 255))
        d.ellipse((10.6 * k, 5.5 * k, 13.4 * k, 8.3 * k), fill=(255, 255, 255, 255))
    return img


# ------------------------------------------------------------------- logo
def logo(size=64):
    w = size * S
    bg = gradient(w, w, "#5B7CFA", "#8E5CF7")
    bg.putalpha(rounded_mask(w, w, int(w * 0.26)))
    d = ImageDraw.Draw(bg)
    m = w * 0.22
    white = (255, 255, 255, 255)
    d.rounded_rectangle((m, m * 1.15, w - m, w - m), int(w * 0.06), outline=white, width=int(w * 0.045))
    d.rectangle((m, m * 1.15 + w * 0.10, w - m, m * 1.15 + w * 0.14), fill=white)
    cell = (w - 2 * m) / 3
    colors = [(255, 255, 255, 120), (255, 214, 102, 255), (255, 255, 255, 120),
              (255, 255, 255, 120), (255, 255, 255, 120), (125, 230, 180, 255)]
    for i, col in enumerate(colors):
        cx = m + cell * (i % 3) + cell * 0.22
        cy = m * 1.15 + w * 0.20 + (i // 3) * cell * 0.62
        d.rounded_rectangle((cx, cy, cx + cell * 0.56, cy + cell * 0.42), int(w * 0.02), fill=col)
    return bg


# --------------------------------------------------------- illustrations
def illustration(w=300, h=200):
    img = canvas(w, h)
    d = ImageDraw.Draw(img)
    k = S
    # soft blob
    blob = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(blob).ellipse((20 * k, 20 * k, (w - 20) * k, (h - 5) * k), fill=(91, 124, 250, 45))
    img.alpha_composite(blob.filter(ImageFilter.GaussianBlur(6 * k)))
    # shadow + calendar card
    sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle((78 * k, 46 * k, 228 * k, 176 * k), 14 * k, fill=(20, 30, 60, 70))
    img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(5 * k)))
    d.rounded_rectangle((72 * k, 38 * k, 222 * k, 168 * k), 14 * k, fill=(255, 255, 255, 255))
    d.rounded_rectangle((72 * k, 38 * k, 222 * k, 66 * k), 14 * k, fill=hex2rgb("#4F6BED"))
    d.rectangle((72 * k, 54 * k, 222 * k, 66 * k), fill=hex2rgb("#4F6BED"))
    for x in (100, 194):
        d.rounded_rectangle(((x - 3) * k, 28 * k, (x + 3) * k, 48 * k), 3 * k, fill=hex2rgb("#2E3F8F"))
    palette = ["#AEC9F5", "#A9E5C4", "#F9E29C", "#F7B9B4", "#D5C1F2", "#FBD3A0"]
    filled = {(0, 0): 0, (1, 0): 1, (3, 0): 2, (0, 1): 3, (2, 1): 4, (4, 1): 5, (1, 2): 2, (2, 2): 0, (4, 2): 1, (3, 3): 3}
    for col in range(5):
        for row in range(4):
            x0, y0 = (82 + col * 27.5) * k, (74 + row * 22) * k
            fill = hex2rgb(palette[filled[(col, row)]]) if (col, row) in filled else hex2rgb("#EEF1F8")
            d.rounded_rectangle((x0, y0, x0 + 23 * k, y0 + 17 * k), 4 * k, fill=fill)
    # sparkles
    def star(cx, cy, r, col):
        pts = []
        for i in range(8):
            a = math.pi / 4 * i - math.pi / 2
            rr = r if i % 2 == 0 else r * 0.3
            pts.append((cx * k + rr * k * math.cos(a), cy * k + rr * k * math.sin(a)))
        d.polygon(pts, fill=hex2rgb(col))
    star(240, 50, 14, "#F2B53A")
    star(262, 82, 7, "#8E5CF7")
    star(52, 120, 9, "#12A575")
    star(60, 62, 5, "#4F6BED")
    # check badge
    d.ellipse((196 * k, 140 * k, 236 * k, 180 * k), fill=hex2rgb("#12A575"))
    d.line((205 * k, 160 * k, 213 * k, 168 * k, 227 * k, 151 * k), fill=(255, 255, 255, 255), width=5 * k, joint="curve")
    return img


def campus_art(w, h):
    """The campus photo (assets/campus.png) cropped to w x h and darkened with a navy
    overlay so the white text on top stays readable. None if the photo is missing."""
    path = os.path.join(OUT, "campus.png")
    if not os.path.exists(path):
        return None
    photo = Image.open(path).convert("RGBA")
    scale = max(w / photo.width, h / photo.height)              # cover the whole area
    photo = photo.resize((round(photo.width * scale), round(photo.height * scale)), Image.LANCZOS)
    left, top = (photo.width - w) // 2, (photo.height - h) // 2
    img = photo.crop((left, top, left + w, top + h))
    shade = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shade)
    navy = hex2rgb("#111A2E")[:3]
    for x in range(w):                                          # darker on the left, where the text is
        sd.line((x, 0, x, h), fill=navy + (int(205 - 110 * x / w),))
    img.alpha_composite(shade)
    bottom = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    bd = ImageDraw.Draw(bottom)
    for y in range(h // 2, h):                                  # and darker at the bottom (status + bar)
        bd.line((0, y, w, y), fill=navy + (int(140 * (y - h / 2) / (h / 2)),))
    img.alpha_composite(bottom)
    return img


def splash_art(w=560, h=340):
    photo = campus_art(w, h)
    if photo is not None:
        return photo
    img = gradient(w, h, "#111A2E", "#2A2F6E")
    d = ImageDraw.Draw(img)
    glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse((w * 0.55, -h * 0.3, w * 1.25, h * 0.6), fill=(110, 135, 255, 90))
    gd.ellipse((-w * 0.25, h * 0.55, w * 0.35, h * 1.3), fill=(142, 92, 247, 80))
    img.alpha_composite(glow.filter(ImageFilter.GaussianBlur(40)))
    # faint grid
    for x in range(0, w, 28):
        d.line((x, 0, x, h), fill=(255, 255, 255, 10))
    for y in range(0, h, 28):
        d.line((0, y, w, y), fill=(255, 255, 255, 10))
    return img


def queen(size=128, body="#1B2433", rim="#F4D35E"):
    img = canvas(size, size)
    d = ImageDraw.Draw(img)
    k = S * size / 128
    sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse((22 * k, 108 * k, 106 * k, 124 * k), fill=(0, 0, 0, 90))
    img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(4 * k)))
    b, r = hex2rgb(body), hex2rgb(rim)
    # base
    d.rounded_rectangle((26 * k, 100 * k, 102 * k, 116 * k), 6 * k, fill=b, outline=r, width=int(3 * k))
    d.rounded_rectangle((34 * k, 90 * k, 94 * k, 102 * k), 4 * k, fill=b, outline=r, width=int(3 * k))
    # body
    body_pts = [(38, 90), (44, 58), (84, 58), (90, 90)]
    d.polygon([(x * k, y * k) for x, y in body_pts], fill=b, outline=r)
    d.line([(x * k, y * k) for x, y in body_pts], fill=r, width=int(3 * k))
    # crown
    crown = [(30, 58), (24, 26), (44, 44), (64, 18), (84, 44), (104, 26), (98, 58)]
    d.polygon([(x * k, y * k) for x, y in crown], fill=b)
    d.line([(x * k, y * k) for x, y in crown + [crown[0]]], fill=r, width=int(3 * k), joint="curve")
    d.rounded_rectangle((32 * k, 54 * k, 96 * k, 64 * k), 4 * k, fill=r)
    for x, y in ((24, 24), (64, 15), (104, 24), (44, 42), (84, 42)):
        rr = 6 if (x, y) in ((24, 24), (64, 15), (104, 24)) else 4
        d.ellipse(((x - rr) * k, (y - rr) * k, (x + rr) * k, (y + rr) * k), fill=r)
    return img


def main():
    os.makedirs(OUT, exist_ok=True)
    names = ["dashboard", "generate", "timetable", "reschedule", "compare", "queens", "data", "moon", "sun"]
    for name in names:
        save(icon(name, "#A9B4CC"), "icon_%s.png" % name, 22, 22)
        save(icon(name, "#FFFFFF"), "icon_%s_active.png" % name, 22, 22)
    for name, color in (("check", "#12A575"), ("cross", "#E5484D"), ("info", "#4F6BED")):
        save(icon(name, color), "icon_%s.png" % name, 18, 18)
    logo(64).resize((44, 44), Image.LANCZOS).save(os.path.join(OUT, "logo.png"))
    logo(64).resize((96, 96), Image.LANCZOS).save(os.path.join(OUT, "logo_big.png"))
    logo(64).resize((32, 32), Image.LANCZOS).save(os.path.join(OUT, "app_icon.png"))
    save(illustration(), "empty_state.png", 300, 200)
    splash_art().save(os.path.join(OUT, "splash.png"))
    queen(128).resize((128, 128), Image.LANCZOS).save(os.path.join(OUT, "queen.png"))
    print("Pictures saved in", OUT)


if __name__ == "__main__":
    main()
