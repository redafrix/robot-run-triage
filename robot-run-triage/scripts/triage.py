#!/usr/bin/env python3
"""Compare two robot policies without pooling hardware and simulated trials."""

import argparse
import csv
import json
import math
import re
import sys
from collections import defaultdict
from fractions import Fraction

COLUMNS = ("run_id", "policy", "domain", "condition", "outcome", "alarm")
VALUES = {
    "domain": {"sim", "hardware"},
    "outcome": {"fail", "success", "unknown"},
    "alarm": {"yes", "no", "unknown"},
}


def read_trials(stream, policies):
    """Deduplicate identical records. Set aside every version of conflicting IDs."""
    reader = csv.reader(stream, strict=True)
    header = [h.strip() for h in next(reader, [])]
    if sorted(header) != sorted(COLUMNS):
        raise ValueError(f"Expected exactly these columns: {', '.join(COLUMNS)}")
    records = defaultdict(set)
    support = defaultdict(set)
    duplicates = 0
    count = 0
    for row in reader:
        if not row:
            continue
        count += 1
        if len(row) != len(header):
            raise ValueError(f"Line {reader.line_num}: expected six cells")
        trial = dict(zip(header, (value.strip() for value in row)))
        for key in ("run_id", "policy", "condition"):
            if not re.fullmatch(r"[\w][\w .-]{0,119}", trial[key]):
                raise ValueError(f"Line {reader.line_num}: invalid {key}")
        for key, allowed in VALUES.items():
            token = trial[key].lower() or "unknown"
            if token not in allowed:
                raise ValueError(f"Line {reader.line_num}: invalid {key}")
            trial[key] = token
        if trial["policy"] not in policies:
            raise ValueError(f"Line {reader.line_num}: unexpected policy")
        key = (trial["domain"], trial["policy"], trial["run_id"])
        value = (trial["condition"], trial["outcome"], trial["alarm"])
        support[trial["domain"]].add(trial["condition"])
        duplicates += value in records[key]
        records[key].add(value)
    if not records:
        raise ValueError("No trials found")
    if set(policies) != {key[1] for key in records}:
        raise ValueError("The file must contain both named policies")
    conflicts = []
    kept = []
    for key, values in sorted(records.items()):
        domain, policy, run = key
        if len(values) == 1:
            condition, outcome, alarm = next(iter(values))
            kept.append(
                dict(zip(COLUMNS, (run, policy, domain, condition, outcome, alarm)))
            )
        else:
            conflicts.append(
                {
                    "domain": domain,
                    "policy": policy,
                    "run_id": run,
                    "versions": len(values),
                }
            )
    return (
        kept,
        support,
        {
            "rows": count,
            "retained": len(kept),
            "duplicate_rows": duplicates,
            "conflicts": conflicts,
        },
    )


def rate(k, n):
    """Return counts, proportion and Wilson 95% interval, or null if undefined."""
    result = {"events": k, "n": n, "rate": None, "ci95": None}
    if n:
        z = 1.959963984540054
        p = k / n
        center = (k + z * z / 2) / (n + z * z)
        spread = z * math.sqrt(k * (1 - p) + z * z / 4) / (n + z * z)
        result.update(
            rate=p,
            ci95=[
                0.0 if k == 0 else max(0.0, center - spread),
                1.0 if k == n else min(1.0, center + spread),
            ],
        )
    return result


def summarize(rows):
    by_kind = defaultdict(list)
    for row in rows:
        by_kind[row["outcome"], row["alarm"]].append(row["run_id"])
    misses = by_kind["fail", "no"]
    false = by_kind["success", "yes"]
    failures = len(misses) + len(by_kind["fail", "yes"])
    successes = len(false) + len(by_kind["success", "no"])
    failed = failures + len(by_kind["fail", "unknown"])
    known = failed + successes + len(by_kind["success", "unknown"])
    unknown = len(rows) - known
    return {
        "trials": len(rows),
        "failure": rate(failed, known),
        "miss": rate(len(misses), failures),
        "false_alarm": rate(len(false), successes),
        "missing_outcomes": unknown,
        "missing_alarms_on_failures": failed - failures,
        "missing_alarms_on_successes": known - failed - successes,
        "failure_bounds": [failed / len(rows), (failed + unknown) / len(rows)]
        if rows
        else None,
        "replay": {
            "miss": misses,
            "false_alarm": false,
            "unknown_outcome": [r["run_id"] for r in rows if r["outcome"] == "unknown"],
            "unknown_alarm": [r["run_id"] for r in rows if r["alarm"] == "unknown"],
        },
    }


