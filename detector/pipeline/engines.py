"""두 탐지 엔진을 같은 결과 형식으로 감싼다. 엔진 코드는 고치지 않고 불러만 쓴다.

결과 형식 (엔진 공통)
    {"engine": "logic" | "pixel", "level": "의심" | "확인필요" | "정상" | "보류",
     "strong": bool,          # 정상 서류에선 나올 수 없는 근거인가 (로직 확정·강함 / 픽셀 2% 기준 넘음)
     "findings": [...],       # 엔진 원래 근거
     "boxes": ["x,y,w,h", ...], "score": float | None, "seconds": float, "note": str}

- 로직 = logic_detector 규칙 (A 산식 · B 수가 · C 상병 · D 날짜·번호 · F 주목 칸). 판독은 VLM 이 한 것(Reading)을 받는다
- 픽셀 = detector v2 A11 '다시 그린 칸' (원본·칸 위치 없이 문서 전체). 칸 찾기만 로컬 RapidOCR (읽기가 아니라 글자 상자 위치)
  문서 점수 = 가장 의심스러운 칸 점수. 기준값은 정상 서류로 정한 detector/pipeline/pixel_thresholds.json (calibrate_pixel.py)
"""
import json
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
THRESHOLDS = Path(__file__).resolve().parent / "pixel_thresholds.json"


# ── 로직 ─────────────────────────────────────────────────────────────────────

def logic(reading):
    from detector.logic import focus
    from detector.logic.rules import GRADES, check
    t0 = time.time()
    from detector.pipeline import printed_formula as PF
    found = check(reading) + focus.check(reading)
    cells = reading.get("printed_cells")
    if cells and PF.usable(cells):                                    # 서류에 인쇄된 식을 읽었으면 박아 둔 식 대신 그 식으로
        found = [f for f in found if not (f["rule"] == "A1" and f["title"].startswith("산식 불일치"))] + PF.check(cells)
    from detector.pipeline import table_sums as TS
    table = reading.get("amount_table")
    if table:                                                         # 표를 보이는 그대로 읽었으면 열 합계(A2)는 그 표로 (서식 무관)
        found = [f for f in found if f["rule"] != "A2"] + TS.check(table, bool(reading.get("visit.inpatient")))
    found = sorted(found, key=lambda f: GRADES.index(f["grade"]))
    strong = [f for f in found if f["grade"] in ("확정", "강함")]
    level = "의심" if strong else "확인필요" if found else "정상"
    focus_items = [x for x in (_keep_focus(i, reading) for i in focus.focus(reading)) if x]
    from detector.pipeline import terms_rag                                     # 보험사 공개 약관에서 근거 조항 (색인 없으면 빈 목록)
    for x in focus_items:
        x["terms_by"] = terms_rag.by_insurer(x["id"], 2)              # {보험사: [조항]} — 화면에서 보험사를 골라 본다
        x["terms"] = x["terms_by"].get(terms_rag.DEFAULT_INSURER, [])
    return {"engine": "logic", "level": level, "strong": bool(strong), "findings": found,
            "fields": sorted({x for f in (strong or found) for x in f.get("fields", [])}),
            "focus": focus_items,
            "boxes": [], "score": None, "seconds": round(time.time() - t0, 2), "note": ""}


# 주목 칸 중 '영수증 비급여'는 비급여가 있는 모든 영수증에 떠서 의미가 없다 → 문제가 잦은 줄(주사·영상·재활·처치)의
# 비급여 합이 NONPAY_MIN 원 이상일 때만, 그 줄들만 짚는다. 엔진(focus_rules.yaml)은 고치지 않고 여기서만 좁힌다.
NONPAY_ROWS = ("inj_act", "inj_drug", "imaging", "rehab", "proc")
NONPAY_MIN = 50000


def _keep_focus(item, reading):
    if item["id"] != "NONPAY":
        return item
    rows = [f"rows.{r}.nonpay" for r in NONPAY_ROWS if (reading.get(f"rows.{r}.nonpay") or 0) > 0]
    total = sum(reading.get(f) or 0 for f in rows)
    if total < NONPAY_MIN:
        return None
    return {**item, "fields": rows + [f for f in item["fields"] if f == "visit.start"],
            "what": item["what"] + [f"주사·영상·재활·처치 비급여 합 {total:,}원"]}


# ── 픽셀 ─────────────────────────────────────────────────────────────────────

def pixel_score(image):
    """사진 → (문서 점수, 칸 결과 [{bbox, score, why}] 점수 높은 순). 칸을 못 찾으면 (None, [])."""
    from PIL import Image, ImageOps

    from detector.pixel.common.cells import group_cells, read_cells
    from detector.pixel.v2.checks import a11_redrawn
    img = ImageOps.exif_transpose(Image.open(image)).convert("RGB")
    cells = read_cells(img)
    if not cells:
        return None, []
    res = sorted(a11_redrawn(img, cells, group_cells(cells)), key=lambda c: -c["score"])
    return (res[0]["score"] if res else None), res


def load_thresholds():
    if not THRESHOLDS.exists():
        return None
    return json.loads(THRESHOLDS.read_text(encoding="utf-8"))


def pixel(image, thr=None):
    thr = thr if thr is not None else load_thresholds()
    t0 = time.time()
    try:
        score, cells = pixel_score(image)
    except Exception as e:  # noqa: BLE001
        return {"engine": "pixel", "level": "보류", "strong": False, "findings": [], "boxes": [], "score": None,
                "seconds": round(time.time() - t0, 2), "note": f"오류 {type(e).__name__}: {e}"[:200]}
    out = {"engine": "pixel", "score": None if score is None else round(float(score), 4), "seconds": round(time.time() - t0, 2),
           "findings": [{"bbox": list(c["bbox"]), "score": round(float(c["score"]), 3), "why": c["why"]} for c in cells[:5]],
           "boxes": [], "strong": False, "note": ""}
    if score is None:
        return {**out, "level": "보류", "note": "글자 칸을 못 찾음"}
    if not thr:
        return {**out, "level": "보류", "note": "기준값 없음 (detector/pipeline/calibrate_pixel.py 먼저)"}
    hi, lo = thr["hi"], thr["lo"]
    out["level"] = "의심" if score > hi else "확인필요" if score > lo else "정상"
    out["strong"] = score > hi
    out["boxes"] = [",".join(str(int(v)) for v in c["bbox"]) for c in cells if c["score"] > lo][:3]
    return out
