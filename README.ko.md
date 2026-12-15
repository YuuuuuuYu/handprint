# Handprint

[English](README.md)

Handprint는 파일이나 프로젝트의 최종 동작·설계·제약에 **사용자의 의도와 AI의 독자적인 판단이 각각 얼마나 반영됐는지**를 추정합니다. 결과에 남은 의사결정을 기준으로 계산하며 코드 줄 수, 작업 시간, 프롬프트 길이, 커밋 수는 점수에 포함하지 않습니다.

사용자가 결제 한도를 정했다면 AI가 구현 코드를 전부 작성해도 결제 한도는 사용자 결정입니다. AI가 별도로 재시도 정책을 정하고 실제 서비스 동작에 반영했다면 해당 정책은 AI 결정입니다.

## 설치

[skills/handprint](skills/handprint)를 대상 프로젝트의 스킬 디렉터리에 복사합니다. Codex CLI, Claude Code, Gemini CLI는 동일한 [Agent Skills](https://agentskills.io/specification) 패키지를 사용하며 설치 경로와 호출 방식이 에이전트마다 다릅니다.

| 에이전트 | 프로젝트 내 설치 경로 | 호출 |
| --- | --- | --- |
| Codex CLI | `.agents/skills/handprint/` | `$handprint` |
| Claude Code | `.claude/skills/handprint/` | `/handprint` |
| Gemini CLI | `.agents/skills/handprint/` | Handprint 스킬을 사용해 달라고 요청 |
| 기타 Agent Skills 호환 에이전트 | 해당 에이전트의 스킬 경로 | 해당 에이전트의 호출 방식 사용 |

GitHub CLI 2.90.0 이상이면 대상 프로젝트에서 바로 설치할 수 있습니다. 필요에 따라 `codex`를 `claude-code` 또는 `gemini-cli`로 바꿉니다.

```sh
gh skill install YuuuuuuYu/handprint handprint --agent codex --scope project
```

## 실행 요건

- **Python 3.11 이상**과 표준 라이브러리를 사용합니다. 에이전트에는 작업 디렉터리를 읽고 Python 명령을 실행할 권한이 필요합니다. 실행 환경에 따라 `python3`, `python`, `py -3`을 사용합니다.
- **Git**은 일반 디렉터리 분석에서는 선택 사항입니다. `--base`로 변경분을 비교할 때는 Git 실행 파일과 저장소가 필요합니다.
- **Markdown 저장**에는 쓰기 권한과 하드 링크를 지원하는 파일시스템이 필요합니다. 완성된 보고서를 기존 파일을 덮어쓰지 않고 저장하는 데 사용합니다.
- 실행 스크립트에 별도 Python 패키지, Node.js, 데이터베이스, API 키는 필요하지 않습니다.

## 사용법

아래는 Codex 기준입니다. Claude Code에서는 `$handprint`를 `/handprint`로 바꿉니다.

```text
$handprint
$handprint file src/PaymentService.java
$handprint files src/PaymentService.java docs/payment.md --mode evidence
$handprint project --mode detail --format detailed --md --position bottom
$handprint project --base v1.0.0 --evidence notes/decisions.ndjson --md review.md
```

기본 실행은 현재 프로젝트의 사용자·AI 점유율만 표시합니다. 채팅과 Markdown 보고서의 출력은 영어입니다.

```text
User 62.5% · AI 37.5%
```

공백이 있는 경로는 따옴표로 감쌉니다. `file`이나 `files`에 경로를 생략하면 에이전트가 제공하는 활성 파일이나 선택 파일을 사용하고, 대상이 명확하지 않으면 경로를 확인합니다.

| 인자 | 기능 | 기본값 |
| --- | --- | --- |
| `project`, `file [path]`, `files [paths...]` | 프로젝트, 파일 하나 또는 여러 파일을 분석 | `project` |
| `--mode [simple\|evidence\|detail]` | 점유율만, 근거 요약 또는 결정별 상세 출력 | `simple` |
| `--format [compact\|detailed]` | 간결한 줄 또는 구조화된 형식으로 출력 | `compact` |
| `--md [path]` | 결과를 새 Markdown 보고서에 저장 | 채팅만 출력. `--md`만 입력하면 `handprint.md` 저장. |
| `--position [top\|bottom]` | Markdown 보고서에서 계산 결과를 근거보다 위나 아래에 배치 | `top` |
| `--base [git-ref]` | Git 커밋이나 참조를 기준으로 변경분 분석 | 현재 상태. `--base`만 입력하면 `HEAD` 기준. |
| `--evidence [path.ndjson]` | 이전 세션 근거 추가. 여러 파일은 옵션 반복. | 근거 파일 없이 실행 |

출력 모드와 형식은 채팅과 Markdown에 함께 적용합니다. 위치 옵션은 Markdown 보고서에 적용합니다. 단순 모드에서는 문서 전체가 점유율 두 개라 위치에 따른 차이가 없습니다. 기존 보고서는 덮어쓰지 않습니다.

## 계산 스펙

핵심·주요·세부 결정에 각각 5·3·1의 가중치를 부여합니다. 가중치에 실제 반영 정도를 곱하고, 해당 결정에 대한 사용자와 AI의 기여 비율로 배점을 나눕니다. 여러 파일에 연결된 결정도 선택한 범위에서 한 번만 집계합니다.

- **단순**은 점유율 두 개를 표시합니다. 귀속을 뒷받침할 근거가 없으면 산정을 보류합니다.
- **근거**는 근거 확보율, 요구와 AI 제안의 반영률, AI 제안 수용률, 의견 차이, 원점수도 보여줍니다.
- **상세**는 분석 파일과 결정의 연결, 결정별 가중치·반영 상태·배점·근거 출처도 보여줍니다.

세부 판정은 [계산 규칙](skills/handprint/references/rubric.md), 이전 문맥을 가져오는 방법은 [근거 형식](skills/handprint/references/evidence-schema.md)에서 확인할 수 있습니다. 에이전트가 가용한 근거를 해석하고, 계산 스크립트가 구조화된 입력으로 결과를 계산합니다. 계산 스크립트는 네트워크를 호출하지 않습니다.

## 사례별 계산 예시

모든 사례에서 사용자가 결제 한도(가중치 5)를 정했다고 가정합니다. 재시도 관련 결정의 가중치는 3입니다. 수용률과 근거 확보율은 `--mode evidence`, 어떤 파일과 근거가 계산에 들어갔는지는 `--mode detail`에서 확인할 수 있습니다.

| 사례 | 사용자 / AI | 계산 근거 |
| --- | --- | --- |
| AI가 지시받은 결제 한도를 서비스 코드, 테스트, 문서에 구현 | 100.0% / 0.0% | 여러 파일에 걸쳐도 사용자 결정 한 건 |
| AI가 재시도 정책을 스스로 정했고 실제 반영 | 62.5% / 37.5% | 사용자 5점과 AI 3점. 사용자 반응은 미확인일 수 있음. |
| 사용자가 AI 답변에서 추천한 재시도 정책을 그대로 승인했고 실제 반영 | 62.5% / 37.5% | 제안은 수용·반영됐고 재시도 정책의 출처는 AI |
| 사용자가 정책을 승인했지만 아직 구현되지 않음 | 100.0% / 0.0% | AI 제안은 수용됐고 현재 결과 배점은 0점 |
| 사용자가 AI 정책의 주요 조건을 바꾼 뒤 수용했고 실제 반영 | 71.9% / 28.1% | 재시도 결정 자체는 사용자 25%, AI 75%. 전체 합계는 사용자 5.75점과 AI 2.25점. |
| 사용자가 AI 정책을 거부하고 새 정책을 직접 정해 반영 | 100.0% / 0.0% | 사용자 대안에 3점을 부여하고 AI 제안에는 의견 차이 1건을 기록 |
| 62.5% / 37.5% 사례에서 귀속 미확인 결정(3점)과 반영 미확인 결정(최대 1점)도 발견 | 62.5% / 37.5% | 식별된 결정의 근거 확보율은 66.7% (가능한 12점 중 8점) |

AI 제안 수용률은 사용자가 명시적으로 반응한 제안을 기준으로 계산합니다. 제안 반영률은 실제 파일의 구현 여부를 기준으로 계산합니다. 근거 확보율은 식별된 결정 안에서의 수치입니다. 이전 대화가 없거나 조사하지 못한 범위가 있으면 분석에 한계가 생길 수 있으며, 단순 모드는 점유율 두 개만 표시합니다.

## 기여

이슈와 풀 리퀘스트를 환영합니다. 테스트는 `python3 -m unittest discover -s tests`로 실행합니다.

## 라이선스

[MIT](LICENSE)
