# Robot Run Triage

**Did the robot improve, or did the tests get easier?** This Codex skill reads episode logs, checks how the mix of scenes changed and identifies runs worth replaying. The included Python tool works offline with no third-party packages.

![Robot arm pointing to a reversal in the synthetic simulation. Policy A to B goes from 32% to 18% observed failures, but from 20% to 30% under equal scene weights.](assets/cover.png)

## Try it in 30 seconds

With Python 3.9 or newer, run these commands from a terminal.

```sh
git clone https://github.com/redafrix/robot-run-triage.git
cd robot-run-triage
python3 robot-run-triage/scripts/triage.py examples/orchard.csv --baseline A --candidate B
```

The [sample CSV](examples/orchard.csv) contains **synthetic data only**. See its [full Markdown report](examples/report.md), or add `--json` to get all trial IDs and exact counts for downstream analysis.

## Worked example

A picking robot runs two policies. A shadow monitor records warnings without changing the action. The export interleaves hardware and simulation, repeats two records and gives a hardware trial two different outcomes.

```csv
run_id,policy,domain,condition,outcome,alarm
A-f36,A,sim,fog,success,no
A-h06,A,hardware,fog,fail,
B-f01,B,sim,fog,fail,no
B-h10,B,hardware,daylight,fail,no
B-h10,B,hardware,daylight,success,no
```

From **122 rows**, the helper removes the two duplicate copies and quarantines both versions of `B-h10`. That leaves **100 simulated trials** and **18 hardware trials**.

| Simulated scene | A failures | B failures | Change in percentage points |
| --- | ---: | ---: | ---: |
| Daylight | 0/10 = 0% | 4/40 = 10% | +10 |
| Fog | 16/40 = 40% | 5/10 = 50% | +10 |
| Observed mix | 16/50 = 32% | 9/50 = 18% | −14 |
| Equal weight per scene | 20% | 30% | +10 |

**The headline reverses.** Four in five trials for B were in daylight. For A, four in five were in fog. Both observed scene rates are worse for B, and the intervals are wide. Give each scene half the weight as a sensitivity check and the apparent advantage disappears.

**The warning trade-off matters too.** In simulation, missed warnings fall from 6/16 to 1/9 failures. False alarms rise from 3/34 to 6/41 successes. These pooled alarm rates are also sensitive to scene mix.

**Replay plan**

1. Review the conflicting labels on `B-h10` and replay `B-h01`, the hardware failure without a recorded warning.
2. Recover the missing outcomes for `B-h06` and `B-h07`. Across all retained B hardware runs, the failure rate could be anywhere from 1/9 to 3/9.
3. Re-run both policies with matched conditions and seeds. On hardware only daylight has labels for both policies, with one failure in five labeled runs each. A hardware ranking would be premature.

## What testing changed

- A holdout with one scene exclusive to policy A flipped the conclusion before any reweighting. The report now shows an intermediate comparison that keeps the original trial counts on shared scenes.
- An export with every hardware ID in conflict made the hardware section disappear. It now stays visible, with unavailable estimates and the quarantined IDs.
- Missing outcomes can change the direction of a comparison. The report now gives the extreme differences compatible with the retained unknown labels.
- A 29/29 test exposed a rounding error at the endpoint of the Wilson interval. The helper now returns the exact boundary.

Run the suite from the repository root with `python3 -B -m unittest discover -s tests -v`. The [tests](tests/test_triage.py) check all nine outcome and alarm combinations, missing data, duplicate keys, reversed policy order, mixed domains, UTF-8 exports with a byte order mark, standalone JSON output and a reproducible report.

The estimates describe the recorded trials. Wilson intervals assume independent observations. Matched comparisons require the same definition of failure and warning window on both sides. A monitor that intervenes can change the outcome it was meant to predict. Use independent labels for those trials or mark them unknown.

Built with Codex for reviewing robotics experiments.

## Use it in Codex

After reviewing the files, copy the [skill folder](robot-run-triage/SKILL.md) into a new local directory. These commands start from the cloned repository and leave an existing installation untouched.

```sh
destination="${CODEX_HOME:-$HOME/.codex}/skills/robot-run-triage"
mkdir -p "$(dirname "$destination")"
mkdir "$destination" && cp -R robot-run-triage/. "$destination/"
```

Open a new Codex session in the repository and try this prompt.

> Use $robot-run-triage on examples/orchard.csv. Compare baseline A to candidate B. A failure is an unsuccessful pick. Alarms are timely warnings from a shadow monitor. Explain the largest change and name three runs to inspect.

For your own data, follow the [six-column input contract](robot-run-triage/references/input.md). Use one row per trial. Blank or unknown values are preserved as unknowns. Keep real logs outside the repository. The command-line helper reads one local file and writes to standard output. Review your tool's data controls before sharing any logs with an AI tool.
