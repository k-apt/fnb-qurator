#!/usr/bin/env python3
"""MÉNU OG 공유 배너 (1200x630) 생성 — deep navy / deep burgundy / editorial serif."""
from PIL import Image, ImageDraw, ImageFont, ImageOps, ImageFilter
import os

W, H = 1200, 630
NAVY = (22, 33, 56)          # #162138
NAVY_DARK = (15, 22, 38)
BURGUNDY = (109, 29, 42)     # #6D1D2A
BURGUNDY_DARK = (74, 17, 27)
IVORY = (246, 242, 234)      # #F6F2EA
BODY = (216, 208, 191)       # #D8D0BF
LABEL = (169, 156, 130)      # #A99C82
GOLD = (185, 152, 94)        # #B9985E

SERIF = "/usr/share/fonts/pickle-hwp/NotoSerifCJKkr-Regular.otf"
SANS = "/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.otf"

here = os.path.dirname(os.path.abspath(__file__))
root = os.path.dirname(here)
OUT = os.path.join(root, "public", "og-banner.png")
PHOTO = os.path.join(root, "photo1.png")

img = Image.new("RGB", (W, H), NAVY)

# ---------------------------------------------------------------- background
# 부드러운 세로 그라데이션 (위는 살짝 밝은 네이비, 아래는 더 깊은 네이비)
grad = Image.new("RGB", (1, H))
for y in range(H):
    t = y / (H - 1)
    c = tuple(int(NAVY[i] * (1 - 0.35 * t) + NAVY_DARK[i] * 0.35 * t) for i in range(3))
    grad.putpixel((0, y), c)
img = grad.resize((W, H))

# ---------------------------------------------------------------- photo panel
PANEL_X = 700            # 사진 시작
SPINE_W = 10             # 버건디 책등
spine_x = PANEL_X - SPINE_W

pw, ph = W - PANEL_X, H
photo = Image.open(PHOTO).convert("RGB")
photo = ImageOps.fit(photo, (pw, ph), method=Image.LANCZOS, centering=(0.52, 0.55))

# 사진은 스파인에서 곧게 시작하고, 왼쪽 44px만 어둡게 눌러 깊이를 준다
shadow_w = 44
mask = Image.new("L", (pw, 1), 255)
for x in range(shadow_w):
    mask.putpixel((x, 0), int(255 * (x / shadow_w) ** 1.6))
mask = mask.resize((pw, ph))
img.paste(photo, (PANEL_X, 0), mask)

# 사진 하단·좌측을 살짝 눌러 여백감을 준다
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

# 버건디 책등(스파인) — 네이비와 사진 사이의 에디토리얼 구분선
for x in range(spine_x, PANEL_X):
    t = (x - spine_x) / max(1, SPINE_W - 1)
    c = tuple(int(BURGUNDY[i] * (1 - t) + BURGUNDY_DARK[i] * t) for i in range(3))
    d.line([(x, 0), (x, H)], fill=c)
# 스파인 안쪽 옅은 골드 실선
d.line([(spine_x + 1, 0), (spine_x + 1, H)], fill=(126, 100, 62))
# 스파인 바깥쪽 밝은 버건디 실선 (네이비와 경계 정의)
d.line([(PANEL_X - 1, 0), (PANEL_X - 1, H)], fill=(138, 43, 58))


def font(path, size):
    return ImageFont.truetype(path, size)


def tracked(draw, xy, text, fnt, fill, tracking=0, anchor_left=True):
    """자간을 준 텍스트를 그리고 (x0, y0, x1, y1) bbox를 돌려준다."""
    x, y = xy
    if not tracking:
        draw.text((x, y), text, font=fnt, fill=fill)
        return draw.textbbox((x, y), text, font=fnt)
    pen = x
    boxes = []
    for ch in text:
        bb = draw.textbbox((pen, y), ch, font=fnt)
        boxes.append(bb)
        draw.text((pen, y), ch, font=fnt, fill=fill)
        pen += draw.textlength(ch, font=fnt) + tracking
    x0 = min(b[0] for b in boxes)
    y0 = min(b[1] for b in boxes)
    x1 = max(b[2] for b in boxes)
    y1 = max(b[3] for b in boxes)
    return (x0, y0, x1, y1)


LM = 74                       # 왼쪽 여백
RIGHT_LIMIT = 640             # 텍스트는 이 x를 넘지 않는다 (사진/스파인과 54px 여유)
boxes = []

# ---------------------------------------------------------------- wordmark
f_brand = font(SERIF, 45)
bb = d.textbbox((LM, 44), "맛", font=f_brand)
d.text((LM, 44), "맛", font=f_brand, fill=IVORY)
w1 = d.textlength("맛", font=f_brand)
f_zip = font(SERIF, 33)
zbb = d.textbbox((LM + int(w1) + 6, 53), ".zip", font=f_zip)
d.text((LM + int(w1) + 6, 53), ".zip", font=f_zip, fill=GOLD)
bb = (bb[0], bb[1], zbb[2], zbb[3])
boxes.append(("맛.zip", bb))

