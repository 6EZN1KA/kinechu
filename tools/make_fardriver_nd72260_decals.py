# /// script
# requires-python = ">=3.9"
# dependencies = ["pillow>=10", "qrcode>=7", "python-barcode>=0.15"]
# ///
"""Draw the sticker textures for the Fardriver ND72260 controller model.

Usage:
  uv run tools/make_fardriver_nd72260_decals.py [out_dir]     (default assets/fardriver_nd72260/textures)

Writes three PNGs with alpha, at 40 px per millimetre of the real sticker:
  label_main.png   41.0 x 21.5 mm  white model label (ND72260_80_A_H943, barcode, QR)
  label_brand.png  16.4 x 21.5 mm  black/silver "fardriver" anti-counterfeit sticker
  label_qc.png     12.0 x 12.0 mm  round QC sticker "检 08"

Text, layout and proportions are read off photos of a real unit. The QR codes and the
barcode are generated (Code 128 / QR of the serial number); the real codes are not
legible in the photos, so they are look-alikes, not copies.

Needs a font with Chinese glyphs: WenQuanYi Zen Hei or Noto Sans CJK (searched in the
usual Linux/macOS/Windows places), or pass one with FARDRIVER_CJK_FONT=/path/font.ttc.
"""
import os, sys, math, random
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import qrcode
import barcode

PX = 40  # pixels per millimetre
OUT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else "assets/fardriver_nd72260/textures")
os.makedirs(OUT, exist_ok=True)

SERIAL = "JSWX05240831JAEG6288"
INK = (24, 24, 26, 255)


def find_font(env, candidates):
    p = os.environ.get(env)
    if p and os.path.exists(p):
        return p
    for c in candidates:
        if os.path.exists(c):
            return c
    sys.exit(f"no font found for {env}; install one of {candidates[:2]} or set {env}=/path/to/font")


CJK = find_font("FARDRIVER_CJK_FONT", [
    "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/noto-cjk/NotoSansCJK-Regular.ttc",
    "/System/Library/Fonts/PingFang.ttc",
    "C:/Windows/Fonts/msyh.ttc",
])
SERIF = find_font("FARDRIVER_SERIF_FONT", [
    "/usr/share/fonts/truetype/liberation/LiberationSerif-Regular.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf",
    "/System/Library/Fonts/Times.ttc",
    "C:/Windows/Fonts/times.ttf",
])
MONO = find_font("FARDRIVER_MONO_FONT", [
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf",
    "/System/Library/Fonts/Menlo.ttc",
    "C:/Windows/Fonts/consola.ttf",
])


def text_img(text, font_path, fill, size=200, stroke=0):
    f = ImageFont.truetype(font_path, size)
    l, t, r, b = f.getbbox(text, stroke_width=stroke)
    im = Image.new("RGBA", (r - l + 8, b - t + 8), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((4 - l, 4 - t), text, font=f, fill=fill, stroke_width=stroke, stroke_fill=fill)
    return im.crop(im.getbbox())


def put_text(canvas, text, font_path, box, fill=INK, stroke=0, keep_aspect=False):
    """Draw text stretched to fill box = (x0, y0, x1, y1) in fractions of the canvas."""
    W, H = canvas.size
    x0, y0, x1, y1 = box[0] * W, box[1] * H, box[2] * W, box[3] * H
    im = text_img(text, font_path, fill, stroke=stroke)
    bw, bh = int(x1 - x0), int(y1 - y0)
    if keep_aspect:
        s = min(bw / im.width, bh / im.height)
        bw, bh = int(im.width * s), int(im.height * s)
    im = im.resize((max(bw, 1), max(bh, 1)), Image.LANCZOS)
    canvas.alpha_composite(im, (int(x0), int(y0)))


def qr_img(data, size_px, border=0):
    q = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=1, border=border)
    q.add_data(data)
    q.make(fit=True)
    m = q.get_matrix()
    n = len(m)
    im = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    for y, row in enumerate(m):
        for x, v in enumerate(row):
            if v:
                im.putpixel((x, y), INK)
    return im.resize((size_px, size_px), Image.NEAREST)


def rounded_mask(size, r):
    m = Image.new("L", size, 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, size[0] - 1, size[1] - 1), r, fill=255)
    return m


def finish(im, name, blur=0.7):
    a = im.getchannel("A")
    rgb = im.convert("RGB").filter(ImageFilter.GaussianBlur(blur))  # print softness
    out = rgb.convert("RGBA")
    out.putalpha(a)
    p = os.path.join(OUT, name)
    out.save(p, optimize=True)
    print("wrote", p, out.size)


