# logic — 진료비 영수증·진단서 로직 위변조 탐지기

서류 사진 1장을 넣으면 글자를 읽고(판독), 공식 근거 규칙(서식 산식, 심평원 단가, 상병마스터, 날짜·번호 체계)과 대조해
**정상 / 확인 필요 / 위변조 의심** 셋 중 하나로 판정합니다.

- 위변조 의심: 정상 서류에서는 나올 수 없는 모순 (확정·강함 등급)
- 확인 필요: 정상 서류도 어긋날 수 있는 규칙이 걸렸거나 판독이 불확실 (참고 등급, 이유 표시)
- 어떤 규칙을 적용·제외했는지: [logic/규칙_적용기준.md](규칙_적용기준.md)

![판독과 규칙을 분리한 구조: 판독기를 바꿔도 규칙은 그대로](../../docs/images/logic_structure.png)
<sub>판독과 규칙을 분리한 구조: 판독기를 바꿔도 규칙은 그대로</sub>

![진료비 영수증 칸 사이의 관계와 규칙 A (파랑 = 열 합계 A2, 빨강 = 인쇄된 산식 A1)](../../docs/images/logic_rules_receipt.png)
<sub>진료비 영수증 칸 사이의 관계와 규칙 A (파랑 = 열 합계 A2, 빨강 = 인쇄된 산식 A1)</sub>

![변조 사례: 환자부담 총액과 관련 칸을 함께 고쳐도 고치지 않은 합계 줄과 어긋남 (A1 확정)](../../docs/images/logic_case_receipt.png)
<sub>변조 사례: 환자부담 총액과 관련 칸을 함께 고쳐도 고치지 않은 합계 줄과 어긋남 (A1 확정)</sub>

![변조 사례: 질병분류기호만 바꾸면 병명과 상병마스터 코드가 어긋남 (C2 강함)](../../docs/images/logic_case_diagnosis.png)
<sub>변조 사례: 질병분류기호만 바꾸면 병명과 상병마스터 코드가 어긋남 (C2 강함)</sub>

## 폴더

```
detector/logic/        탐지기 본체
  __init__.py             입구: inspect(사진) → 판정·근거
  ocr.py                  OCR 두 개 (Apple Vision = 한글, RapidOCR = 숫자). 두 OCR이 다르게 읽은 칸은 '판독 불확실'
  read_receipt.py         진료비 계산서·영수증 판독
  read_diagnosis.py       진단서 판독
  reading.py              판독값 형식 (칸 이름·값·위치·불확실)
  refdata.py              공식 데이터 불러오기
  rules.py                규칙 A 산식 · B 수가·부담률 · C 상병마스터 · D 날짜·번호
  focus.py                규칙 F: 보험금이 걸린 진단서 칸
  data/                   심평원 단가표 2024~2026, 상병마스터 2025.9, 부담률·공휴일·세무서 코드, F 규칙 근거
  규칙_적용기준.md          적용·제외 기준
```

평가 스크립트·설계 문서는 실행에 필요 없어 이 브랜치에는 넣지 않았습니다.
OCR 결과는 `outputs/detect_v2/ocr_cache/`에 자동으로 다시 쌓입니다.

## 설치·실행

맥에서만 돕니다 (한글 OCR이 macOS Apple Vision).

```bash
python3 -m venv .venv && .venv/bin/pip install -r detector/logic/requirements.txt
```

```python
from detector.logic import inspect
r = inspect("영수증.jpg")   # 진료비 계산서·영수증 / 진단서 자동 판별
r["verdict"]                # 정상 / 확인 필요 / 위변조 의심
r["findings"]               # [{rule, grade(확정·강함·참고), title, boxes, expected, actual, source, caveat}]
r["focus"]                  # 보험금이 걸린 칸 — '여기를 보라'
```

