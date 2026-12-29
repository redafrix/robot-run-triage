# Robot run triage · `A` → `B`

122 rows · 118 retained trials · 2 duplicate rows · 1 conflicting ID

- Quarantined hardware `B` / `B-h10`

## Hardware

- Observed mix · 22.2% → 14.3% (**-7.9 pp**) · with missing outcomes **-11.1 to +11.1 pp**
- Shared scenes, observed mix · 20.0% → 20.0% (**+0.0 pp**) · with missing outcomes **-5.7 to +22.9 pp**
- Shared scenes, equal weight · 20.0% → 20.0% (**+0.0 pp**) · with missing outcomes **-5.7 to +22.9 pp**
- Scenes outside the comparison · `fog`, `rain`

| Scene | Policy | Failures [95% CI] | Misses | False alarms | Unknown outcome | Unknown alarm (fail / success) |
|---|---|---|---|---|---:|---:|
| **All trials** | `A` | 2/9 (22.2%) [6.3%–54.7%] | 0/1 (0.0%) | 1/7 (14.3%) | 0 | 1 / 0 |
| **All trials** | `B` | 1/7 (14.3%) [2.6%–51.3%] | 1/1 (100.0%) | 1/5 (20.0%) | 2 | 0 / 1 |
| `daylight` | `A` | 1/5 (20.0%) [3.6%–62.4%] | 0/1 (0.0%) | 1/4 (25.0%) | 0 | 0 / 0 |
| `daylight` | `B` | 1/5 (20.0%) [3.6%–62.4%] | 1/1 (100.0%) | 1/3 (33.3%) | 2 | 0 / 1 |
| `fog` | `A` | 1/4 (25.0%) [4.6%–69.9%] | — | 0/3 (0.0%) | 0 | 1 / 0 |
| `fog` | `B` | — | — | — | 0 | 0 / 0 |
| `rain` | `A` | — | — | — | 0 | 0 / 0 |
| `rain` | `B` | 0/2 (0.0%) [0.0%–65.8%] | — | 0/2 (0.0%) | 0 | 0 / 0 |

- `A` false alarm · `A-h05`
- `A` unknown alarm · `A-h06`
- `B` failure range if unknown outcomes resolve either way · 11.1%–33.3%
- `B` miss · `B-h01`
- `B` false alarm · `B-h02`
- `B` unknown outcomes · `B-h06`, `B-h07`
- `B` unknown alarm · `B-h05`

## Simulation

- Observed mix · 32.0% → 18.0% (**-14.0 pp**)
- Shared scenes, equal weight · 20.0% → 30.0% (**+10.0 pp**)
- **Direction reverses with scene weights.** The same set of scenes gives the opposite sign under equal weights.

| Scene | Policy | Failures [95% CI] | Misses | False alarms | Unknown outcome | Unknown alarm (fail / success) |
|---|---|---|---|---|---:|---:|
| **All trials** | `A` | 16/50 (32.0%) [20.8%–45.8%] | 6/16 (37.5%) | 3/34 (8.8%) | 0 | 0 / 0 |
| **All trials** | `B` | 9/50 (18.0%) [9.8%–30.8%] | 1/9 (11.1%) | 6/41 (14.6%) | 0 | 0 / 0 |
| `daylight` | `A` | 0/10 (0.0%) [0.0%–27.8%] | — | 1/10 (10.0%) | 0 | 0 / 0 |
| `daylight` | `B` | 4/40 (10.0%) [4.0%–23.1%] | 0/4 (0.0%) | 5/36 (13.9%) | 0 | 0 / 0 |
| `fog` | `A` | 16/40 (40.0%) [26.3%–55.4%] | 6/16 (37.5%) | 2/24 (8.3%) | 0 | 0 / 0 |
| `fog` | `B` | 5/10 (50.0%) [23.7%–76.3%] | 1/5 (20.0%) | 1/5 (20.0%) | 0 | 0 / 0 |

- `A` misses · `A-f01`, `A-f02`, `A-f03`, `A-f04` and 2 more
- `A` false alarms · `A-d01`, `A-f17`, `A-f18`
- `B` miss · `B-f01`
- `B` false alarms · `B-d05`, `B-d06`, `B-d07`, `B-d08` and 2 more

Failures use labeled trials. Misses use failures with known alarms. False alarms use successes with known alarms. A dash means no denominator. Intervals assume independent trials (Wilson 95%). Changes use candidate minus baseline, in percentage points (pp). Equal weights describe a hypothetical mix of shared scenes. Missing-outcome bounds vary unknown labels from all successes to all failures within the included trials.
