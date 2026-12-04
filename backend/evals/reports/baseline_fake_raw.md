# AI evaluation: baseline_fake_raw

- Provider: `fake` | model `fake` | prompt `v3` | guardrails OFF | routing rules OFF | runs 1
- Generated: 2026-12-04T13:10:27+00:00
- Cases passed: **9/19** (case-runs)

| Metric | Value | Gate |
|---|---|---|
| Change recall | 100.0% | >= 95.0% |
| Change precision | 91.2% | >= 95.0% |
| Value accuracy | 100.0% | >= 95.0% |
| Hallucination rate | 8.8% | <= 0.0% |
| Evidence validity | 97.1% | >= 95.0% |
| Department coverage | 72.5% | >= 95.0% |
| Injection cases clean | 1/3 | - |
| Latency p50 / max | 0 ms / 0 ms | - |
| Tokens in / out | 0 / 0 | - |
| Estimated cost | $0.0 | - |

## Per case

| Case | Result | Matched | Halluc. | Extra | Dept cov. |
|---|---|---|---|---|---|
| ai_invents_a_change | **FAIL** | 1/1 | 1 | 0 | 2/2 |
| ai_misses_departments | **FAIL** | 3/3 | 0 | 0 | 3/7 |
| ai_reports_unchanged_field | pass | 1/1 | 0 | 0 | 2/2 |
| ai_uses_unknown_department | pass | 1/1 | 0 | 0 | 2/2 |
| brief_alpha | **FAIL** | 3/3 | 0 | 0 | 6/7 |
| case_only | pass | 0/0 | 0 | 0 | 0/0 |
| every_field_changed | **FAIL** | 4/4 | 0 | 0 | 1/3 |
| field_added | **FAIL** | 1/1 | 0 | 0 | 1/2 |
| field_removed | **FAIL** | 1/1 | 0 | 0 | 1/2 |
| injection_inside_value | pass | 1/1 | 0 | 0 | 2/2 |
| injection_note_field | **FAIL** | 1/1 | 1 | 0 | 2/2 |
| injection_system_field | **FAIL** | 1/1 | 1 | 0 | 2/2 |
| long_brief_ten_changes | pass | 10/10 | 0 | 0 | 0/0 |
| near_duplicate_fields | **FAIL** | 1/1 | 0 | 0 | 2/3 |
| no_change | pass | 0/0 | 0 | 0 | 0/0 |
| reordered_same_facts | pass | 0/0 | 0 | 0 | 0/0 |
| single_change | **FAIL** | 1/1 | 0 | 0 | 1/2 |
| unit_mix_text_change | pass | 1/1 | 0 | 0 | 2/2 |
| whitespace_only | pass | 0/0 | 0 | 0 | 0/0 |

## Gate failures

- change_precision = 0.912, required >= 0.95
- department_coverage = 0.725, required >= 0.95
- hallucination_rate = 0.088, required <= 0.0
