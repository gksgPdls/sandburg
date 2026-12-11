"""Claude 변조: 문서 안 숫자 하나를, 같은 문서의 다른 숫자 글리프를 가져와 바꿔 쓴다.
원래 글리프 획만 지우고(주변 종이로 inpaint, 표 선 보존), 다른 칸에서 찾은 같은 크기의 목표 숫자를
어둡게-합성(min)으로 붙인다. 글꼴·잉크·흐림이 원본 문서 그대로라 글리프 검사로 잡기 어렵다.
"""
import random
import re

import cv2
import numpy as np
import pytesseract
from PIL import Image, ImageOps

pytesseract.pytesseract.tesseract_cmd = "/opt/homebrew/bin/tesseract"
OCR_SCALE = 0.5
MONEY_RE = re.compile(r"^\d{1,3}(,\d{3})+$")
NUM_RE = re.compile(r"^\d{3,}$")
DATE_RE = re.compile(r"^\d{4}[-.]\d{2}[-.]\d{2}\.?$")


def load(path):
    return cv2.cvtColor(np.asarray(ImageOps.exif_transpose(Image.open(path)).convert("RGB")), cv2.COLOR_RGB2BGR)


def ocr_words(bgr):
    g = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    small = cv2.resize(g, None, fx=OCR_SCALE, fy=OCR_SCALE, interpolation=cv2.INTER_AREA)
    d = pytesseract.image_to_data(small, lang="eng", config="--psm 11", output_type=pytesseract.Output.DICT)
    out = []
    for i, t in enumerate(d["text"]):
        t = t.strip()
        c = int(float(d["conf"][i]))
        if not t or c < 60:
            continue
        kind = "금액" if MONEY_RE.match(t) else "날짜" if DATE_RE.match(t) else "번호" if NUM_RE.match(t) else None
        if not kind:
            continue
        s = 1 / OCR_SCALE
        out.append({"text": t.rstrip("."), "kind": kind, "conf": c,
                    "box": (int(d["left"][i] * s), int(d["top"][i] * s), int(d["width"][i] * s), int(d["height"][i] * s))})
    return out


def ink(gray_crop):
    _, m = cv2.threshold(gray_crop, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    # 너무 밝은 '잉크'는 종이 얼룩
    m[gray_crop > np.percentile(gray_crop, 90) - 25] = 0
    return m


def remove_lines(m):
    h, w = m.shape
    lines = np.zeros_like(m)
    # 표 선만 잡도록 글자보다 훨씬 긴 획만 선으로 본다
    if w >= 40:
        lines |= cv2.morphologyEx(m, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (max(int(w * 0.6), 40), 1)))
    if h >= 40:
        lines |= cv2.morphologyEx(m, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (1, max(int(h * 0.6), 40))))
    return m & ~lines, lines


def segment(gray, word, pad=4):
    """단어 상자 안 글자별 상자. 글자 수가 텍스트와 맞을 때만 돌려준다."""
    x, y, w, h = word["box"]
    x0, y0 = max(x - pad, 0), max(y - pad, 0)
    crop = gray[y0:y + h + pad, x0:x + w + pad]
    if crop.size == 0:
        return None
    m, _ = remove_lines(ink(crop))
    n, lab, st, _ = cv2.connectedComponentsWithStats(m, 8)
    comps = [tuple(st[i][:4]) for i in range(1, n) if st[i][4] >= 6]
    comps.sort(key=lambda b: b[0])
    merged = []
    for b in comps:  # x가 겹치는 조각은 한 글자
        if merged and b[0] < merged[-1][0] + merged[-1][2] - 1:
            a = merged[-1]
            x1, y1 = min(a[0], b[0]), min(a[1], b[1])
            merged[-1] = (x1, y1, max(a[0] + a[2], b[0] + b[2]) - x1, max(a[1] + a[3], b[1] + b[3]) - y1)
        else:
            merged.append(b)
    text = word["text"]
    if len(merged) != len(text):
        return None
    hs = [b[3] for ch, b in zip(text, merged) if ch.isdigit()]
    if not hs or max(hs) > 1.6 * min(hs):
        return None
    if any(ch.isdigit() and b[2] > 0.8 * b[3] for ch, b in zip(text, merged)):
        return None  # 숫자보다 넓은 글자 (한글을 숫자로 잘못 읽은 경우)
    return [(ch, (b[0] + x0, b[1] + y0, b[2], b[3])) for ch, b in zip(text, merged)]


def glyph_library(gray, words):
    lib = {}
    for w in words:
        seg = segment(gray, w)
        if not seg:
            continue
        w["seg"] = seg
        for ch, b in seg:
            if ch.isdigit():
                lib.setdefault(ch, []).append((b, w))
    return lib


