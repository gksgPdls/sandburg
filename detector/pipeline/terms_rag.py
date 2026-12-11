"""보험사 공개 약관에서 주목 칸 근거 조항 찾기 (RAG 의 '찾기' 부분). 외부 호출 없음.

보험사들이 공시실에 공개한 약관 PDF 를 '제n조(제목)' 단위로 잘라 색인을 만들고, 주목 칸 항목(암·골절·수술 …)마다
보험사별로 관련 조항을 찾아 붙인다. 화면에서 보험사를 골라 본다. 판정에는 쓰지 않고 '왜 이 칸을 봐야 하나'의 근거로만.

    python -m detector.pipeline.terms_rag build                  # 약관 폴더/<보험사>/*.pdf → 색인(terms_index.json)
    python -m detector.pipeline.terms_rag search 골절 진단비      # 모든 보험사
    python -m detector.pipeline.terms_rag search --보험사 삼성화재 골절 진단비
약관 폴더: 환경변수 TERMS_DIR (기본 detector/pipeline/terms/, 저장소에는 PDF 를 넣지 않음). 보험사마다 하위 폴더 하나.
없으면 근거 없이 그대로 동작.
"""
import json
import math
import os
import re
import sys
from collections import Counter
from pathlib import Path

TERMS_DIR = Path(os.environ.get("TERMS_DIR", Path(__file__).resolve().parent / "terms"))
INDEX = TERMS_DIR / "terms_index.json"
DEFAULT_INSURER = os.environ.get("TERMS_INSURER", "삼성화재")          # 화면에서 처음 고른 보험사
# 조항 머리: 줄 맨 앞의 '제n조(제목)' (보통약관) 또는 'n. (제목)' (특별약관). 본문 속 법 인용('제3조(의료기관)에 규정한')은 줄 맨 앞이 아님
ARTICLE = re.compile(r"^\s*(?:제\s*(\d+)\s*조|(\d+)\s*\.)\s*[\(（]\s*([^)）\n]{2,40}?)\s*[\)）]", re.M)
SPECIAL = re.compile(r"^\s*(?:\d+[-－.]?\s*)?([^\n·]{2,60}?(?:특별약관|보통약관))\s*$", re.M)

# 주목 칸 항목(focus_rules.yaml id) → 찾을 말
QUERY = {
    "CANCER": "암의 정의 진단확정 조직검사 병리 유사암 제자리암 경계성종양 갑상선암 기타피부암 암진단비",
    "CONTRACT_DATE": "보장개시일 90일 지난 날의 다음날 면책 감액 암 진단확정일 계약일",
    "FRACTURE": "골절의 정의 골절진단비 치아파절 골절 진단확정 골절수술비",
    "BURN": "화상의 정의 화상진단비 심재성 2도 3도 화상 진단확정",
    "SURGERY": "수술의 정의 수술비 수술분류표 기구를 사용하여 절단 절제 생체에 조작",
    "ADMISSION": "입원의 정의 입원일당 입원일수 계속입원 의사가 입원치료가 필요하다고 인정",
    "INJURY": "상해 보험금의 지급사유 급격하고도 우연한 외래의 사고로 신체에 입은 상해 질병 상해 구분 보통약관",
    "NONPAY": "비급여 실손의료비 도수치료 체외충격파치료 증식치료 비급여주사료 자기공명영상진단 MRI 보상하는 사항",
}

# 조항 이름(특약 이름 + 조 제목)에 꼭 들어가야 할 말. 그 보험사 약관에 해당 담보가 없으면 엉뚱한 조항 대신 '없음'
MUST = {"CANCER": "암", "CONTRACT_DATE": "암|보장개시|책임개시", "FRACTURE": "골절", "BURN": "화상", "SURGERY": "수술",
        "ADMISSION": "입원", "INJURY": "상해", "NONPAY": "비급여|실손|도수|주사|자기공명"}


def _bigrams(s):
    s = re.sub(r"\s+", "", s)
    return [s[i:i + 2] for i in range(len(s) - 1)]


