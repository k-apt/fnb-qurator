#!/usr/bin/env python3
"""Global OG banner (1200x630) — 맛.zip WORLD TABLE edition.

Same editorial tone as the Korean banner (navy / burgundy spine / ivory serif)
but the copy now covers the whole curation: 한국 · 일본 · 중화권 + 프랑스 확장.
"""
from PIL import Image, ImageDraw, ImageFont, ImageOps
import os

W, H = 1200, 630
NAVY = (22, 33, 56)
NAVY_DARK = (15, 22, 38)
BURGUNDY = (109, 29, 42)
BURGUNDY_DARK = (74, 17, 27)
IVORY = (246, 242, 234)
BODY = (216, 208, 191)
LABEL = (169, 156, 130)
GOLD = (185, 152, 94)

SERIF = "/usr/share/fonts/pickle-hwp/NotoSerifCJKkr-Regular.otf"
SANS = "/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.otf"

here = os.path.dirname(os.path.abspath(__file__))
root = os.path.dirname(os.path.dirname(here))
OUT = os.path.join(root, "og-banner-matzip.png")
PHOTO = os.path.join(root, "photo1.png")

grad = Image.new("RGB", (1, H))
for y in range(H):
    t = y / (H - 1)
    grad.putpixel((0, y), tuple(int(NAVY[i] * (1 - 0.35 * t) + NAVY_DARK[i] * 0.35 * t) for i in range(3)))
img = grad.resize((W, H))

PANEL_X = 700
SPINE_W = 10
spine_x = PANEL_X - SPINE_W
pw, ph = W - PANEL_X, H
photo = Image.open(PHOTO).convert("RGB")
photo = ImageOps.fit(photo, (pw, ph), method=Image.LANCZOS, centering=(0.52, 0.55))
mask = Image.new("L", (pw, 1), 255)
for x in range(44):
    mask.putpixel((x, 0), int(255 * (x / 44) ** 1.6))
mask = mask.resize((pw, ph))
img.paste(photo, (PANEL_X, 0), mask)

shade = Image.new("RGBA", (pw, ph), (0, 0, 0, 0))
sd = ImageDraw.Draw(shade)
for y in range(ph):
    a = int(58 * (y / ph) ** 2)
    sd.line([(0, y), (pw, y)], fill=(10, 14, 24, a))
for x in range(60):
    a = int(120 * (1 - x / 60) ** 2)
    sd.line([(x, 0), (x, ph)], fill=(8, 12, 20, a))
img.paste(Image.alpha_composite(img.crop((PANEL_X, 0, W, H)).convert("RGBA"), shade).convert("RGB"), (PANEL_X, 0))

d = ImageDraw.Draw(img)
for x in range(spine_x, PANEL_X):
    t = (x - spine_x) / max(1, SPINE_W - 1)
    d.line([(x, 0), (x, H)], fill=tuple(int(BURGUNDY[i] * (1 - t) + BURGUNDY_DARK[i] * t) for i in range(3)))
d.line([(spine_x + 1, 0), (spine_x + 1, H)], fill=(126, 100, 62))
d.line([(PANEL_X - 1, 0), (PANEL_X - 1, H)], fill=(138, 43, 58))


def font(path, size):
    return ImageFont.truetype(path, size)


def tracked(draw, xy, text, fnt, fill, tracking=0):
    x, y = xy
    if not tracking:
        draw.text((x, y), text, font=fnt, fill=fill)
        return draw.textbbox((x, y), text, font=fnt)
    pen, boxes = x, []
    for ch in text:
        boxes.append(draw.textbbox((pen, y), ch, font=fnt))
        draw.text((pen, y), ch, font=fnt, fill=fill)
        pen += draw.textlength(ch, font=fnt) + tracking
    return (min(b[0] for b in boxes), min(b[1] for b in boxes),
            max(b[2] for b in boxes), max(b[3] for b in boxes))


LM = 74
RIGHT_LIMIT = 640
boxes = []

# wordmark
f_brand = font(SERIF, 45)
bb = d.textbbox((LM, 42), "맛", font=f_brand)
d.text((LM, 42), "맛", font=f_brand, fill=IVORY)
w1 = d.textlength("맛", font=f_brand)
f_zip = font(SERIF, 33)
zbb = d.textbbox((LM + int(w1) + 6, 51), ".zip", font=f_zip)
d.text((LM + int(w1) + 6, 51), ".zip", font=f_zip, fill=GOLD)
boxes.append(("맛.zip", (bb[0], bb[1], zbb[2], zbb[3])))

