"""이미지 품질 지표 계산 (배너·포스터·로고 판별 보조).

metric(im) -> dict(white, colorfulness, uniq, flat, edge, sat)
"""
import io
from PIL import Image, ImageFilter


def metric(im):
    im = im.convert('RGB')
    w, h = im.size
    sm = im.resize((96, 72), Image.BILINEAR)
    px = list(sm.getdata())
    n = len(px)
    wh = 0
    sat_sum = 0.0
    for r, g, b in px:
        mx, mn = max(r, g, b), min(r, g, b)
        if mn > 228 and (mx - mn) < 22:
            wh += 1
        sat_sum += mx - mn
    white = wh / n
    sat = sat_sum / n / 255.0

    q = sm.resize((64, 48), Image.NEAREST).quantize(colors=64, method=Image.MEDIANCUT)
    uniq = len(set(q.getdata()))

    g = sm.convert('L')
    cells = 0
    flat = 0
    for gy in range(0, 72, 12):
        for gx in range(0, 96, 16):
            box = g.crop((gx, gy, min(gx + 16, 96), min(gy + 12, 72)))
            d = list(box.getdata())
            m = sum(d) / len(d)
            v = (sum((p - m) ** 2 for p in d) / len(d)) ** 0.5
            cells += 1
            if v < 7:
                flat += 1
    flatr = flat / cells

    eg = g.filter(ImageFilter.FIND_EDGES)
    ep = list(eg.getdata())
    edge = sum(1 for p in ep if p > 45) / len(ep)

    # colorfulness (Hasler-Süsstrunk)
    rg, yb = [], []
    for r, g_, b in px:
        rg.append(r - g_)
        yb.append(0.5 * (r + g_) - b)
    import statistics as st
    cf = (st.pstdev(rg) ** 2 + st.pstdev(yb) ** 2) ** 0.5 + 0.3 * (
        (sum(rg) / n) ** 2 + (sum(yb) / n) ** 2) ** 0.5
    return dict(white=white, sat=sat, uniq=uniq, flat=flatr, edge=edge, cf=cf, w=w, h=h, ar=w / h)


def reject_reason(m):
    """배너·포스터·로고·메뉴판 컷. 통과면 None."""
    if m['white'] > 0.34 and m['cf'] < 42:
        return 'poster-white'          # 흰 배경 포스터·메뉴판
    if m['uniq'] <= 6:
        return 'flat-art'              # 단색/도형 로고
    if m['flat'] > 0.62 and m['edge'] < 0.10:
        return 'blank'
    if m['cf'] < 12 and m['sat'] < 0.10:
        return 'gray'
    if m['white'] > 0.22 and m['edge'] > 0.22 and m['cf'] < 30:
        return 'text-poster'
    return None
