# Scoring rubric

A decision represents an independently verifiable effect or constraint. Count one id per decision across its source, tests, configuration and documentation. Implementation volume and time have no weight. Explicit steps that only carry out an already specified decision share its attribution.

| Impact | Points | Examples |
| --- | ---: | --- |
| Core | 5 | Task-defining behavior, public interface, essential constraint |
| Material | 3 | Independent behavior, consequential design choice or error handling |
| Detail | 1 | Narrow but observable choice |

| User fraction | Criteria |
| ---: | --- |
| 1 | The user specified the actual behavior, or replaced an AI proposal with a user-defined outcome |
| 0.75 | The user's plan controls the outcome and the AI supplies a material part of it |
| 0.5 | Both shaped an indivisible decision to a comparable degree |
| 0.25 | An AI-originated plan remains and the user makes a substantive selection or revision |
| 0 | The AI determines material behavior independently and it remains in the result |
| null | The available evidence cannot establish a user/AI origin, including unresolved third-party authorship |

A user saying “use it” after an AI suggestion can confirm adoption. That approval alone leaves the AI as the decision origin. Choosing among materially distinct alternatives can earn user credit for the choice. Record a genuine objection or substantive correction once, even if several messages discuss it. If the user reverses a suggestion, score the surviving decision separately. A broad goal and its independent technical choices can be separate decisions when each can be verified.

Reflection factors are full (1), partial (0.5), none (0) and unknown. Separate independently verifiable requirements before using partial reflection. Superseded decisions and suggestions have no reflection points. Superseded user requirements are inactive and leave the requirement denominator. Unconfirmed approvals and silence cannot establish reflection. An accepted discussion can contribute when its outcome is visible in a project artifact such as an approved decision document.

Decision points are weight times reflection. Multiply by the user fraction or its complement. The share denominator includes only attributable points. Coverage divides attributable points by all verified reflected points, including unknown authorship. Unknown reflection stays out of the coverage denominator and is reported separately. Requirement and proposal reflection are weighted within the respective group, excluding unresolved reflection from each denominator. Track user response separately from proposal reflection.
