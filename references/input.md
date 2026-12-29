# One row per trial

Use UTF-8 CSV with a header. Column order is arbitrary. The helper expects exactly these six columns.

| Column | Meaning |
| --- | --- |
| `run_id` | Stable trial ID, unique within policy and domain. Prefix a session ID if counters restart. |
| `policy` | Exactly one of the two supplied policy names. Case matters. |
| `domain` | `sim` or `hardware`. |
| `condition` | A comparable scene or task. Include the distinguishing factors in one label such as `pick-low-light`. |
| `outcome` | `fail`, `success`, `unknown` or blank. |
| `alarm` | `yes`, `no`, `unknown` or blank. |

An alarm is a timely warning under a fixed rule, such as a score crossing a predefined threshold at least 0.5 seconds before failure. On a success, check an equivalent observation window. For interventions that changed the outcome, use an independently adjudicated label or mark the outcome unknown. A truncated recording is evidence of missing coverage.

Blank and unknown labels are never converted to success or silence. The failure rate uses known outcomes. Miss rate uses failures with a known alarm. False alarm rate uses successes with a known alarm. Alarm-only rows supply no evidence of outcome. A denominator of zero gives an undefined rate.

The helper trims outer whitespace, lowercases domain and label tokens, and accepts simple identifiers with letters, digits, spaces, dots, underscores and hyphens. Repeated identical rows count once. Conflicting records for a trial key are excluded together. Fix key collisions upstream before drawing conclusions.

Each failure proportion carries a 95% Wilson score interval for independent Bernoulli trials. Shared seeds, correlated frames or repeated runs from one session can make nominal coverage misleading. Treat a missing-outcome range as a separate sensitivity check. Its extremes assume all retained unknown outcomes succeeded or all failed. It excludes quarantined trials and unrecorded episodes.

Both policies need at least one labeled trial for a condition to enter the equal-weight comparison. It averages condition rates within each domain. It does not pair seeds or estimate a policy effect. If a condition is unavailable, the observed and equal-weight views also differ in coverage. The middle comparison first restricts both policies to the shared scenes, keeping observed counts. This separates coverage changes from reweighting. If a direction becomes a tie, the helper reports a tie rather than counting a sign change.

In JSON, `observed`, `shared_observed` and `equal_weight` are null when unavailable. Each comparison gives the candidate minus baseline change in percentage points as `delta_pp`. The two extreme `missing_delta_bounds_pp` values use opposing best and worst label assignments for the two policies. A scene with no labeled trials for one policy cannot enter the shared comparison, even if its missing labels might later be resolved. The `replay` lists in each condition supply every matching trial ID. Markdown prints up to four examples per issue and policy.
