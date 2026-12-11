## 개요

| 항목 | 내용 |
|---|---|
| 구분 | ㈜샌드버그 기업문제해결형 인턴십 (부산대학교 정보컴퓨터공학부) |
| 기간 | 2026. 9. 28. ~ 2026. 12. 4. (10주) |
| 과제 | 보험 청구 서류(진료비 계산서·영수증, 진단서) 위변조 탐지를 위한 데이터셋 구축과 로직 엔진 개발 |

### 추진 배경

- **학습·검증 데이터 부족**: 실제 청구 서류는 개인정보 보호 문제로 외부 AI 모델의 학습과 성능 검증에 사용할 수 없어, 공식 기준만으로 만든 가상 서류와 정답 위치가 표시된 변조 데이터셋이 필요하였습니다.
- **재촬영 서류의 탐지 한계**: 출력 후 휴대폰으로 다시 촬영한 서류에서는 편집 흔적·메타데이터·압축 흔적이 사라져, 픽셀 흔적 기반 탐지만으로는 판별이 어렵습니다. 이에 서류 기재값 간, 그리고 기재값과 공식 기준 간의 정합성을 검사하는 로직 엔진을 개발하였습니다.

## 구성

| 폴더 | 내용 |
|---|---|
| [**`generator/forgery/`**](generator/forgery/) | **위조 문서 자동 생성기**: 존재하지 않는 서류를 가상 정보로 새로 만듦 (공식 서식 + 심평원 단가 · 상병마스터) |
| [**`generator/alteration/`**](generator/alteration/) | **변조 문서 자동 생성기**: 실제 서류에서 한 부분만 바꿈 (획 따라 지우기 → 비슷한 글씨체로 다시 쓰기 → 블렌딩), 정답 마스크 · 라벨 포함 |
| [**`generator/alteration/claude/`**](generator/alteration/claude/) | **숫자 한 글자 복사 변조 (Claude 변조코드)**: 같은 서류 안의 다른 숫자 글자를 잘라 옮겨 붙임 → 글꼴 · 잉크 · 흐림이 원본과 같은 고난도 변조 |
| [**`detector/`**](detector/) | **위변조 탐지기**: OpenRouter VLM 으로 문서 값을 읽고, **로직(공식 근거 규칙)** 과 **이미지 픽셀(다시 그린 칸)** 두 엔진으로 동시에 검사 |

```
generator/forgery      공식 서식 + 공식 기준 자료 ──→ 가상 진단서 · 영수증 (위조)
generator/alteration   실제 서류 사진 ──→ 한 칸만 바꾼 변조본 + 마스크 + 라벨 (변조)
                                                     │  평가셋
detector/              서류 사진 ──┬─ OpenRouter VLM 문서 값 읽기 → 로직 엔진 ─┐
                                   └─ 이미지 픽셀 엔진 ─────────────────────────┴→ 위변조 의심 / 확인 필요 / 정상 + 근거 위치
```

## 예시

위조 문서 생성기 출력 예시 (진단서 · 진료비 계산서·영수증). 환자 · 병원 · 의사 정보는 모두 가상이며, 환자는 생성 결과를 비교하기 위해 고정한 가상 인물입니다.

![위조 문서 생성기 출력 예시](docs/images/generated_sample.png)

변조 예시: 같은 서류 안의 숫자 글자를 옮겨 붙인 한 글자 변조와, 로직 엔진이 열 합계 모순으로 잡은 결과입니다 (가상 서류, 로컬 OCR 판독).

![숫자 한 글자 복사 변조 전후](docs/images/alteration_before_after.png)

![로직 엔진 탐지 결과](docs/images/detection_result.png)

## 주간 보고서

인턴십 기간에 주차별로 작성한 보고서입니다.

| 주차 | 보고서 |
|---|---|
| 1주차 | [시장조사 보고서](docs/reports/1주차_시장조사_보고서.pdf) |
| 2-3주차 | [위조문서 생성기 보고서](docs/reports/2-3주차_위조문서_생성기_보고서.pdf) |
| 4주차 | [변조문서 생성기 보고서](docs/reports/4주차_변조문서_생성기_보고서.pdf) |
| 5-6주차 | [로직엔진 보고서](docs/reports/5-6주차_로직엔진_보고서.pdf) |
| 7주차 | [VLM 판독기 보고서](docs/reports/7주차_VLM_판독기_보고서.pdf) |
| 8주차 | [통합탐지기 및 성능평가 보고서](docs/reports/8주차_통합탐지기_및_성능평가_보고서.pdf) |
| 9-10주차 | [데이터셋 통합 및 마무리 보고서](docs/reports/9-10주차_데이터셋_통합_및_마무리_보고서.pdf) |

## 설치

macOS 기준입니다 (로직 엔진의 한글 OCR 이 Apple Vision 을 씁니다).

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt -r detector/logic/requirements.txt pyyaml pymupdf openpyxl
brew install tesseract
```

OpenRouter 키는 환경변수 `OPENROUTER_API_KEY` 나 `.venv/bin/python detector/reader/save_key.py` 로 넣습니다 (`~/.openrouter_key`, 저장소에 들어가지 않음).

## 공개 범위

- 실제 서류 사진 · 라벨은 개인정보라 넣지 않았습니다. 주간 보고서에는 실서류 평가의 집계 수치만 적었습니다. 코드와 공개 기준 자료(심평원 수가 · 상병마스터 · 공휴일 · 세무서 코드 · 법제처 서식)만 있습니다.
- 위조 생성기의 환자 정보(`generator/forgery/config/patient.yaml`, 송해성)는 실존 인물이 아닌 가상 인물입니다. 생성 결과를 비교하기 위해 모든 서류에 같은 환자로 고정한 통제변인입니다.
- 외부 AI(OpenRouter)에는 합성 서류만 보냅니다. `detector/reader/or_client.refuse_real()` 이 실서류로 보이는 경로 · 파일 이름을 보내기 전에 막습니다.
- 윈도우 글꼴은 라이선스 때문에 넣지 않았습니다 ([`generator/alteration/fonts/README.md`](generator/alteration/fonts/README.md)).

## 참여 인원 및 역할

| 이름 | 담당 |
|---|---|
| 한혜인 ([gksgPdls](https://github.com/gksgPdls)) | 위조 생성기 `generator/forgery`, 숫자 복사 변조 `generator/alteration/claude`, 로직 엔진 `detector/logic`, 합친 탐지기 `detector/pipeline` (VLM 읽기 · 병렬 결합 · 약관 근거 검색) |
| 허소영 ([soyoungheo429](https://github.com/soyoungheo429)) | 변조 생성기 `generator/alteration/forge`, 픽셀 엔진 `detector/pixel` |
| 김동현 ([nuzz3800](https://github.com/nuzz3800)) | 조작 방법별 변조 `generator/alteration/methods`, VLM 판독기 `detector/reader`, 채점 `detector/eval` |