f_sub = font(SANS, 11)
bb = tracked(d, (LM + 2, 106), "SEOUL · NATIONAL TABLE", f_sub, (150, 139, 118), tracking=4)
boxes.append(("SEOUL · NATIONAL TABLE", bb))

# ---------------------------------------------------------------- kicker
KY = 176
d.rectangle([LM, KY + 3, LM + 7, KY + 10], fill=BURGUNDY)
f_kick = font(SANS, 12)
bb = tracked(d, (LM + 19, KY), "2026 WINTER · TABLE NOTE", f_kick, GOLD, tracking=5)
boxes.append(("kicker", bb))

# ---------------------------------------------------------------- headline
HEAD_TOP = 214
f_head = font(SERIF, 52)
line1 = "오늘의 한 끼를,"
line2 = "데이터로 고릅니다"
gap = 16
bb1 = d.textbbox((LM, HEAD_TOP), line1, font=f_head)
d.text((LM, HEAD_TOP), line1, font=f_head, fill=IVORY)
LINE_H = int(52 * 1.42)
bb2 = d.textbbox((LM, HEAD_TOP + LINE_H), line2, font=f_head)
d.text((LM, HEAD_TOP + LINE_H), line2, font=f_head, fill=IVORY)
boxes.append(("head1", bb1))
boxes.append(("head2", bb2))

# ---------------------------------------------------------------- sub copy
SUB_TOP = 384
f_sub2 = font(SANS, 16.5)
s1 = "전국 요식업 1,243,020곳 × 미쉐린 · 블루리본 · 큐레이션 10선"
s2 = "자연어로 물으면 바로, 오늘의 한 끼 TOP 5"
boxes_wordmark = True
bb_s1 = d.textbbox((LM, SUB_TOP), s1, font=f_sub2)
d.text((LM, SUB_TOP), s1, font=f_sub2, fill=BODY)
bb_s2 = d.textbbox((LM, SUB_TOP + 26), s2, font=f_sub2)
d.text((LM, SUB_TOP + 26), s2, font=f_sub2, fill=BODY)
boxes.append(("sub1", bb_s1))
boxes.append(("sub2", bb_s2))

# ---------------------------------------------------------------- gold hairline
RULE_Y = 466
d.line([(LM, RULE_Y), (LM + 446, RULE_Y)], fill=(120, 100, 68), width=1)

# ---------------------------------------------------------------- stats
STAT_TOP = 492
f_num = font(SERIF, 26)
f_lab = font(SANS, 11)
stats = [("626,761", "2개 이상 출처 교차"), ("311", "미쉐린 등재"), ("370", "시군구")]
xs = [LM, LM + 152, LM + 300]
for (num, lab), x in zip(stats, xs):
    bn = d.textbbox((x, STAT_TOP), num, font=f_num)
    d.text((x, STAT_TOP), num, font=f_num, fill=IVORY)
    bl = d.textbbox((x, STAT_TOP + 34), lab, font=f_lab)
    d.text((x, STAT_TOP + 34), lab, font=f_lab, fill=LABEL)
    boxes.append((f"stat {num}", (min(bn[0], bl[0]), bn[1], max(bn[2], bl[2]), bl[3])))
# 구분 세로 실선
for x in (LM + 138, LM + 286):
    d.line([(x, STAT_TOP + 3), (x, STAT_TOP + 52)], fill=(58, 70, 96), width=1)

# ---------------------------------------------------------------- bottom accent
# 아주 얇은 버건디 하단 라인 (좌측 패널에만)
d.rectangle([0, H - 5, spine_x, H - 1], fill=BURGUNDY)

img.save(OUT, "PNG", optimize=True)

# ---------------------------------------------------------------- verification
report = []
ok = True
for name, (x0, y0, x1, y1) in boxes:
    inside = x0 >= 0 and y0 >= 0 and x1 <= W and y1 <= H
    panel = x1 <= RIGHT_LIMIT
    report.append(f"{name:28s} bbox=({x0},{y0},{x1},{y1}) inside={inside} left_of_photo={panel}")
    ok = ok and inside and panel

# 세로 겹침 검사 (텍스트 블록끼리)
order = sorted(boxes, key=lambda b: b[1][1])
for a, b in zip(order, order[1:]):
    h_overlap = min(a[1][2], b[1][2]) > max(a[1][0], b[1][0])
    overlap = h_overlap and a[1][3] > b[1][1]
    if overlap:
        report.append(f"VERTICAL OVERLAP: {a[0]} -> {b[0]}")
        ok = False

# 사진/스파인 영역에 텍스트가 없는지
for name, (x0, y0, x1, y1) in boxes:
    if x1 > spine_x - 1:
        report.append(f"TEXT OVER SPINE/PHOTO: {name}")
        ok = False

print("\n".join(report))
print("size:", Image.open(OUT).size, "file:", OUT)
print("CHECK:", "PASS" if ok else "FAIL")
