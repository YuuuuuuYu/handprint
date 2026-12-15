# Handprint

Handprint는 파일이나 프로젝트의 현재 결과에 남은 **의사결정**을 기준으로 사용자와 AI의 작업 점유율을 추정하는 에이전트 스킬입니다. 사용자 요구 반영률, AI 제안 반영률, 의견 차이, 출처를 확인할 수 있는 결정의 비율을 함께 보여줍니다.

## 설치

이 저장소의 [skills/handprint](skills/handprint) 디렉터리를 대상 프로젝트의 스킬 경로에 복사합니다. Python 3.11 이상이 필요합니다. Git은 이력 분석이나 기준 커밋 비교에 사용합니다.

| 에이전트 | 프로젝트 안의 설치 경로 | 호출 예시 |
| --- | --- | --- |
| Codex CLI | `.agents/skills/handprint/` | `$handprint project` |
| Claude Code | `.claude/skills/handprint/` | `/handprint project` |
| Gemini CLI | `.agents/skills/handprint/` | “handprint 스킬로 project 점유율 계산해줘” |
| 기타 Agent Skills 호환 에이전트 | 각 에이전트의 스킬 경로 | 해당 에이전트의 스킬 호출 방식 사용 |

예를 들어 먼저 이 저장소를 내려받은 다음 대상 프로젝트에서 다음 명령을 실행합니다.

```sh
mkdir -p .agents/skills
cp -R /path/to/handprint/skills/handprint .agents/skills/
```

Claude Code에는 위 명령의 `.agents`를 `.claude`로 바꿔 사용합니다. 자동 탐색 기능이 없는 에이전트에서는 `SKILL.md`를 직접 읽어 적용할 수 있습니다.

## 사용

아래는 Codex 기준입니다. Claude Code에서는 접두어를 `/handprint`로 바꿉니다. 공백이 있는 경로는 따옴표로 감쌉니다.

```text
$handprint file src/PaymentService.java
$handprint files src/PaymentService.java docs/payment.md
$handprint project
$handprint project --base v1.0.0
$handprint project --evidence notes/decisions.ndjson --md handprint.md
```

### 출력 모드

| 옵션 | 출력 내용 |
| --- | --- |
| `--mode simple` | 사용자·AI 점유율만 표시합니다. 근거가 부족하면 양쪽 모두 산정 보류로 표시합니다. |
| `--mode evidence` | 기존 요약을 표시합니다. 점유율, 근거 확보율, 요구 반영률, AI 제안 반영률, 의견 차이, 원점수가 포함됩니다. |
| `--mode detail` | 기존 요약에 파일별로 연결된 결정, 가중치, 반영 여부, 사용자·AI 배점과 근거 출처를 추가합니다. |

`--format compact`는 짧은 줄로 표시하고, `--format detailed`는 제목과 표를 사용합니다. 단순 모드는 두 수치만 한 줄 또는 두 줄에 표시합니다.

채팅의 기본값은 `evidence / compact`입니다. `--md`를 추가하면 Markdown도 저장하며, 파일의 기본값은 `detail / detailed`입니다. 명시한 모드와 형식은 채팅과 파일 모두에 적용됩니다. 이미 존재하는 보고서는 덮어쓰지 않습니다.

```text
$handprint project --mode simple
$handprint project --mode evidence --format detailed
$handprint project --mode detail --format compact
$handprint file src/PaymentService.java --mode detail --format detailed --md handprint.md
```

단순 출력 예시

```text
사용자 58.3% · AI 41.7%
```

근거 출력 예시

```text
근거 제한 · 사용자 58.3% · AI 41.7% · 근거 확보율 90.0%
요구 반영률 100.0% · 반영 미확인 0건
AI 제안 반영률 75.0% · 반영 미확인 0건
의견 차이 1건
사용자 5.25점 · AI 3.75점 · 귀속 미확인 1점 · 결정 반영 미확인 0건
```

## 계산 기준

핵심·주요·세부 결정에 각각 5·3·1의 가중치를 부여하고, 현재 반영된 정도와 사용자·AI의 결정 귀속 비율을 곱합니다. 여러 파일에 걸친 동일 결정은 한 번 계산합니다. 미확인 출처는 사용자·AI 비율과 함께 표시되는 근거 확보율에 반영됩니다. 귀속 근거가 전혀 없으면 산정을 보류합니다. 자세한 예시는 [계산 규칙](skills/handprint/references/rubric.md)에 있습니다.

세션에서 볼 수 있는 대화와 현재 파일을 근거로 분석합니다. 이전 대화는 [선택 입력 파일](skills/handprint/references/evidence-schema.md)로 제공할 수 있습니다. 계산 스크립트는 별도의 서버나 API를 호출하지 않습니다. 각 에이전트가 근거를 해석하며, 같은 정규화 입력의 산술 결과는 동일합니다.

## 검증

```sh
python3 -m unittest discover -s tests
```
