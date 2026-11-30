# /// script
# requires-python = ">=3.9"
# dependencies = ["pillow>=10", "qrcode>=7"]
# ///
"""Draw the label textures for the 48 V 15.6 Ah Desay e-scooter battery model.

Usage:
  uv run tools/make_battery_48v_desay_decals.py [out_dir]     (default assets/battery_48v_desay/textures)

Writes two PNGs with alpha, at 24 px per millimetre of the real label:
  label_main.png  122 x 74 mm  dark grey printed rating/warning label on the lid
  label_qr.png     16 x 56 mm  white QR/serial sticker left of it

Text, line positions and proportions are read off a top-view photo of a real pack. The model
number is only partly legible there ("DS-MS002-4815" is the best reading). The QR code is a
generated look-alike of the serial lines, not a copy of the real (unreadable) code.
"""
import os, sys, random
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import qrcode

PX = 24  # pixels per millimetre
OUT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else "assets/battery_48v_desay/textures")
os.makedirs(OUT, exist_ok=True)


def find_font(env, candidates):
    p = os.environ.get(env)
    if p and os.path.exists(p):
        return p
    for c in candidates:
        if os.path.exists(c):
            return c
    sys.exit(f"no font found for {env}; install one of {candidates[:2]} or set {env}=/path/to/font")


MONO = find_font("BATTERY_MONO_FONT", [
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf",
    "/System/Library/Fonts/Menlo.ttc",
    "C:/Windows/Fonts/consola.ttf",
])
SANS = find_font("BATTERY_SANS_FONT", [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    "/System/Library/Fonts/Helvetica.ttc",
    "C:/Windows/Fonts/arial.ttf",
])

INK_LIGHT = (222, 222, 220, 255)   # printed text on the dark label
INK_DIM = (196, 196, 194, 255)     # the small paragraphs print slightly greyer
INK_DARK = (22, 22, 24, 255)       # QR sticker


