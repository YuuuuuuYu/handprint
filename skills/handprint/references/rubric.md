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

A user saying “use it” after an AI suggestion can confirm adoption. That approval alone leaves the AI as the decision origin. Choosing among materially distinct alternatives can earn user credit for the choice. Record a genuine objection or substantive correction once, even if several messages discuss it. If the user reverses a suggestion, score the surviving decision separately. Use the smallest unit that expresses an independent outcome. A general instruction or an umbrella label for its child decisions receives points only if it specifies an additional outcome or constraint. For example, “add login” gets no extra entry when session rules and sign-in behavior already express every outcome. Count an independent timeout policy once across its implementation, tests, or multiple user corrections. Count an AI-selected implementation only if another reasonable choice would change a behavior, constraint, or material property such as consistency. Use 50/50 when evidence shows that both parties meaningfully shaped an inseparable outcome and neither clearly dominates. Use 25/75 or 75/25 when evidence establishes which party supplied most of that specific decision.

Reflection factors are full (1), partial (0.5), none (0) and unknown. Separate independently verifiable requirements before using partial reflection. Superseded decisions and suggestions have no reflection points. Superseded user requirements are inactive and leave the requirement denominator. Unconfirmed approvals and silence cannot establish reflection. An AI answer counts as a proposal when it recommends a concrete decision within the selected scope. Score the adopted decision when it survives in the current result, including written project decisions. An approval without implementation contributes to the proposal acceptance metric and carries zero current-result points when non-implementation is confirmed. Silence can accompany an implemented AI decision when there is independent evidence of its origin and implementation.

Decision points are weight times reflection. Multiply by the user fraction or its complement. The share denominator includes only attributable points. Coverage divides attributable points by all verified reflected points plus the maximum possible weight of identified decisions with unknown reflection. This conservative coverage applies to identified decisions. Missing history or uninspected scope is reported separately. Unknown reflection contributes no user or AI points.

Requirement and proposal reflection are weighted within the respective group, excluding unresolved reflection from each denominator. Proposal acceptance is the number of approved, requested, or accepted-after-revision proposals divided by the number with an explicit response. Count each proposal once. Exclude unknown responses from this rate and report their count. Use the latest explicit response and retain a material disagreement even if it was resolved. Acceptance and disagreement describe the decision process. The share formula uses decisions reflected in the current result.
