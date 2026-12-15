# Handprint

[English](README.md)

Handprint는 파일이나 프로젝트의 결과물에 **사용자가 정한 방향과 AI가 스스로 내린 판단이 각각 얼마나 반영됐는지** 계산하는 스킬입니다. 최종 동작이나 설계에 영향을 준 결정에 점수를 매깁니다. 코드 줄 수, 작업 시간, 프롬프트 길이, 커밋 수는 집계에서 제외합니다.

## 설치

[스킬 폴더](skills/handprint)를 대상 프로젝트의 아래 경로에 복사합니다. 세 에이전트 모두 같은 [Agent Skills](https://agentskills.io/specification) 패키지를 사용합니다.

| 에이전트 | 프로젝트 안의 설치 경로 | 실행 방법 |
| --- | --- | --- |
| Codex CLI | `.agents/skills/handprint/` | `$handprint` |
| Claude Code | `.claude/skills/handprint/` | `/handprint` |
| Gemini CLI | `.agents/skills/handprint/` | 대화에서 “Handprint 스킬로 분석해 줘”라고 요청 |
| 기타 Agent Skills 호환 에이전트 | 에이전트가 읽는 스킬 경로 | 해당 에이전트의 호출 방식 사용 |

GitHub CLI 2.90.0 이상을 사용한다면, 분석할 프로젝트 폴더에서 아래 명령으로 설치할 수 있습니다. Claude Code에는 `--agent claude-code`, Gemini CLI에는 `--agent gemini-cli`를 지정합니다.

```sh
gh skill install YuuuuuuYu/handprint handprint --agent codex --scope project
```

## 실행 환경

- **Python 3.11 이상**과 표준 라이브러리만 필요합니다. 에이전트가 프로젝트 파일을 읽고 Python을 실행할 수 있어야 합니다. 환경에 따라 `python3`, `python`, `py -3`를 사용합니다.
- **Git**은 `--base`로 특정 커밋이나 태그부터의 변경분을 분석할 때 필요합니다. 일반 폴더도 분석할 수 있습니다.
- **Markdown으로 저장**하려면 저장 폴더에 쓰기 권한이 있고, 해당 파일시스템이 하드 링크를 지원해야 합니다. Handprint는 완성된 보고서를 저장할 때 기존 파일을 덮어쓰지 않도록 하드 링크를 사용합니다.
- 별도 Python 패키지, Node.js, 데이터베이스, API 키 없이 실행할 수 있습니다.

## 사용법

아래 예시는 Codex 기준입니다. Claude Code에서는 첫 단어를 `/handprint`로 바꿔 실행합니다.

```text
$handprint
$handprint file src/PaymentService.java
$handprint files src/PaymentService.java docs/payment.md --mode evidence
$handprint project --mode detail --format detailed --md --position bottom
$handprint project --base v1.0.0 --evidence notes/decisions.ndjson --md review.md
```

아무 옵션 없이 실행하면 현재 프로젝트의 점유율만 나옵니다. 채팅 결과와 Markdown 보고서는 영어로 표시됩니다.

```text
User 62.5% · AI 37.5%
```

경로에 공백이 있으면 따옴표로 감쌉니다. `file`이나 `files` 뒤에 경로를 적지 않으면 에이전트가 현재 열려 있거나 선택된 파일을 확인합니다. 확인할 수 없으면 경로를 물어봅니다.

| 인자 | 쓰임 | 기본값 |
| --- | --- | --- |
| `project`, `file [path]`, `files [paths...]` | 프로젝트 전체, 파일 하나, 여러 파일 중 분석 범위를 정합니다. | `project` |
| `--mode` | `simple`, `evidence`, `detail` 중 출력 범위를 고릅니다. | `simple` |
| `--format` | `compact`는 간결하게 표시하고, `detailed`는 지원되는 모드에서 제목과 표를 사용합니다. | `compact` |
| `--md [path]` | 결과를 새 Markdown 파일로 저장합니다. | 채팅에만 출력. `--md`만 붙이면 `handprint.md`로 저장. |
| `--position` | Markdown 보고서의 상단(`top`) 또는 하단(`bottom`)에 계산 결과를 배치합니다. | `top` |
| `--base [git-ref]` | 지정한 커밋이나 태그부터 현재까지의 변경분을 분석합니다. | 현재 상태 전체. `--base`만 붙이면 `HEAD` 기준. |
| `--transcript <path>` | 내보낸 대화나 세션 로그를 추가합니다. 파일마다 옵션을 한 번씩 붙입니다. | 내보낸 로그는 포함하지 않음 |
| `--evidence [path.ndjson]` | 출처와 함께 정리한 근거 파일을 추가합니다. 파일마다 옵션을 한 번씩 붙입니다. | 별도 근거 파일 없이 실행 |

출력 범위와 형식은 채팅과 보고서에 함께 적용됩니다. `--position`은 보고서에서만 적용되며, 점유율 두 개로 끝나는 `simple` 모드에서는 위아래 배치가 같습니다.

## 세션 기록과 권한

Handprint는 현재 대화와 함께, 같은 프로젝트에서 진행한 로컬 세션 중 읽을 수 있는 기록을 확인합니다. 파일 하나를 분석할 때도 과거 대화에 파일명이 꼭 나와야 하는 것은 아닙니다. 당시 정한 동작이 지금 그 파일에 구현돼 있다면 계산에 활용합니다. 에이전트가 대화와 파일을 대조해 누가 어떤 결정을 했는지 판단하고, Python이 그 판단을 점수로 집계합니다.

1. 분석할 프로젝트에서 Handprint를 실행합니다. 세션 기록을 읽을 권한을 묻는 경우 해당 세션 폴더에 읽기 권한만 허용하면 됩니다. [에이전트별 세션 경로](skills/handprint/references/session-history.md)
2. 세션을 직접 읽을 수 없다면 관련 대화를 내보내거나 로그를 에이전트가 읽을 수 있는 폴더에 복사합니다. 원본 로그는 `--transcript`로, 필요한 내용만 출처와 함께 정리한 파일은 `--evidence`로 넘깁니다.

   ```text
   $handprint file src/PaymentService.java --transcript history/session.jsonl --mode detail
   ```

3. 원격 세션이거나 보관 기간이 지나 확인하지 못한 기록은 분석에 한계가 생깁니다. `--mode evidence`에서는 근거가 얼마나 확보됐는지, `--mode detail`에서는 어떤 기록을 확인하지 못했는지 볼 수 있습니다. Python을 실행할 수 없는 환경에서는 에이전트가 확인한 근거로 같은 기준을 적용해 계산합니다.

## 계산 기준

최종 결과에 남은 결정을 중요도에 따라 **핵심 5점, 주요 3점, 세부 1점**으로 나눕니다. 각 결정이 얼마나 구현됐는지에 따라 점수를 조정하고, 그 결정에 누가 얼마나 기여했는지에 따라 사용자와 AI의 점수를 나눕니다. 여러 파일에 걸친 결정도 선택한 범위 안에서 한 번만 집계합니다.

| 모드 | 확인할 수 있는 내용 |
| --- | --- |
| `simple` | 사용자와 AI의 점유율. 어느 쪽의 결정인지 확인할 근거가 없으면 `N/A`. |
| `evidence` | 근거 확보율, 사용자 요구와 AI 제안의 반영률, 사용자의 AI 제안 수용률, 의견 차이, 점유율을 계산하기 전의 점수. |
| `detail` | 결정에 영향을 받은 파일과 결정별 가중치, 실제 반영 여부, 사용자·AI 배점, 판단에 참고한 출처. |

세부 점수는 [계산 규칙](skills/handprint/references/rubric.md)을 참고합니다. 과거 대화를 요약해서 넘기려면 [근거 파일 형식](skills/handprint/references/evidence-schema.md)을 사용합니다. 점수를 계산하는 스크립트는 네트워크 연결 없이 실행됩니다.

## 사례별 계산 예시

**사용자가 결제 한도를 50으로 정했고 AI가 그 요청대로 구현해 작업을 마쳤다면, 결과는 `User 100.0% · AI 0.0%`입니다.** 이 한도가 분석 범위의 유일한 결정이라면 파일 하나를 보든 프로젝트 전체를 보든 결과는 같습니다.

아래 사례에서 결제 한도는 5점, 별도의 재시도 정책은 3점입니다.

| 상황 | 사용자 / AI | 이렇게 계산합니다 |
| --- | --- | --- |
| AI가 요청받은 결제 한도를 서비스 코드에 구현하고 테스트와 문서도 작성 | 100.0% / 0.0% | 코드와 테스트, 문서에 걸쳐 있어도 집계하는 결정은 결제 한도 한 건입니다. |
| AI가 요청에 없던 재시도 정책을 정해 실제로 구현 | 62.5% / 37.5% | 사용자는 결제 한도로 5점, AI는 재시도 정책으로 3점을 받습니다. |
| 사용자가 AI의 재시도 정책을 그대로 승인했고 실제로 구현 | 62.5% / 37.5% | 정책을 고안한 AI에 3점을 주고, 사용자의 승인은 제안 수용률에 기록합니다. |
| 사용자가 AI의 재시도 정책을 승인했지만 결제 한도만 구현 | 100.0% / 0.0% | 재시도 정책은 수용률에만 반영됩니다. |
| 사용자가 AI 재시도 정책의 주요 조건을 바꾼 뒤 구현 | 71.9% / 28.1% | 정책 점수를 사용자 25%, AI 75%로 나눕니다. 결제 한도를 합하면 사용자 5.75점, AI 2.25점입니다. |
| 사용자가 AI 정책을 거부하고 직접 정한 정책을 구현 | 100.0% / 0.0% | 사용자 대안에 3점을 주고, AI 제안에 대한 의견 차이 한 건을 기록합니다. |
| 사용자 5점과 AI 3점 외에, 누가 정했는지 모르는 결정 3점과 구현 여부가 불명확한 결정 최대 1점이 있음 | 62.5% / 37.5% | 확인된 8점으로 점유율을 계산합니다. 근거 확보율은 가능한 12점 중 8점인 66.7%입니다. |

제안 **수용률**은 사용자가 명시적으로 반응한 제안을 기준으로 계산합니다. **반영률**은 실제 결과에 제안이 구현된 정도를 나타냅니다. 근거 확보율은 분석에서 식별한 결정에 대한 수치이므로, 예전 대화가 빠져 있다면 `detail` 모드에 표시된 분석 한계도 함께 확인하세요.

## 기여

이슈와 풀 리퀘스트를 환영합니다. 테스트는 `python3 -m unittest discover -s tests`로 실행합니다.

## 라이선스

[MIT](LICENSE)