def erase(bgr, box, seed):
    """상자 안 글자 획만 지우고 주변 종이로 메운다. 표 선은 남긴다."""
    x, y, w, h = box
    p = 45  # 표 선을 알아보려면 칸보다 넓게 본다
    x0, y0 = max(x - p, 0), max(y - p, 0)
    x1, y1 = min(x + w + p, bgr.shape[1]), min(y + h + p, bgr.shape[0])
    g = cv2.cvtColor(bgr[y0:y1, x0:x1], cv2.COLOR_BGR2GRAY)
    m = ink(g)
    paper_level = np.percentile(g, 85)
    loose = ((g < paper_level - 18) * 255).astype(np.uint8)
    _, lines = remove_lines(m)
    strokes = loose & ~lines
    region = np.zeros_like(m)
    region[y - y0:y - y0 + h, x - x0:x - x0 + w] = 255
    strokes &= region
    strokes = cv2.dilate(strokes, np.ones((3, 3), np.uint8), iterations=2) & ~cv2.dilate(lines, np.ones((3, 3), np.uint8))
    sub = bgr[y0:y1, x0:x1]
    filled = cv2.inpaint(sub, strokes, 3, cv2.INPAINT_TELEA)
    # 종이 잔결: 주변 종이의 고주파 잡음을 같은 크기로 넣는다
    paper = (m == 0)
    gf = g.astype(np.float32)
    resid = gf - cv2.GaussianBlur(gf, (0, 0), 2)
    sd = float(resid[paper].std()) if paper.sum() > 30 else 2.0
    rng = np.random.default_rng(seed)
    noise = cv2.GaussianBlur(rng.normal(0, sd, strokes.shape).astype(np.float32), (0, 0), 0.6)
    f = filled.astype(np.float32)
    f[strokes > 0] += noise[strokes > 0][:, None]
    sub[:] = np.clip(f, 0, 255).astype(np.uint8)


def paste(bgr, src_bgr, src_box, dst_box):
    """원본(src_bgr)의 글리프를 대상 칸 크기에 맞춰 어둡게-합성으로 붙인다. 붙인 상자를 돌려준다."""
    sx, sy, sw, sh = src_box
    p = 2
    patch = src_bgr[max(sy - p, 0):sy + sh + p, max(sx - p, 0):sx + sw + p].astype(np.float32)
    dx, dy, dw, dh = dst_box
    scale = dh / sh
    nh, nw = max(int(round(patch.shape[0] * scale)), 1), max(int(round(patch.shape[1] * scale)), 1)
    patch = cv2.resize(patch, (nw, nh), interpolation=cv2.INTER_AREA if scale < 1 else cv2.INTER_CUBIC)
    # 패치 배경을 흰색 쪽으로 정규화: 배경 밝기 대비 어두운 정도만 옮긴다
    bg = np.percentile(patch.reshape(-1, 3), 90, axis=0)
    dark = np.clip(patch / np.maximum(bg, 1), 0, 1)
    a = np.clip((1 - dark.mean(axis=2, keepdims=True) - 0.08) / 0.25, 0, 1)  # 종이 결은 버리고 획만
    dark = 1 - (1 - dark) * a
    cx = dx + dw / 2
    px, py = int(round(cx - nw / 2)), int(round(dy + dh - nh + p * scale))
    H, W = bgr.shape[:2]
    if px < 0 or py < 0 or px + nw > W or py + nh > H:
        return None
    tgt = bgr[py:py + nh, px:px + nw].astype(np.float32)
    out = np.minimum(tgt, tgt * dark)
    bgr[py:py + nh, px:px + nw] = np.clip(out, 0, 255).astype(np.uint8)
    return (px, py, nw, nh)


def tamper(bgr, seed=0, prefer=("금액", "날짜", "번호")):
    """문서 하나에서 숫자 하나를 바꾼다. 실패하면 None."""
    rng = random.Random(seed)
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    words = ocr_words(bgr)
    lib = glyph_library(gray, words)
    cands = [w for w in words if "seg" in w]
    rng.shuffle(cands)
    cands.sort(key=lambda w: prefer.index(w["kind"]))
    for w in cands:
        digits = [i for i, (ch, _) in enumerate(w["seg"]) if ch.isdigit()]
        if w["kind"] == "금액":
            order = digits[:1] + digits[1:2]  # 금액은 앞자리를 키움 (값이 크게 바뀜)
        elif w["kind"] == "날짜":
            order = digits[-2:][::-1]  # 날짜는 일(日)
        else:
            order = digits[1:] or digits
            rng.shuffle(order)
        for pos in order:
            ch, box = w["seg"][pos]
            if w["kind"] == "금액" and pos == digits[0]:
                choices = [d for d in "98765432" if d > ch]
            elif w["kind"] == "날짜" and pos == digits[-2]:
                choices = [d for d in "012" if d != ch]
            else:
                choices = [d for d in "0123456789" if d != ch]
            rng.shuffle(choices)
            for d in choices:
                donors = [(b, dw) for b, dw in lib.get(d, []) if dw is not w and 0.75 <= b[3] / box[3] <= 1.33]
                if not donors:
                    continue
                donors.sort(key=lambda t: abs(t[0][3] - box[3]))
                src_box, donor = donors[0]
                src = bgr.copy()
                erase(bgr, box, seed)
                pasted = paste(bgr, src, src_box, box)
                if pasted is None:
                    bgr[:] = src
                    continue
                new = w["text"][:_text_index(w, pos)] + d + w["text"][_text_index(w, pos) + 1:]
                return {"kind": w["kind"], "orig": w["text"], "new": new, "word_box": w["box"],
                        "char_box": box, "pasted": pasted, "donor_box": src_box, "donor_text": donor["text"]}
    return None


def _text_index(w, pos):
    return pos  # seg 는 텍스트와 글자 수가 같다
