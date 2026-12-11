# claude — 숫자 한 글자 복사 변조

서류 사진에서 **숫자 한 글자**를 같은 서류 안의 다른 숫자 글자로 바꿔 쓰는 변조 코드입니다. Claude 가 작성해 2026-10-23 에 실행했고, 가상 서류 촬영본으로 고난도 변조 136장을 만들었습니다.

붙이는 글자가 같은 서류에서 온 것이라 글꼴 · 잉크 · 흐림이 원본과 같습니다. 그래서 글꼴을 맞춰 새로 쓰는 v1 · v2 보다 탐지가 어렵습니다.

| 파일 | 내용 |
|---|---|
| `tamper.py` | 서류 한 장에서 숫자 한 글자를 같은 서류의 다른 숫자 글자로 바꾸는 함수 |
| `run.py` | 사진 폴더에 `tamper.py` 를 병렬로 돌려 `stage/` 에 변조본 · 마스크 · 전후 확대 이미지를 저장 |
| `save_dataset.py` | 검수에서 뺀 것을 제외하고 결과 폴더로 옮기며 `labels.csv` 작성 |

## 동작 순서 (`tamper.py`)

1. Tesseract OCR 로 금액 · 날짜 · 3자리 이상 번호 칸을 찾음 (신뢰도 60 이상)
2. 칸을 글자 단위로 자름 (표 선 제외, 글자 수가 OCR 과 다르면 버림)
3. 서류 안 숫자 글자를 0~9 별로 모음
4. 바꿀 글자 선택: 금액은 앞자리를 더 크게, 날짜는 일 자리, 번호는 첫 자리 외 한 자리
5. 원래 글자의 획만 지우고 주변 종이로 메움 (OpenCV inpaint, 표 선 보존, 종이 잡음 추가)
6. 같은 서류 다른 칸의 목표 숫자를 크기 맞춰 어두운 쪽 값으로 합성
7. 변조본, 마스크(바꾼 자리 + 붙인 자리), 전후 확대 이미지 저장

결과: 177장 중 140장 생성, 37장은 바꿀 칸을 못 찾음. 140장을 눈으로 검수해 4장 제외(없는 날짜 2, 획 끊김 2) → 136장.

![tamper.py 단계별 결과: 글자 분할 → 대상 칸 → 지울 획 마스크 → 획 지운 직후 → 다른 칸의 숫자 합성](../../../docs/images/copy_steps.png)
<sub>tamper.py 단계별 결과: 글자 분할 → 대상 칸 → 지울 획 마스크 → 획 지운 직후 → 다른 칸의 숫자 합성</sub>

![가상 서류 촬영본에 적용한 예: 금액 맨 앞자리 한 글자만 바뀜](../../../docs/images/copy_photo_example.png)
<sub>가상 서류 촬영본에 적용한 예: 금액 맨 앞자리 한 글자만 바뀜</sub>

## 실행

```bash
.venv/bin/python generator/alteration/claude/run.py <사진 폴더>              # → generator/alteration/claude/stage/
.venv/bin/python generator/alteration/claude/save_dataset.py <결과 폴더>     # 검수 제외분 빼고 labels.csv
```

- 필요한 것: opencv-python, numpy, pillow, pytesseract, tesseract (`brew install tesseract`)
- 같은 원본과 seed(파일 이름 글자 코드 합)를 쓰면 같은 결과가 나옵니다. OCR 버전에 따라 달라질 수 있습니다.
- 작업 기록에서 복원한 코드라, 기록 밖에서 고친 부분이 있었다면 실제 실행본과 다를 수 있습니다.