# ------------------------------------------------------------------ main label
def gear_logo(canvas, cx, cy, r):
    d = ImageDraw.Draw(canvas)
    teeth = 10
    pts = []
    for k in range(teeth * 4):
        a = 2 * math.pi * k / (teeth * 4)
        rr = r if (k // 2) % 2 == 0 else r * 0.80
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    d.polygon(pts, fill=INK)
    d.ellipse((cx - r * 0.62, cy - r * 0.62, cx + r * 0.62, cy + r * 0.62), fill=(250, 250, 248, 255))
    # infinity sign: two loops
    w = max(2, int(r * 0.11))
    for sx in (-1, 1):
        ex = cx + sx * r * 0.24
        d.ellipse((ex - r * 0.24, cy - r * 0.2, ex + r * 0.24, cy + r * 0.2), outline=INK, width=w)


def main_label():
    W, H = int(41.0 * PX), int(21.5 * PX)
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    paper = Image.new("RGBA", (W, H), (250, 250, 247, 255))
    im.paste(paper, (0, 0), rounded_mask((W, H), int(1.6 * PX)))
    d = ImageDraw.Draw(im)
    gear_logo(im, 0.068 * W, 0.14 * H, 0.034 * W)
    d.rectangle((0.137 * W, 0.045 * H, 0.427 * W, 0.235 * H), fill=INK)
    put_text(im, "南京远驱", CJK, (0.147, 0.065, 0.418, 0.215), fill=(250, 250, 247, 255), stroke=2)
    put_text(im, "永磁同步控制器", CJK, (0.44, 0.095, 0.685, 0.205), stroke=1)
    put_text(im, "型号:ND72260_80_A_H943", CJK, (0.034, 0.27, 0.655, 0.415), stroke=2)
    put_text(im, "线电流/相电流:80A/260A", CJK, (0.034, 0.465, 0.48, 0.565), stroke=1)
    put_text(im, "电压:72V", CJK, (0.52, 0.465, 0.685, 0.565), stroke=1)
    put_text(im, "温馨提示: 拆壳无标签不予保修", CJK, (0.034, 0.645, 0.51, 0.72), stroke=1)
    put_text(im, "NS12-CDMP", MONO, (0.53, 0.63, 0.86, 0.72), stroke=1)
    # Code 128 barcode of the serial number
    code = barcode.get("code128", SERIAL)
    mods = "".join(code.build())
    x0, x1, y0, y1 = 0.197 * W, 0.872 * W, 0.742 * H, 0.83 * H
    mw = (x1 - x0) / len(mods)
    for i, c in enumerate(mods):
        if c == "1":
            d.rectangle((x0 + i * mw, y0, x0 + (i + 1) * mw - 0.5, y1), fill=INK)
    put_text(im, "编号:" + SERIAL, CJK, (0.05, 0.855, 0.79, 0.955), stroke=2)
    # QR with a small round logo patch in the middle, like the real one
    qs = int(0.255 * W)
    q = qr_img("ND72260_80_A_H943 " + SERIAL, qs)
    qx, qy = int(0.705 * W), int(0.045 * H)
    im.alpha_composite(q, (qx, qy))
    c = (qx + qs / 2, qy + qs / 2)
    rr = qs * 0.13
    d.rounded_rectangle((c[0] - rr, c[1] - rr, c[0] + rr, c[1] + rr), int(rr * 0.3), fill=(250, 250, 247, 255), outline=INK, width=3)
    put_text(im, "远驱", CJK, ((c[0] - rr * 0.7) / W, (c[1] - rr * 0.45) / H, (c[0] + rr * 0.7) / W, (c[1] + rr * 0.45) / H))
    finish(im, "label_main.png")


# ------------------------------------------------------------------ brand sticker
def brand_label():
    W, H = int(16.4 * PX), int(21.5 * PX)
    rnd = random.Random(7)
    base = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    silver = Image.new("RGBA", (W, H), (205, 210, 214, 255))
    sd = ImageDraw.Draw(silver)
    for _ in range(9000):  # foil speckle of the scratch-off layer
        x, y = rnd.randrange(W), rnd.randrange(H)
        v = rnd.randint(170, 240)
        sd.point((x, y), fill=(v, v + 3, v + 6, 255))
    base.paste(silver, (0, 0), rounded_mask((W, H), int(1.0 * PX)))
    d = ImageDraw.Draw(base)
    # black upper part with a slightly ragged lower edge
    top = int(0.41 * H)
    pts = [(0, 0), (W, 0), (W, top)]
    for k in range(40, -1, -1):
        pts.append((W * k / 40, top + rnd.uniform(-3, 3)))
    blk = Image.new("L", (W, H), 0)
    ImageDraw.Draw(blk).polygon(pts, fill=255)
    m = Image.composite(rounded_mask((W, H), int(1.0 * PX)), Image.new("L", (W, H), 0), blk)
    base.paste(Image.new("RGBA", (W, H), (22, 23, 26, 255)), (0, 0), m)
    grey = (178, 180, 184, 255)
    d.arc((0.25 * W, 0.075 * H, 0.75 * W, 0.30 * H), 205, 335, fill=grey, width=4)
    put_text(base, "fardriver", SERIF, (0.10, 0.135, 0.90, 0.245), fill=grey)
    put_text(base, "远驱科技", CJK, (0.12, 0.28, 0.88, 0.385), fill=grey)
    # QR, bottom rows hidden under the printed band
    qs = int(0.62 * W)
    q = qr_img("fardriver " + SERIAL, qs)
    keep = int(0.30 * H)
    base.alpha_composite(q.crop((0, 0, qs, keep)), (int((W - qs) / 2), int(0.475 * H)))
    put_text(base, "刮涂层 查真伪", CJK, (0.09, 0.855, 0.91, 0.955), fill=(40, 42, 48, 255))
    finish(base, "label_brand.png")


# ------------------------------------------------------------------ QC sticker
def qc_label():
    S = int(12 * PX)
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse((0, 0, S - 1, S - 1), fill=(236, 228, 214, 255))
    put_text(im, "检", CJK, (0.33, 0.14, 0.67, 0.46), stroke=1, keep_aspect=True)
    d.line((0.22 * S, 0.5 * S, 0.78 * S, 0.5 * S), fill=INK, width=5)
    put_text(im, "08", MONO, (0.34, 0.55, 0.66, 0.83))
    # stuck on the side face rotated a quarter turn (its top points to the heatsink)
    im = im.rotate(90, resample=Image.BICUBIC)
    finish(im, "label_qc.png", blur=0.9)


main_label()
brand_label()
qc_label()
