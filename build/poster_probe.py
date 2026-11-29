"""포스터/배너/로고 컷 탐지기 (cv2).

bbox 기반 텍스트 후보 검출:
 - 적응 이진화 후 연결요소 중 획 두께가 얇고(<=6px) 높이 8~90px, 종횡비 0.1~12 인 것
 - 이들이 수평 라인으로 3개 이상 모이면 텍스트 라인으로 집계
지표: text_area(텍스트 bbox 합 면적 비율), lines(텍스트 라인 수), solid(최빈 색 근사 면적 비율)
"""
import sys, os, json
import cv2
import numpy as np


def analyze(path):
    im = cv2.imread(path)
    if im is None:
        return None
    h, w = im.shape[:2]
    scale = 320.0 / max(h, w)
    if scale < 1:
        im = cv2.resize(im, (max(1, int(w * scale)), max(1, int(h * scale))), interpolation=cv2.INTER_AREA)
    g = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
    H, W = g.shape

    # 텍스트 후보: 검정 배경 흰 글씨 / 흰 배경 검은 글씨 둘 다
    masks = []
    for inv in (False, True):
        gg = 255 - g if inv else g
        th = cv2.adaptiveThreshold(gg, 255, cv2.ADAPTIVE_THRESH_MEAN_C, cv2.THRESH_BINARY, 15, -8)
        masks.append(th)
    text_area = 0.0
    lines = 0
    boxes = []
    for th in masks:
        n, lab, stats, cent = cv2.connectedComponentsWithStats(th, 8)
        comps = []
        for i in range(1, n):
            x, y, ww, hh, area = stats[i]
            if hh < 7 or hh > 90 or ww < 3 or ww > 240:
                continue
            ar = ww / max(hh, 1)
            if ar < 0.1 or ar > 12:
                continue
            fill = area / max(ww * hh, 1)
            if fill < 0.15 or fill > 0.92:
                continue
            if hh < 14 and ww < 6:
                continue
            comps.append((x, y, ww, hh, area))
        if not comps:
            continue
        # 수평 라인 묶기
        comps.sort(key=lambda c: (c[1] // 6, c[0]))
        rows = {}
        for x, y, ww, hh, area in comps:
            k = y // 8
            rows.setdefault(k, []).append((x, y, ww, hh, area))
        for k, cs in rows.items():
            cs.sort(key=lambda c: c[0])
            run = [cs[0]]
            for c in cs[1:]:
                prev = run[-1]
                gap = c[0] - (prev[0] + prev[2])
                if gap < max(prev[3], c[3]) * 1.2 and abs(c[1] - prev[1]) < max(prev[3], c[3]):
                    run.append(c)
                else:
                    if len(run) >= 3:
                        x0 = min(c2[0] for c2 in run); y0 = min(c2[1] for c2 in run)
                        x1 = max(c2[0] + c2[2] for c2 in run); y1 = max(c2[1] + c2[3] for c2 in run)
                        boxes.append((x0, y0, x1, y1))
                    run = [c]
            if len(run) >= 3:
                x0 = min(c2[0] for c2 in run); y0 = min(c2[1] for c2 in run)
                x1 = max(c2[0] + c2[2] for c2 in run); y1 = max(c2[1] + c2[3] for c2 in run)
                boxes.append((x0, y0, x1, y1))
    # 겹치는 라인 병합 → 면적
    area = np.zeros((H, W), np.uint8)
    big = 0
    for x0, y0, x1, y1 in boxes:
        if (x1 - x0) * (y1 - y0) < (H * W) * 0.002:
            continue
        area[y0:y1 + 1, x0:x1 + 1] = 1
        big += 1
    text_area = float(area.sum()) / (H * W)

    # 단색 면 비율
    q = (im // 24).reshape(-1, 3)
    vals, cnt = np.unique(q, axis=0, return_counts=True)
    solid = float(cnt.max()) / len(q)

    return dict(text_area=round(text_area, 3), lines=big, solid=round(solid, 3),
                w=W, h=H)


if __name__ == '__main__':
    for p in sys.argv[1:]:
        print(p, analyze(p))
