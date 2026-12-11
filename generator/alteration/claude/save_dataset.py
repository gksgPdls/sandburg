"""run.py 결과(stage/) 중 검수에서 뺀 것을 제외하고 <out>/ 에 변조본 · 마스크 · 미리보기와 labels.csv 를 쓴다.
DROP 번호는 results.json 의 성공 목록 순서 (아래는 2026-10-23 검수에서 뺀 4장). 서류 종류는 --doc-types labels.csv 의
source → doc_type 으로 채우고, 없으면 jpg 는 '진료비 영수증'으로 둔다.

    .venv/bin/python generator/alteration/claude/save_dataset.py <out 폴더> [--doc-types labels.csv]
"""
import argparse, json, csv, os, shutil, cv2
from pathlib import Path
ap=argparse.ArgumentParser(); ap.add_argument("out"); ap.add_argument("--doc-types"); a=ap.parse_args()
OUT=Path(a.out); OUT.mkdir(parents=True, exist_ok=True)
DROP={33:"날짜가 없는 날(04-00)",38:"날짜가 없는 날(06-38)",66:"새 글자 획이 끊김",74:"새 글자 획이 끊김"}
res=[r for r in json.load(open("stage/results.json")) if "err" not in r]
doc={}
if a.doc_types:
    with open(a.doc_types,encoding="utf-8-sig") as f:
        doc={r["source"]:r["doc_type"] for r in csv.DictReader(f)}
COLS=["id","method","target_axis","doc_type","source","original","tampered","mask","preview","description","detection","difficulty","external_ai","created","pipeline_ver","탐지기_종합판정","notes"]
rows=[]; n=0
for i,r in enumerate(res):
    if i in DROP: continue
    n+=1; cid=f"CL_{n:03d}"; sid=r["source"]
    if r["path"].endswith(".png"):
        dst=OUT/f"{cid}_original.png"; dst.unlink(missing_ok=True); os.link(r["path"],dst)
    else:
        shutil.copy2(f"stage/{sid}_original.png",OUT/f"{cid}_original.png")
    shutil.copy2(f"stage/{sid}_tampered.png",OUT/f"{cid}_tampered.png")
    shutil.copy2(f"stage/{sid}_mask.png",OUT/f"{cid}_mask.png")
    img=cv2.imread(str(OUT/f"{cid}_tampered.png")); m=cv2.imread(str(OUT/f"{cid}_mask.png"),0)
    k,_,st,_=cv2.connectedComponentsWithStats((m>127).astype("uint8")); t=max(2,max(img.shape[:2])//200)
    for x,y,w,h,_ in st[1:]: cv2.rectangle(img,(int(x)-4,int(y)-4),(int(x+w)+3,int(y+h)+3),(0,0,255),t)
    cv2.imwrite(str(OUT/f"{cid}_preview.jpg"),img,[cv2.IMWRITE_JPEG_QUALITY,90])
    x,y,w,h=r["word_box"]; src_jpg=not r["path"].endswith(".png")
    rows.append({"id":cid,"method":"claude_edit","target_axis":"pixel","doc_type":"진료비 영수증" if src_jpg else doc.get(sid,""),
      "source":sid,"original":f"{cid}_original.png","tampered":f"{cid}_tampered.png","mask":f"{cid}_mask.png","preview":f"{cid}_preview.jpg",
      "description":f"{r['kind']} 칸 {r['orig']} → {r['new']} (x={x}, y={y}, w={w}, h={h}). 숫자 한 글자의 획만 지우고(표 선 보존), 같은 문서의 '{r['donor_text']}'에서 목표 숫자 글리프를 가져와 크기를 맞춰 붙임",
      "detection":"픽셀: 지운 자리의 종이 결·글리프 경계. 글리프: 같은 문서 글자라 글꼴로는 잡기 어려움. copy-move: 붙인 글자가 문서 다른 곳과 같음",
      "difficulty":"어려움","external_ai":"Y","created":"2026-10-23","pipeline_ver":"claude_edit v1 (Claude가 작성·실행한 글리프 재사용 편집)","탐지기_종합판정":"",
      "notes":f"원본 {'jpg_원본2' if src_jpg else '원본사진'}/{Path(r['path']).name}. 바꾼 글자 상자 {r['char_box']}, 가져온 글자 상자 {r['donor_box']}. Claude가 전후 확대 이미지를 보고 검수"})
with open(OUT/"labels.csv","w",encoding="utf-8-sig",newline="") as f:
    w=csv.DictWriter(f,fieldnames=COLS); w.writeheader(); w.writerows(rows)
from collections import Counter
print(len(rows), Counter(r["doc_type"] for r in rows), Counter(r["description"].split()[0] for r in rows))
