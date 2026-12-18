# OpenCode 에서 Solar Pro4 로 보고서 쓰기

보고서 본문은 Solar Pro4 가 씁니다. 이 문서는 그 실행 순서입니다.

## 0. 미리 확인한 것

| 항목 | 값 |
|---|---|
| OpenCode 모델 이름 | `upstage/solar-pro4` |
| Upstage 공식 별칭 | `solar-pro-4` (스냅샷 `solar-pro-4-260806`) |
| 문맥 길이 | 524,288 토큰 |
| 한 번에 낼 수 있는 출력 | 131,072 토큰 |
| API 키 환경 변수 | `UPSTAGE_API_KEY` |
| 비용 | 입력 $0.30 / 출력 $1.20 per 1M 토큰 |

Upstage 는 OpenCode 1.18.21 에 **이미 등록된 공급자**입니다. 공급자 설정을 직접 적을 필요가 없습니다.

이번에 넣을 입력은 약 22,256 토큰이라 문맥 512K 에 여유가 큽니다. 19쪽 보고서도 한 번에 끝낼 수 있습니다 (출력 상한 128K).

## 1. 작업 디렉터리

```
C:\Users\KKY\OneDrive - 덕성여자대학교\바탕 화면\organic_synthesis_kgy
```

OpenCode 를 **이 폴더에서** 여세요. 그림과 결과 파일 경로가 이 폴더 기준입니다.

```bash
cd "C:\Users\KKY\OneDrive - 덕성여자대학교\바탕 화면\organic_synthesis_kgy"
opencode
```

## 2. Upstage 키 등록

키는 <https://console.upstage.ai/api-keys> 에서 발급합니다.

```bash
opencode auth login
#   목록에서 Upstage 를 고르고 키를 붙여 넣습니다.
```

키가 등록됐는지 확인:

```bash
opencode models upstage
#   upstage/solar-pro4 가 보이면 됩니다.
```

> 키를 이 저장소 안 파일에 적지 마세요. OpenCode 가 자기 설정에 보관합니다.

## 3. 모델을 Solar Pro4 로 바꾸기

OpenCode 안에서:

```
/models
```

목록에서 `upstage/solar-pro4` 를 고릅니다.

> 지금 설정된 기본 모델은 `mindlogic/kimi-k3` 입니다. 보고서를 쓰는 동안에는 반드시 Solar Pro4 로 바꿔야 합니다. 다른 모델이 쓴 글을 Solar Pro4 가 썼다고 할 수 없습니다.

쓰는 중에도 확인할 수 있습니다:

```
/status
```

## 4. SKILL.md 를 읽히는 방법

두 가지가 있습니다. **(가)를 권합니다.**

### (가) 합쳐 둔 입력 파일 하나를 주기 — 권장

`results/reproducibility_validation/acetaminophen/report_generation/solar_pro4_full_prompt.md` 에 SKILL.md **전문**과 보고서 작성 지시를 하나로 합쳐 두었습니다.

OpenCode 대화창에 이렇게 적습니다.

```
@results/reproducibility_validation/acetaminophen/report_generation/solar_pro4_full_prompt.md

이 파일의 지침에 따라 보고서 본문을 작성해 주세요.
```

`@` 로 파일을 붙이면 전체 내용이 그대로 들어갑니다. 요약이 아니라 전문이 들어가므로, SKILL.md 를 읽었다는 증빙이 확실합니다.

### (나) OpenCode 의 Skill 기능 쓰기

OpenCode 는 `~/.config/opencode/skills/<이름>/SKILL.md` 를 Skill 로 읽습니다. 이 Skill 을 그 자리에 복사하면 됩니다.

```bash
cp -r "C:\Users\KKY\OneDrive - 덕성여자대학교\바탕 화면\organic_synthesis_kgy/skill/synthesis-report" \
   ~/.config/opencode/skills/synthesis-report
```

