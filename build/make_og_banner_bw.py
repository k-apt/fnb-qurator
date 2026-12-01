#!/usr/bin/env python3
"""맛.zip OG 배너 — 블랙앤화이트 에디토리얼 (1200x630)."""
import os
from PIL import Image, ImageDraw, ImageFont

W, H = 1200, 630
BLACK = (10, 10, 10)
GRAY = (110, 110, 110)
LGRAY = (150, 150, 150)
LINE = (225, 225, 225)

SERIF = "/usr/share/fonts/pickle-hwp/NotoSerifCJKkr-Regular.otf"
SANS = "/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.otf"

here = os.path.dirname(os.path.abspath(__file__))
root = os.path.dirname(here)
OUTS = [os.path.join(root, "public", "og-banner-bw-v3.png"),
        os.path.join(root, "og-banner-bw-v3.png")]

img = Image.new("RGB", (W, H), (255, 255, 255))
d = ImageDraw.Draw(img)
boxes = []


def fnt(path, size):
    return ImageFont.truetype(path, size)


def tracked(draw, xy, text, fnt, fill, tracking=0):
    x, y = xy
    pen = x
    bbs = []
    for ch in text:
        bb = draw.textbbox((pen, y), ch, font=fnt)
        bbs.append(bb)
        draw.text((pen, y), ch, font=fnt, fill=fill)
        pen += draw.textlength(ch, font=fnt) + tracking
    if not bbs:
        return (x, y, x, y)
    return (min(b[0] for b in bbs), min(b[1] for b in bbs),
            max(b[2] for b in bbs), max(b[3] for b in bbs))


def track_w(draw, text, fnt, tracking=0):
    return sum(draw.textlength(ch, font=fnt) for ch in text) + tracking * max(0, len(text) - 1)


# ------------------------------------------------ top black bar
BAR = 96
d.rectangle([0, 0, W, BAR], fill=BLACK)

f_bm = fnt(SERIF, 42)
d.text((64, 22), "맛", font=f_bm, fill=(255, 255, 255))
w_bm = d.textlength("맛", font=f_bm)
f_bz = fnt(SERIF, 32)
d.text((64 + int(w_bm) + 3, 32), ".zip", font=f_bz, fill=(255, 255, 255))
boxes.append(("wordmark", d.textbbox((64, 22), "맛.zip", font=f_bm)))

f_bar = fnt(SANS, 11)
t = "GLOBAL TABLE · 6 COUNTRIES"
tw = track_w(d, t, f_bar, 4)
tracked(d, (W - 64 - tw, 43), t, f_bar, (185, 185, 185), tracking=4)
boxes.append(("bar-right", (W - 64 - tw, 40, W - 64, 60)))

# ------------------------------------------------ kicker
KY = 156
f_kick = fnt(SANS, 11.5)
t = "2026 WINTER · WORLD TABLE"
bb = tracked(d, (64, KY), t, f_kick, GRAY, tracking=5)
boxes.append(("kicker", bb))

# ------------------------------------------------ headline
f_head = fnt(SERIF, 54)
lines = ["세계의 한 끼를,", "데이터로 고릅니다"]
LH = 72
y = 196
for ln in lines:
    bb = d.textbbox((64, y), ln, font=f_head)
    d.text((64, y), ln, font=f_head, fill=BLACK)
    boxes.append(("head:" + ln, bb))
    y += LH

# ------------------------------------------------ subline
f_sub = fnt(SANS, 17)
sub = "한국 1,243,020 · 일본 75,864 · 중화권 6,409 · 프랑스 8,099곳"
bb = d.textbbox((64, 372), sub, font=f_sub)
d.text((64, 372), sub, font=f_sub, fill=(80, 80, 80))
boxes.append(("sub", bb))

# ------------------------------------------------ rule
d.line([(64, 424), (W - 64, 424)], fill=BLACK, width=1)

# ------------------------------------------------ stats
stats = [("1,333,392", "통합 매장"), ("6", "국가·권역"), ("12", "가이드·큐레이션 채널")]
f_num = fnt(SERIF, 38)
f_lab = fnt(SANS, 10.5)
xs = [64, 470, 730]
SY = 448
for (num, lab), x in zip(stats, xs):
    bn = d.textbbox((x, SY), num, font=f_num)
    d.text((x, SY), num, font=f_num, fill=BLACK)
    bl = tracked(d, (x, SY + 52), lab, f_lab, LGRAY, tracking=2.4)
    boxes.append((f"stat {num}", (min(bn[0], bl[0]), bn[1], max(bn[2], bl[2]), bl[3])))

for x in (430, 690):
    d.line([(x, SY + 6), (x, SY + 62)], fill=LINE, width=1)

# ------------------------------------------------ bottom city line
f_city = fnt(SANS, 9.5)
t = "SEOUL · TOKYO · SHANGHAI · HONG KONG · TAIPEI · PARIS"
bb = tracked(d, (64, 566), t, f_city, LGRAY, tracking=3)
boxes.append(("cities", bb))

# ------------------------------------------------ frame + save
d.line([(0, H - 1), (W, H - 1)], fill=BLACK, width=1)
for o in OUTS:
    os.makedirs(os.path.dirname(o), exist_ok=True)
    img.save(o, "PNG", optimize=True)

# ------------------------------------------------ pixel verification
report, ok = [], True
for name, (x0, y0, x1, y1) in boxes:
    inside = x0 >= 0 and y0 >= 0 and x1 <= W and y1 <= H
    margin = x1 <= W - 40 and x0 >= 20
    report.append(f"{name[:34]:36s} bbox=({x0},{y0},{x1},{y1}) inside={inside} margin={margin}")
    ok = ok and inside and margin

order = sorted(boxes, key=lambda b: b[1][1])
for a, b in zip(order, order[1:]):
    h_overlap = min(a[1][2], b[1][2]) > max(a[1][0], b[1][0])
    v_overlap = a[1][3] > b[1][1]
    if h_overlap and v_overlap:
        report.append(f"OVERLAP: {a[0]} -> {b[0]}")
        ok = False

print("\n".join(report))
print("size:", Image.open(OUTS[0]).size, "file:", OUTS[0])
print("CHECK:", "PASS" if ok else "FAIL")
