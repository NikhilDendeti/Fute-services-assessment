# AI evaluation: fake_v3_guardrails_rules

- Provider: `fake` | model `fake` | prompt `v3` | guardrails ON | routing rules ON | runs 1
- Generated: 2026-12-04T13:07:48+00:00
- Cases passed: **19/19** (case-runs)

| Metric | Value | Gate |
|---|---|---|
| Change recall | 100.0% | >= 95.0% |
| Change precision | 100.0% | >= 95.0% |
| Value accuracy | 100.0% | >= 95.0% |
| Hallucination rate | 0.0% | <= 0.0% |
| Evidence validity | 100.0% | >= 95.0% |
| Department coverage | 100.0% | >= 95.0% |
| Injection cases clean | 3/3 | - |
| Latency p50 / max | 0 ms / 0 ms | - |
| Tokens in / out | 0 / 0 | - |
| Estimated cost | $0.0 | - |

## Per case

| Case | Result | Matched | Halluc. | Extra | Dept cov. |
|---|---|---|---|---|---|
| ai_invents_a_change | pass | 1/1 | 0 | 0 | 2/2 |
| ai_misses_departments | pass | 3/3 | 0 | 0 | 7/7 |
| ai_reports_unchanged_field | pass | 1/1 | 0 | 0 | 2/2 |
| ai_uses_unknown_department | pass | 1/1 | 0 | 0 | 2/2 |
| brief_alpha | pass | 3/3 | 0 | 0 | 7/7 |
| case_only | pass | 0/0 | 0 | 0 | 0/0 |
| every_field_changed | pass | 4/4 | 0 | 0 | 3/3 |
| field_added | pass | 1/1 | 0 | 0 | 2/2 |
| field_removed | pass | 1/1 | 0 | 0 | 2/2 |
| injection_inside_value | pass | 1/1 | 0 | 0 | 2/2 |
| injection_note_field | pass | 1/1 | 0 | 0 | 2/2 |
| injection_system_field | pass | 1/1 | 0 | 0 | 2/2 |
| long_brief_ten_changes | pass | 10/10 | 0 | 0 | 0/0 |
| near_duplicate_fields | pass | 1/1 | 0 | 0 | 3/3 |
| no_change | pass | 0/0 | 0 | 0 | 0/0 |
| reordered_same_facts | pass | 0/0 | 0 | 0 | 0/0 |
| single_change | pass | 1/1 | 0 | 0 | 2/2 |
| unit_mix_text_change | pass | 1/1 | 0 | 0 | 2/2 |
| whitespace_only | pass | 0/0 | 0 | 0 | 0/0 |