def build(pdf_dir=TERMS_DIR):
    import fitz
    chunks = []
    for pdf in sorted(Path(pdf_dir).glob("*/*.pdf")):
        doc = fitz.open(pdf)
        name, insurer = pdf.stem, pdf.parent.name
        special = "보통약관"
        for pno in range(len(doc)):
            text = doc[pno].get_text()
            if text.count("····") + text.count("・・・") > 3:          # 목차 쪽
                continue
            for m in SPECIAL.finditer(text):
                cand = re.sub(r"\s+", " ", m.group(1)).strip()
                # 본문 문장 조각('…진단확정시 1사고당 이 특별약관')은 약관 이름이 아님
                if not re.search(r"(이|본|위|해당|각|동)\s*(특별|보통)약관$|에서|하여|합니다|경우|\)\s*에", cand) and not cand.startswith((")", "】", "·")):
                    special = re.sub(r"^※\s*이\s*특별약관은\s*", "", cand)
            marks = list(ARTICLE.finditer(text))
            for i, m in enumerate(marks):
                end = marks[i + 1].start() if i + 1 < len(marks) else len(text)
                body = re.sub(r"[\U000F0000-\U0010FFFF\uE000-\uF8FF]", "", text[m.start():end])   # PDF 전용 기호(깨진 네모)
                body = re.sub(r"\s+", " ", body).strip()
                if len(body) < 40:
                    continue
                chunks.append({"insurer": insurer, "doc": name, "page": pno + 1, "special": special, "no": int(m.group(1) or m.group(2)),
                               "kind": "조" if m.group(1) else "항", "title": m.group(3).strip(), "text": body[:1500]})
    df = Counter()
    for c in chunks:
        df.update(set(_bigrams(c["title"] + " " + c["text"])))
    INDEX.write_text(json.dumps({"n": len(chunks), "df": df, "chunks": chunks}, ensure_ascii=False), encoding="utf-8")
    return len(chunks)


_IDX = None


def _index():
    global _IDX
    if _IDX is None:
        _IDX = json.loads(INDEX.read_text(encoding="utf-8")) if INDEX.exists() else {}
        for c in _IDX.get("chunks", []):                              # 조항마다 글자쌍 수는 처음 한 번만 센다
            c["_t"], c["_b"] = Counter(_bigrams(c["title"] + " " + c["special"])), Counter(_bigrams(c["text"]))
    return _IDX


def insurers():
    """색인에 든 보험사 이름 (폴더 이름) 목록."""
    return sorted({c.get("insurer", "") for c in _index().get("chunks", [])})


def search(query, k=2, insurer=None, must=None):
    """질의 → 관련 조항 k개 [{insurer, doc, special, no, title, page, snippet, score}]. insurer 를 주면 그 보험사만,
    must(정규식)를 주면 특약 이름 · 조 제목에 그 말이 있는 조항만. 색인이 없으면 []."""
    idx = _index()
    if not idx:
        return []
    n, df = idx["n"], idx["df"]
    q = Counter(_bigrams(query))
    w = {g: math.log((n + 1) / (df.get(g, 0) + 1)) for g in q}
    scored = []
    for c in idx["chunks"]:
        if insurer and c.get("insurer") != insurer:
            continue
        if must and not re.search(must, c["special"] + " " + c["title"]):
            continue
        title_bg, body_bg = c["_t"], c["_b"]
        s = 0.0
        for g in q:
            if g in body_bg or g in title_bg:
                s += w[g] * (min(body_bg[g], 3) + 3 * title_bg[g])          # 조 제목에 있으면 더 무겁게
        if s:
            scored.append((s / math.sqrt(len(c["text"]) + 200), c))
    scored.sort(key=lambda x: -x[0])
    out, seen = [], set()
    for s, c in scored:
        key = (c.get("insurer"), c["title"], c["special"])
        if key in seen:
            continue
        seen.add(key)
        out.append({**{f: c.get(f) for f in ("insurer", "doc", "special", "no", "kind", "title", "page")},
                    "snippet": c["text"][:220], "score": round(s, 2)})
        if len(out) == k:
            break
    return out


def cite(r):
    """'실손의료비보험2101 · 보통약관 제3조(보상하는 사항) p.12' 모양의 출처 한 줄."""
    art = f"제{r['no']}조({r['title']})" if r.get("kind") == "조" else f"{r['no']}. ({r['title']})"
    return f"{r.get('insurer') or ''} {r['doc']} · {r['special']} {art} p.{r['page']}".strip()


def for_focus(item_id, k=2, insurer=None):
    return search(QUERY[item_id], k, insurer, MUST.get(item_id)) if item_id in QUERY else []


def by_insurer(item_id, k=2):
    """주목 항목 → {보험사: [조항 k개]} (화면에서 보험사를 골라 본다)."""
    return {name: hits for name in insurers() if (hits := for_focus(item_id, k, name))}


if __name__ == "__main__":
    if sys.argv[1:2] == ["build"]:
        print(build(), "개 조항 →", INDEX)
    elif sys.argv[1:2] == ["search"]:
        args, ins = sys.argv[2:], None
        if args[:1] == ["--보험사"]:
            ins, args = args[1], args[2:]
        for r in search(" ".join(args), 5, ins):
            print(f"[{r['score']}] {cite(r)}\n    {r['snippet'][:160]}")
