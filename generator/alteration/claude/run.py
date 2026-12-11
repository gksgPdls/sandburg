"""사진 폴더의 서류마다 tamper.py 를 병렬로 돌려 stage/ 에 변조본 · 마스크 · 전후 확대 이미지를 저장한다.

    .venv/bin/python generator/alteration/claude/run.py <사진 폴더> [<사진 폴더> ...] [--stage 폴더]
"""
import argparse, json, sys
from multiprocessing import Pool
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import tamper as T

STAGE = Path(__file__).parent / "stage"


def _set_stage(p):
    global STAGE
    STAGE = Path(p)


def work(src):
    sid = Path(src).stem
    img = T.load(src)
    orig = img.copy()
    seed = sum(map(ord, sid))
    try:
        r = T.tamper(img, seed=seed)
    except Exception as e:  # noqa: BLE001
        return {"source": sid, "path": src, "err": repr(e)}
    if not r:
        return {"source": sid, "path": src, "err": "no candidate"}
    m = np.zeros(img.shape[:2], np.uint8)
    for x, y, w, h in (r["char_box"], r["pasted"]):
        m[max(y - 3, 0):y + h + 3, max(x - 3, 0):x + w + 3] = 255
    cv2.imwrite(str(STAGE / f"{sid}_tampered.png"), img)
    cv2.imwrite(str(STAGE / f"{sid}_mask.png"), m)
    if not src.endswith(".png"):
        cv2.imwrite(str(STAGE / f"{sid}_original.png"), orig)
    x, y, w, h = r["word_box"]
    a = orig[max(y - 30, 0):y + h + 30, max(x - 30, 0):x + w + 30]
    b = img[max(y - 30, 0):y + h + 30, max(x - 30, 0):x + w + 30]
    s = 120 / a.shape[0]
    crop = np.hstack([cv2.resize(a, None, fx=s, fy=s), np.full((120, 6, 3), 255, np.uint8), cv2.resize(b, None, fx=s, fy=s)])
    cv2.imwrite(str(STAGE / f"{sid}_qc.jpg"), crop)
    return {"source": sid, "path": src, **{k: (list(map(int, v)) if isinstance(v, tuple) else v) for k, v in r.items()}}


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="숫자 한 글자 복사 변조 (같은 서류의 다른 숫자 글자를 가져와 바꿔 씀)")
    ap.add_argument("src", nargs="+", help="원본 사진 폴더 (*.jpg, *.png)")
    ap.add_argument("--stage", default=str(STAGE), help="결과 폴더 (기본 이 폴더의 stage/)")
    a = ap.parse_args()
    STAGE = Path(a.stage)
    STAGE.mkdir(parents=True, exist_ok=True)
    srcs = sorted(str(p) for d in a.src for p in Path(d).iterdir() if p.suffix.lower() in (".jpg", ".jpeg", ".png"))
    with Pool(8, initializer=_set_stage, initargs=(str(STAGE),)) as pool:
        res = pool.map(work, srcs, chunksize=2)
    (STAGE / "results.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    ok = [r for r in res if "err" not in r]
    print(f"성공 {len(ok)}/{len(res)}")
    from collections import Counter
    print(Counter(r["kind"] for r in ok))
    print(Counter(r["err"] for r in res if "err" in r))