f_sub = font(SANS, 11)
boxes.append(("sub", tracked(d, (LM + 2, 102), "SEOUL · GLOBAL TABLE", f_sub, (150, 139, 118), tracking=4)))

# region flags line
f_flag = font(SANS, 14)
boxes.append(("flags", tracked(d, (LM, 133), "한국 · 일본 · 중국 본토 · 홍콩·마카오 · 대만  +  프랑스", f_flag, (198, 186, 165), tracking=1)))

# kicker
KY = 186
d.rectangle([LM, KY + 3, LM + 7, KY + 10], fill=BURGUNDY)
f_kick = font(SANS, 12)
boxes.append(("kicker", tracked(d, (LM + 19, KY), "2026 WINTER · WORLD TABLE", f_kick, GOLD, tracking=5)))

# headline
HEAD_TOP = 220
f_head = font(SERIF, 52)
LINE_H = int(52 * 1.42)
boxes.append(("head1", d.textbbox((LM, HEAD_TOP), "세계의 한 끼를,", font=f_head)))
d.text((LM, HEAD_TOP), "세계의 한 끼를,", font=f_head, fill=IVORY)
boxes.append(("head2", d.textbbox((LM, HEAD_TOP + LINE_H), "데이터로 고릅니다", font=f_head)))
d.text((LM, HEAD_TOP + LINE_H), "데이터로 고릅니다", font=f_head, fill=IVORY)

# sub copy
SUB_TOP = 388
f_sub2 = font(SANS, 15.5)
s1 = "한국 124만 · 일본 59,178 · 중화권 6,409곳"
s2 = "미쉐린 · 타베로그 · 흑진주 · 블루리본 교차 — 한 문장이면  TOP 5"
boxes.append(("sub1", d.textbbox((LM, SUB_TOP), s1, font=f_sub2)))
d.text((LM, SUB_TOP), s1, font=f_sub2, fill=BODY)
boxes.append(("sub2", d.textbbox((LM, SUB_TOP + 26), s2, font=f_sub2)))
d.text((LM, SUB_TOP + 26), s2, font=f_sub2, fill=BODY)

# hairline
RULE_Y = 466
d.line([(LM, RULE_Y), (LM + 446, RULE_Y)], fill=(120, 100, 68), width=1)

# stats
STAT_TOP = 492
f_num = font(SERIF, 26)
f_lab = font(SANS, 11)
stats = [("130만", "통합 매장"), ("621", "미쉐린·흑진주"), ("5", "국가·권역")]
xs = [LM, LM + 168, LM + 340]
for (num, lab), x in zip(stats, xs):
    bn = d.textbbox((x, STAT_TOP), num, font=f_num)
    d.text((x, STAT_TOP), num, font=f_num, fill=IVORY)
    bl = d.textbbox((x, STAT_TOP + 34), lab, font=f_lab)
    d.text((x, STAT_TOP + 34), lab, font=f_lab, fill=LABEL)
    boxes.append((f"stat {num}", (min(bn[0], bl[0]), bn[1], max(bn[2], bl[2]), bl[3])))
for x in (LM + 152, LM + 320):
    d.line([(x, STAT_TOP + 3), (x, STAT_TOP + 52)], fill=(58, 70, 96), width=1)

d.rectangle([0, H - 5, spine_x, H - 1], fill=BURGUNDY)
img.save(OUT, "PNG", optimize=True)

report, ok = [], True
for name, (x0, y0, x1, y1) in boxes:
    inside = x0 >= 0 and y0 >= 0 and x1 <= W and y1 <= H
    panel = x1 <= RIGHT_LIMIT
    report.append(f"{name:10s} bbox=({x0},{y0},{x1},{y1}) inside={inside} left_of_photo={panel}")
    ok = ok and inside and panel
order = sorted(boxes, key=lambda b: b[1][1])
for a, b in zip(order, order[1:]):
    if min(a[1][2], b[1][2]) > max(a[1][0], b[1][0]) and a[1][3] > b[1][1]:
        report.append(f"VERTICAL OVERLAP: {a[0]} -> {b[0]}")
        ok = False
print("\n".join(report))
print("size:", Image.open(OUT).size, "file:", OUT)
print("CHECK:", "PASS" if ok else "FAIL")