def text_img(text, font_path, fill, size=160, stroke=0):
    f = ImageFont.truetype(font_path, size)
    l, t, r, b = f.getbbox(text, stroke_width=stroke)
    im = Image.new("RGBA", (r - l + 8, b - t + 8), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((4 - l, 4 - t), text, font=f, fill=fill, stroke_width=stroke, stroke_fill=fill)
    return im.crop(im.getbbox())


def put_text(canvas, text, font_path, box, fill, stroke=0):
    """Draw text stretched to fill box = (x0, y0, x1, y1) in fractions of the canvas."""
    W, H = canvas.size
    x0, y0, x1, y1 = box[0] * W, box[1] * H, box[2] * W, box[3] * H
    im = text_img(text, font_path, fill, stroke=stroke)
    im = im.resize((max(int(x1 - x0), 1), max(int(y1 - y0), 1)), Image.LANCZOS)
    canvas.alpha_composite(im, (int(x0), int(y0)))


def finish(im, name, blur=0.6):
    a = im.getchannel("A")
    rgb = im.convert("RGB").filter(ImageFilter.GaussianBlur(blur))  # print softness
    out = rgb.convert("RGBA")
    out.putalpha(a)
    p = os.path.join(OUT, name)
    out.save(p, optimize=True)
    print("wrote", p, out.size)


# ------------------------------------------------------------------ main label
# Positions were measured on a 1264 x 762 px crop of the label (photo zoomed 4x); px() turns
# them into fractions of the label.
CW, CH = 1264.0, 762.0


def px(x0, y0, x1, y1):
    return (x0 / CW, y0 / CH, x1 / CW, y1 / CH)


LINES = [
    # text, (x0, y0, x1, y1) in crop px, font, colour, stroke
    ("Lithium-ion Rechargeable Battery", (74, 17, 920, 57), MONO, INK_LIGHT, 2),
    ("Red +", (987, 12, 1052, 26), MONO, INK_DIM, 0),
    ("Black -", (1127, 12, 1217, 26), MONO, INK_DIM, 0),
    ("Model: DS-MS002-4815   Nominal Voltage: 48V dc   Capacity: 15.6Ah", (27, 72, 877, 90), MONO, INK_DIM, 0),
    ("Rated Power: 748.8Wh", (27, 102, 250, 122), MONO, INK_DIM, 0),
    ("Type: 13S6P", (357, 102, 502, 122), MONO, INK_DIM, 0),
    ("Lithium Ion Battery/Battery Caution", (85, 132, 868, 167), MONO, INK_LIGHT, 1),
    ("AVERTISSEMENT", (888, 130, 1160, 163), SANS, INK_LIGHT, 1),
    ("Do not disassemble the battery without professional guidance.", (27, 184, 932, 200), MONO, INK_DIM, 0),
    ("Use only the specified charger.", (27, 212, 387, 230), MONO, INK_DIM, 0),
    ("The battery should only be used and stored under recommended environment to ensure the service",
     (27, 240, 1232, 260), MONO, INK_DIM, 0),
    ("life", (32, 272, 82, 290), MONO, INK_DIM, 0),
    ("In order to extend the lifetime of the battery, it is optimal to charge the battery before Soc",
     (32, 300, 1232, 320), MONO, INK_DIM, 0),
    ("falls below 20%.", (32, 332, 232, 350), MONO, INK_DIM, 0),
    ("When the battery is not in use for more than one week, please disconnect the battery from the",
     (27, 367, 1227, 384), MONO, INK_DIM, 0),
    ("vehicle and performs full charge at least one time 1 months.", (27, 397, 797, 417), MONO, INK_DIM, 0),
    ("The battery should be protected from penetrated, dropping,squeezing in case of leaking",
     (27, 430, 1137, 447), MONO, INK_DIM, 0),
    ("over-heating, smoking, firing or explosion.", (27, 452, 532, 469), MONO, INK_DIM, 0),
    ("WARNING:To reduce the risk of injury, user must read instruction manual.", (27, 480, 927, 500), MONO, INK_DIM, 0),
    ("UN38.3", (250, 560, 482, 612), SANS, INK_LIGHT, 1),
    ("MSDS", (607, 560, 762, 612), SANS, INK_LIGHT, 1),
    ("IEC: 13INR19/66-6", (37, 657, 337, 687), MONO, INK_LIGHT, 1),
    ("Manufacturer: Huizhou Desay Battery Co.,Ltd.", (37, 707, 807, 737), MONO, INK_LIGHT, 1),
]


def ce_mark(d, W, H):
    # two open circles: C and E (E gets its middle bar)
    x0, y0, x1, y1 = [v * s for v, s in zip(px(832, 557, 940, 622), (W, H, W, H))]
    h = y1 - y0
    w = max(3, int(h * 0.12))
    for k, cx in enumerate((x0 + h * 0.42, x1 - h * 0.42)):
        bb = (cx - h * 0.42, y0, cx + h * 0.42, y1)
        d.arc(bb, 50, 310, fill=INK_LIGHT, width=w)
        if k:
            d.line((cx - h * 0.30, (y0 + y1) / 2, cx + h * 0.12, (y0 + y1) / 2), fill=INK_LIGHT, width=w)


def wheelie_bin(d, W, H):
    """Crossed-out wheelie bin (WEEE), outline drawn in the label's light ink."""
    def P(x, y):
        return (x / CW * W, y / CH * H)
    w = max(3, int(W * 0.0028))
    # lid and handle
    d.line([P(1015, 525), P(1170, 525)], fill=INK_LIGHT, width=w)
    d.rounded_rectangle([P(1060, 497), P(1120, 525)], radius=int(W * 0.004), outline=INK_LIGHT, width=w)
    d.line([P(1150, 515), P(1180, 515), P(1180, 560)], fill=INK_LIGHT, width=w)
    # body (tapered)
    d.polygon([P(1028, 535), P(1158, 535), P(1140, 700), P(1048, 700)], outline=INK_LIGHT, width=w)
    d.line([P(1080, 575), P(1105, 575)], fill=INK_LIGHT, width=w + 2)
    # wheel
    d.ellipse([P(1128, 680), P(1162, 712)], outline=INK_LIGHT, width=w)
    # cross
    d.line([P(940, 470), P(1235, 745)], fill=INK_LIGHT, width=w)
    d.line([P(1235, 470), P(955, 745)], fill=INK_LIGHT, width=w)


def warning_triangle(im, W, H):
    d = ImageDraw.Draw(im)
    x0, y0, x1, y1 = [v * s for v, s in zip(px(34, 137, 77, 170), (W, H, W, H))]
    d.polygon([((x0 + x1) / 2, y0), (x1, y1), (x0, y1)], fill=(236, 190, 40, 255))
    cx = (x0 + x1) / 2
    d.line((cx, y0 + (y1 - y0) * 0.35, cx, y0 + (y1 - y0) * 0.72), fill=(20, 20, 20, 255), width=max(2, int(W * 0.002)))
    d.ellipse((cx - 2, y1 - (y1 - y0) * 0.2, cx + 2, y1 - (y1 - y0) * 0.1), fill=(20, 20, 20, 255))


def main_label():
    W, H = int(122 * PX), int(74 * PX)
    rnd = random.Random(11)
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    # dark grey printed film; top-left corner chamfered as on the real label
    ch = int(0.055 * W)
    shape = Image.new("L", (W, H), 0)
    ImageDraw.Draw(shape).polygon([(ch, 0), (W, 0), (W, H), (0, H), (0, ch)], fill=255)
    film = Image.new("RGBA", (W, H), (70, 70, 72, 255))
    fd = ImageDraw.Draw(film)
    for _ in range(int(W * H * 0.04)):   # faint print grain
        x, y = rnd.randrange(W), rnd.randrange(H)
        v = rnd.randint(60, 82)
        fd.point((x, y), fill=(v, v, v + 2, 255))
    im.paste(film, (0, 0), shape)
    d = ImageDraw.Draw(im)
    # thin lighter border line just inside the edge
    m = int(0.004 * W)
    d.line([(ch + m, m), (W - m, m), (W - m, H - m), (m, H - m), (m, ch + m), (ch + m, m)], fill=(98, 98, 100, 255), width=2)
    for text, box, font, col, stroke in LINES:
        put_text(im, text, font, px(*box), col, stroke)
    warning_triangle(im, W, H)
    ce_mark(d, W, H)
    wheelie_bin(d, W, H)
    finish(im, "label_main.png")


# ------------------------------------------------------------------ QR / serial sticker
def qr_label():
    W, H = int(16 * PX), int(56 * PX)
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    paper = Image.new("L", (W, H), 0)
    ImageDraw.Draw(paper).rounded_rectangle((0, 0, W - 1, H - 1), int(1.6 * PX), fill=255)
    im.paste(Image.new("RGBA", (W, H), (246, 247, 243, 255)), (0, 0), paper)
    # The sticker is printed sideways: QR and three text lines read top-to-bottom.
    # Draw that strip landscape, then rotate it a quarter turn clockwise onto the sticker.
    SW, SH = int(40 * PX), int(13 * PX)
    strip = Image.new("RGBA", (SW, SH), (0, 0, 0, 0))
    q = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_L, box_size=1, border=0)
    q.add_data("09001902C0B20009D003")
    q.make(fit=True)
    mtx = q.get_matrix()
    n = len(mtx)
    qs = int(11 * PX)
    qim = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    for y, row in enumerate(mtx):
        for x, v in enumerate(row):
            if v:
                qim.putpixel((x, y), INK_DARK)
    strip.alpha_composite(qim.resize((qs, qs), Image.NEAREST), (0, int(1 * PX)))
    tx = qs + int(0.5 * PX)
    for k, line in enumerate(("09001902", "C0B20009", "D003")):
        ln = len(line) / 8.0
        y0 = 1.6 + k * 2.3
        put_text(strip, line, MONO, (tx / SW, y0 / 13, (tx + 8.0 * PX * ln) / SW, (y0 + 1.6) / 13), INK_DARK, 0)
    strip = strip.rotate(-90, expand=True, resample=Image.BICUBIC)
    im.alpha_composite(strip, (int(1.6 * PX), int(9 * PX)))
    finish(im, "label_qr.png", blur=0.7)


main_label()
qr_label()