이 방식은 모델이 Skill 을 **스스로 불러올 때만** 적용됩니다. 전문이 들어갔는지 확인하기 어렵고, 복사본이 원본과 어긋날 수 있습니다. 그래서 (가)를 권합니다.

## 5. 전달할 실행 프롬프트

4절 (가)의 세 줄이 곧 실행 프롬프트입니다. 더 적을 것이 없습니다. 분량·구성·쓸 수 있는 수치·그림 경로·금지 사항이 전부 그 파일 안에 있습니다.

모델이 중간에 멈추면 이렇게만 적으세요.

```
이어서 계속 써 주세요. 앞서 쓴 부분은 다시 쓰지 마세요.
```

## 6. 기존 분석 결과를 다시 쓰는 실행 (report-only)

모델을 다시 돌리지 않고 이미 있는 결과만으로 보고서 자료를 다시 만드는 방법입니다. 보통은 할 필요가 없습니다. 이미 다 만들어져 있습니다.

```bash
cd "C:\Users\KKY\OneDrive - 덕성여자대학교\바탕 화면\organic_synthesis_kgy"
python skill/synthesis-report/scripts/run_pipeline.py \
    --mode report-only \
    --name acetaminophen \
    --smiles "CC(=O)NC1=CC=C(C=C1)O" \
    --output-dir results/reproducibility_validation/acetaminophen
```

이 명령은 역합성·조건·수율·양자화학 계산을 **다시 하지 않습니다.** 통합 자료와 지시문만 다시 만듭니다.

## 7. 보고서를 저장할 곳

Solar Pro4 가 준 본문을 이 경로에 저장하세요.

```
report/acetaminophen_synthesis_report.md
```

OpenCode 에게 직접 저장시켜도 됩니다.

```
작성한 보고서를 report/acetaminophen_synthesis_report.md 에 저장해 주세요.
```

변환 결과는 같은 폴더에 생깁니다.

| 파일 | 만드는 것 |
|---|---|
| `report/acetaminophen_synthesis_report.md` | Solar Pro4 |
| `report/acetaminophen_synthesis_report.docx` | 변환 스크립트 |
| `report/acetaminophen_synthesis_report.pdf` | Word |

검증 기록은 `results/reproducibility_validation/acetaminophen/report_generation/` 아래에 쌓입니다.

## 8. 보고서가 나온 뒤 검증

명령 하나로 다 합니다.

```bash
cd "C:\Users\KKY\OneDrive - 덕성여자대학교\바탕 화면\organic_synthesis_kgy"
python skill/synthesis-report/scripts/verify_report.py \
    --root . \
    --report report/acetaminophen_synthesis_report.md
```

하는 일:

| 순서 | 검사 | 판정 기준 |
|---|---|---|
| 1 | 그림 | 본문이 가리킨 파일이 실제로 있는지, 이번 분석의 그림이 맞는지 |
| 2 | 참고문헌 | DOI·특허 번호가 실존 확인된 11건 안에 있는지 |
| 3 | 수치 | 본문의 숫자가 결과 파일에 있는지, 뜻을 바꿔 쓰지 않았는지 |
| 4 | DOCX | 교수님 예제와 같은 변환기로 변환 |
| 5 | PDF | Word 로 변환하고 Word 가 센 쪽수를 받음 |
| 6 | 쪽수 | 상한 20쪽, 목표 17~19쪽 |

문제가 나오면 **본문을 직접 고치지 않습니다.** 수정 요청서를 만들어 Solar Pro4 에게 돌려줍니다.

```bash
python skill/synthesis-report/scripts/build_revision_request.py \
    --root . --round 1
```

만들어진 `results/reproducibility_validation/acetaminophen/report_generation/revisions/revision_request_01.md` 를 OpenCode 의 Solar Pro4 대화에 붙여 넣으면 됩니다.

## 9. 제가 할 일

보고서를 주시면 위 검증을 돌리고 결과를 정리해 드리겠습니다. 본문은 고치지 않습니다.
