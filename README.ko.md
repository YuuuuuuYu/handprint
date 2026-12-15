# Handprint

[English](README.md)

Handprint는 파일이나 프로젝트의 최종 결과에 반영된 의사결정을 기준으로 사용자와 AI의 작업 점유율을 추정하는 스킬입니다. 사용자 요구와 AI 제안이 얼마나 반영됐는지, 결정의 출처를 뒷받침할 근거가 얼마나 확보됐는지도 확인할 수 있습니다.

## 설치

[skills/handprint](skills/handprint)를 대상 프로젝트의 스킬 디렉터리에 복사합니다. Python 3.11 이상이 필요합니다. Git이 있으면 변경 이력을 활용하며, `--base` 옵션에는 Git이 필요합니다.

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

## 사용법

아래는 Codex 기준입니다. Claude Code에서는 `$handprint`를 `/handprint`로 바꿉니다.

```text
$handprint
$handprint file src/PaymentService.java
$handprint files src/PaymentService.java docs/payment.md --mode evidence
$handprint project --mode detail --format detailed --md --position bottom
$handprint project --base v1.0.0 --evidence notes/decisions.ndjson --md review.md
```

기본 실행은 현재 프로젝트의 사용자·AI 점유율만 표시합니다. 공백이 있는 경로는 따옴표로 감쌉니다. `file`이나 `files`에 경로를 생략하면 에이전트가 제공하는 활성 파일이나 선택 파일을 사용하고, 대상이 명확하지 않으면 경로를 확인합니다.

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
- **근거**는 근거 확보율, 요구와 AI 제안의 반영률, 의견 차이, 원점수도 보여줍니다.
- **상세**는 분석 파일과 결정의 연결, 결정별 가중치·반영 상태·배점·근거 출처도 보여줍니다.

세부 판정은 [계산 규칙](skills/handprint/references/rubric.md), 이전 문맥을 가져오는 방법은 [근거 형식](skills/handprint/references/evidence-schema.md)에서 확인할 수 있습니다. 에이전트가 가용한 근거를 해석하고, 계산 스크립트가 구조화된 입력으로 결과를 계산합니다. 계산 스크립트는 네트워크를 호출하지 않습니다.

## 기여

이슈와 풀 리퀘스트를 환영합니다. 테스트는 `python3 -m unittest discover -s tests`로 실행합니다.

## 라이선스

[MIT](LICENSE)