def compare(cells, policies):
    """Average condition rates; preserve exact signs for tied percentages."""
    means, low, high = {}, {}, {}
    for p in policies:
        groups = [cell[p] for cell in cells]
        if not groups or any(not g["failure"]["n"] for g in groups):
            return None

        def avg(value):
            return sum(value(g) for g in groups) / len(groups)

        means[p] = avg(lambda g: Fraction(g["failure"]["events"], g["failure"]["n"]))
        low[p] = avg(lambda g: Fraction(g["failure"]["events"], g["trials"]))
        high[p] = avg(
            lambda g: Fraction(
                g["failure"]["events"] + g["missing_outcomes"], g["trials"]
            )
        )
    a, b = policies
    return {
        "rates": {p: float(r) for p, r in means.items()},
        "delta_pp": float(100 * (means[b] - means[a])),
        "missing_delta_bounds_pp": [
            float(100 * (low[b] - high[a])),
            float(100 * (high[b] - low[a])),
        ],
    }


def reverses(before, after):
    if before is None or after is None:
        return None
    return before["delta_pp"] * after["delta_pp"] < 0


def analyze(stream, baseline, candidate):
    if baseline == candidate:
        raise ValueError("Choose two distinct policies")
    policies = [baseline, candidate]
    rows, support, audit = read_trials(stream, policies)
    domains = {}
    for domain in ("hardware", "sim"):
        domain_rows = [r for r in rows if r["domain"] == domain]
        if domain not in support:
            continue
        totals = {
            p: summarize([r for r in domain_rows if r["policy"] == p]) for p in policies
        }
        grouped = defaultdict(list)
        for r in domain_rows:
            grouped[r["condition"], r["policy"]].append(r)
        conditions = {
            c: {p: summarize(grouped[c, p]) for p in policies}
            for c in sorted(support[domain])
        }
        shared = [
            c
            for c, cell in conditions.items()
            if all(cell[p]["failure"]["n"] for p in policies)
        ]
        observed = compare([totals], policies)
        balanced = compare([conditions[c] for c in shared], policies)
        shared_set = set(shared)
        subset = {
            p: summarize(
                [
                    r
                    for r in domain_rows
                    if r["condition"] in shared_set and r["policy"] == p
                ]
            )
            for p in policies
        }
        shared_observed = compare([subset], policies)
        domains[domain] = {
            "totals": totals,
            "conditions": conditions,
            "shared": shared,
            "excluded_conditions": sorted(set(conditions) - set(shared)),
            "observed": observed,
            "equal_weight": balanced,
            "shared_observed": shared_observed,
            "reversal": reverses(observed, balanced),
            "coverage_reversal": reverses(observed, shared_observed),
            "mix_reversal": reverses(shared_observed, balanced),
        }
    return {
        "baseline": baseline,
        "candidate": candidate,
        "audit": audit,
        "domains": domains,
    }


def pct(value):
    return f"{100 * value:.1f}%"


def interval(bounds):
    return "–".join(pct(x) for x in bounds)


def display(r, confidence=False):
    if not r["n"]:
        return "—"
    text = f"{r['events']}/{r['n']} ({pct(r['rate'])})"
    if confidence:
        text += " [" + interval(r["ci95"]) + "]"
    return text


def markdown(data):
    a, b = data["baseline"], data["candidate"]
    audit = data["audit"]
    yield f"# Robot run triage · `{a}` → `{b}`"
    yield ""

    def count(n, label):
        return f"{n} {label}" + ("" if n == 1 else "s")

    yield " · ".join(
        [
            count(audit["rows"], "row"),
            count(audit["retained"], "retained trial"),
            count(audit["duplicate_rows"], "duplicate row"),
            count(len(audit["conflicts"]), "conflicting ID"),
        ]
    )
    if not audit["retained"]:
        yield ""
        yield "**No usable trials.** Reconcile conflicting records before comparing policies."
    if audit["conflicts"]:
        yield ""
    for conflict in audit["conflicts"]:
        yield f"- Quarantined {conflict['domain']} `{conflict['policy']}` / `{conflict['run_id']}`"
    for name, d in data["domains"].items():
        yield ""
        yield "## Hardware" if name == "hardware" else "## Simulation"
        yield ""
        for key, label in [
            ("observed", "Observed mix"),
            ("shared_observed", "Shared scenes, observed mix"),
            ("equal_weight", "Shared scenes, equal weight"),
        ]:
            if key == "shared_observed" and not d["excluded_conditions"]:
                continue
            result = d[key]
            if result is None:
                yield f"- {label} · unavailable"
            else:
                r = result["rates"]
                lo, hi = result["missing_delta_bounds_pp"]
                extra = (
                    f" · with missing outcomes **{lo:+.1f} to {hi:+.1f} pp**"
                    if lo != hi
                    else ""
                )
                yield f"- {label} · {pct(r[a])} → {pct(r[b])} (**{result['delta_pp']:+.1f} pp**){extra}"
        if d["coverage_reversal"]:
            yield "- **Direction reverses when coverage changes.** Restricting the comparison to shared scenes changes the sign."
        if d["mix_reversal"]:
            yield "- **Direction reverses with scene weights.** The same set of scenes gives the opposite sign under equal weights."
        if d["reversal"] and not (d["mix_reversal"] or d["coverage_reversal"]):
            yield "- **Direction reverses.** The observed rates tie on shared scenes before weighting."
        if d["equal_weight"] is None:
            yield "- **No matched comparison.** No scene has labeled trials for both policies."
        if d["excluded_conditions"]:
            yield "- Scenes outside the comparison · " + ", ".join(
                f"`{c}`" for c in d["excluded_conditions"]
            )
        yield ""
        yield "| Scene | Policy | Failures [95% CI] | Misses | False alarms | Unknown outcome | Unknown alarm (fail / success) |"
        yield "|---|---|---|---|---|---:|---:|"
        for condition, cell in [(None, d["totals"]), *d["conditions"].items()]:
            scene = "**All trials**" if condition is None else f"`{condition}`"
            for p in (a, b):
                row = cell[p]
                yield (
                    f"| {scene} | `{p}` | {display(row['failure'], True)} | {display(row['miss'])} | "
                    f"{display(row['false_alarm'])} | {row['missing_outcomes']} | "
                    f"{row['missing_alarms_on_failures']} / {row['missing_alarms_on_successes']} |"
                )
        yield ""
        for p in (a, b):
            t = d["totals"][p]
            if t["missing_outcomes"]:
                yield f"- `{p}` failure range if unknown outcomes resolve either way · {interval(t['failure_bounds'])}"
            for reason, ids in t["replay"].items():
                if ids:
                    examples = ", ".join(f"`{i}`" for i in ids[:4])
                    suffix = f" and {len(ids) - 4} more" if len(ids) > 4 else ""
                    label = reason.replace("_", " ")
                    if len(ids) > 1:
                        label += "es" if reason == "miss" else "s"
                    yield f"- `{p}` {label} · {examples}{suffix}"
    yield ""
    yield (
        "Failures use labeled trials. Misses use failures with known alarms. False alarms use "
        "successes with known alarms. A dash means no denominator. Intervals assume independent "
        "trials (Wilson 95%). Changes use candidate minus baseline, in percentage points (pp). "
        "Equal weights describe a hypothetical mix of shared scenes. Missing-outcome bounds vary "
        "unknown labels from all successes to all failures within the included trials."
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv_file", help="UTF-8 trial CSV")
    parser.add_argument("--baseline", required=True, help="reference policy label")
    parser.add_argument("--candidate", required=True, help="new policy label")
    parser.add_argument(
        "--json", action="store_true", help="include all replay IDs as JSON"
    )
    args = parser.parse_args()
    try:
        with open(args.csv_file, encoding="utf-8-sig", newline="") as stream:
            data = analyze(stream, args.baseline, args.candidate)
    except (OSError, ValueError, csv.Error) as exc:
        parser.error(str(exc))
    if args.json:
        json.dump(data, sys.stdout, indent=2, ensure_ascii=False, allow_nan=False)
        print()
    else:
        print("\n".join(markdown(data)))


if __name__ == "__main__":
    main()
