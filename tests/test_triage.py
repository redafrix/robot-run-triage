"""Behavioral checks using only synthetic trials."""

import io
import json
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "robot-run-triage"))
from scripts import triage  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "examples" / "orchard.csv"
HEADER = "run_id,policy,domain,condition,outcome,alarm\n"


def analyze(*rows, a="A", b="B"):
    return triage.analyze(io.StringIO(HEADER + "\n".join(rows)), a, b)


class ExampleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with SAMPLE.open() as f:
            cls.data = triage.analyze(f, "A", "B")

    def test_change_in_mix(self):
        sim = self.data["domains"]["sim"]
        self.assertEqual(sim["observed"]["delta_pp"], -14)
        self.assertEqual(sim["equal_weight"]["delta_pp"], 10)
        self.assertTrue(sim["reversal"])
        for c in sim["conditions"].values():
            self.assertAlmostEqual(
                c["B"]["failure"]["rate"] - c["A"]["failure"]["rate"], 0.1
            )

    def test_missing_labels_never_become_clean_trials(self):
        hw = self.data["domains"]["hardware"]
        b = hw["totals"]["B"]
        self.assertEqual(b["failure"]["n"], 7)
        self.assertEqual(b["failure_bounds"], [1 / 9, 3 / 9])
        self.assertEqual(b["false_alarm"]["n"], 5)
        self.assertEqual(b["replay"]["unknown_alarm"], ["B-h05"])
        self.assertEqual(b["replay"]["miss"], ["B-h01"])
        self.assertEqual(hw["excluded_conditions"], ["fog", "rain"])
        self.assertEqual(hw["equal_weight"]["delta_pp"], 0)
        self.assertEqual(hw["totals"]["A"]["missing_alarms_on_failures"], 1)

    def test_duplicate_exports_and_conflicting_labels(self):
        audit = self.data["audit"]
        self.assertEqual(
            (audit["rows"], audit["retained"], audit["duplicate_rows"]), (122, 118, 2)
        )
        self.assertEqual(
            audit["conflicts"],
            [dict(domain="hardware", policy="B", run_id="B-h10", versions=2)],
        )

    def test_shuffle_invariance_and_policy_reversal(self):
        rows = SAMPLE.read_text().splitlines()[1:]
        random.Random(717).shuffle(rows)
        self.assertEqual(self.data, analyze(*rows))
        flipped = analyze(*rows, a="B", b="A")
        for key, d in self.data["domains"].items():
            for kind in ("observed", "equal_weight"):
                self.assertEqual(
                    -d[kind]["delta_pp"], flipped["domains"][key][kind]["delta_pp"]
                )

    def test_standalone_cli_json(self):
        proc = subprocess.run(
            [
                sys.executable,
                "-B",
                str(ROOT / "robot-run-triage" / "scripts" / "triage.py"),
                str(SAMPLE),
                "--baseline",
                "A",
                "--candidate",
                "B",
                "--json",
            ],
            capture_output=True,
            check=True,
            text=True,
            cwd=ROOT / "tests",
        )
        self.assertEqual(self.data, json.loads(proc.stdout))

    def test_snapshot(self):
        published = ROOT / "examples" / "report.md"
        self.assertEqual(
            published.read_text(encoding="utf-8"),
            "\n".join(triage.markdown(self.data)) + "\n",
        )


class UnseenCases(unittest.TestCase):
    def test_duplicate_trial_id_across_domains(self):
        data = analyze(
            "r,A,sim,left,fail,no",
            "r,B,sim,left,success,no",
            "r,A,hardware,left,success,no",
            "r,B,hardware,left,fail,no",
        )
        self.assertEqual(data["audit"]["retained"], 4)
        self.assertEqual(data["domains"]["hardware"]["observed"]["delta_pp"], 100)
        self.assertEqual(data["domains"]["sim"]["observed"]["delta_pp"], -100)

    def test_disjoint_conditions(self):
        d = analyze("r,A,sim,light,fail,no", "s,B,sim,dark,success,yes")["domains"][
            "sim"
        ]
        self.assertIsNone(d["equal_weight"])
        self.assertIsNone(d["reversal"])
        self.assertEqual(d["excluded_conditions"], ["dark", "light"])

    def test_disjoint_domains(self):
        data = analyze("r,A,sim,light,fail,no", "s,B,hardware,light,success,yes")
        for domain in data["domains"].values():
            self.assertIsNone(domain["observed"])
            self.assertIsNone(domain["equal_weight"])

    def test_entirely_missing_outcomes(self):
        d = analyze("a,A,sim,light,,no", "b,B,sim,light,unknown,yes")["domains"]["sim"]
        self.assertIsNone(d["observed"])
        for total in d["totals"].values():
            self.assertEqual(total["failure_bounds"], [0, 1])
            for metric in ("miss", "false_alarm", "failure"):
                self.assertIsNone(total[metric]["rate"])
                self.assertIsNone(total[metric]["ci95"])

    def test_conflicts_cannot_hide_hardware(self):
        data = analyze(
            "a,A,hardware,l,fail,no",
            "a,A,hardware,l,success,no",
            "b,B,hardware,l,fail,yes",
            "b,B,hardware,l,success,no",
            "x,A,sim,l,fail,no",
            "y,B,sim,l,success,no",
        )
        self.assertIn("hardware", data["domains"])
        self.assertIsNone(data["domains"]["hardware"]["observed"])
        self.assertEqual(data["domains"]["hardware"]["excluded_conditions"], ["l"])

    def test_coverage_can_reverse_an_estimate_on_its_own(self):
        d = analyze(
            "1,A,sim,shared,success,no",
            "2,A,sim,shared,success,no",
            "3,A,sim,onlyA,fail,yes",
            "4,A,sim,onlyA,fail,yes",
            "5,A,sim,onlyA,fail,yes",
            "1,B,sim,shared,fail,yes",
            "2,B,sim,shared,success,no",
        )["domains"]["sim"]
        self.assertTrue(d["reversal"])
        self.assertEqual(d["shared_observed"]["delta_pp"], 50)
        self.assertTrue(d["coverage_reversal"])
        self.assertFalse(d["mix_reversal"])

    def test_from_missing_labels_to_policy_uncertainty(self):
        d = analyze(
            "1,A,sim,fixture,fail,no",
            "2,A,sim,fixture,success,no",
            "3,B,sim,fixture,success,no",
            "4,B,sim,fixture,,",
            "5,B,sim,fixture,unknown,no",
        )["domains"]["sim"]
        lower, upper = d["equal_weight"]["missing_delta_bounds_pp"]
        self.assertAlmostEqual(lower, -50)
        self.assertAlmostEqual(upper, 100 / 6)

    def test_coincident_rational_means_do_not_reverse(self):
        rows = []
        for p in ("A", "B"):
            for i, (failures, runs) in enumerate(
                [(1, 10), (2, 10), (3, 10)] if p == "A" else [(3, 10), (2, 10), (1, 10)]
            ):
                for j in range(runs):
                    rows.append(
                        f"{i}-{j},{p},sim,scene{i},{'fail' if j < failures else 'success'},yes"
                    )
        d = analyze(*rows)["domains"]["sim"]
        self.assertEqual(d["equal_weight"]["delta_pp"], 0)
        self.assertFalse(d["reversal"])

    def test_unknown_alerts_keep_the_outcome(self):
        d = analyze(
            "1,A,sim,pick,fail,",
            "2,A,sim,pick,success,unknown",
            "3,B,sim,pick,success,no",
        )["domains"]["sim"]["totals"]["A"]
        self.assertEqual(d["failure"]["rate"], 0.5)
        self.assertIsNone(d["miss"]["rate"])
        self.assertIsNone(d["false_alarm"]["rate"])

    def test_duplicated_conflict_has_one_key(self):
        data = analyze(
            "1,A,sim,l,fail,no",
            "1,A,sim,l,success,no",
            "1,A,sim,l,fail,no",
            "2,B,sim,l,success,no",
        )
        self.assertEqual(data["audit"]["retained"], 1)
        self.assertEqual(data["audit"]["duplicate_rows"], 1)
        self.assertEqual(len(data["audit"]["conflicts"]), 1)
        self.assertIsNone(data["domains"]["sim"]["observed"])

    def test_score_interval_extremes(self):
        for n in (1, 2, 9, 10, 29, 100, 999, 9999, 10000000):
            self.assertEqual(triage.rate(0, n)["ci95"][0], 0)
            self.assertEqual(triage.rate(n, n)["ci95"][1], 1)
        self.assertAlmostEqual(triage.rate(5, 10)["ci95"][0], 0.236593, places=5)

    def test_every_combination(self):
        # Nine possible outcome/alarm pairs, once each.
        data = analyze(
            *[
                f"{i}-{j},{p},sim,s,{o},{a}"
                for p in ("A", "B")
                for i, o in enumerate(["success", "fail", ""])
                for j, a in enumerate(["yes", "no", ""])
            ]
        )
        for t in data["domains"]["sim"]["totals"].values():
            self.assertEqual(t["trials"], 9)
            self.assertEqual(t["missing_outcomes"], 3)
            for key, n in [("failure", 6), ("miss", 2), ("false_alarm", 2)]:
                self.assertEqual(t[key]["n"], n)
                self.assertEqual(t[key]["rate"], 0.5)

    def test_when_all_trials_conflict(self):
        data = analyze(
            "r,A,hardware,s,success,no",
            "r,A,hardware,s,fail,no",
            "s,B,hardware,s,success,no",
            "s,B,hardware,s,fail,no",
        )
        self.assertEqual(data["audit"]["retained"], 0)
        self.assertEqual(len(data["audit"]["conflicts"]), 2)
        self.assertIsNone(data["domains"]["hardware"]["equal_weight"])
        self.assertIsNone(data["domains"]["hardware"]["observed"])
        self.assertIn("No usable trials", "\n".join(triage.markdown(data)))

    def test_export_bom_and_windows_lines(self):
        raw = HEADER + "a,A,sim,s,fail,yes\nb,B,sim,s,success,no\n"
        with tempfile.TemporaryDirectory() as work:
            source = Path(work) / "rover export.csv"
            source.write_bytes(raw.replace("\n", "\r\n").encode("utf-8-sig"))
            proc = subprocess.run(
                [
                    sys.executable,
                    "-B",
                    str(ROOT / "robot-run-triage" / "scripts" / "triage.py"),
                    str(source),
                    "--baseline",
                    "A",
                    "--candidate",
                    "B",
                    "--json",
                ],
                capture_output=True,
                check=True,
                text=True,
                cwd=work,
            )
            self.assertEqual(
                json.loads(proc.stdout), triage.analyze(io.StringIO(raw), "A", "B")
            )

    def test_strict_row_validation(self):
        for row in (
            "1,A,sim,pick,pass,no",
            "1,A,sim,pick,fail,n",
            "1,C,sim,pick,fail,no",
            "1,A,lab,pick,fail,no",
            ",A,sim,pick,fail,no",
            "1,A,sim,pick,fail",
            "1,A,sim,<br>,fail,yes",
            "1,A,sim,pick,fail,no,extra",
        ):
            with self.subTest(row=row), self.assertRaises(ValueError):
                analyze("9,A,sim,scene,fail,yes", "8,B,sim,scene,fail,yes", row)

    def test_strict_dataset_validation(self):
        for raw in (
            "",
            HEADER,
            HEADER.replace("alarm", "policy")
            + "1,A,sim,s,fail,no\n2,B,sim,s,success,no",
            HEADER + "1,A,sim,s,success,no",
        ):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                triage.analyze(io.StringIO(raw), "A", "B")
        with self.assertRaises(ValueError):
            analyze("x,A,sim,s,success,no", "x,B,sim,s,fail,no", b="A")

    def test_normalize_export(self):
        data = triage.analyze(
            io.StringIO(
                " alarm,policy,  domain,condition, outcome,run_id\n YES,A, SIM, blue cup , Fail ,001\nno,B,sim,blue cup,Success,001\n"
            ),
            "A",
            "B",
        )
        self.assertEqual(data["domains"]["sim"]["shared"], ["blue cup"])
        self.assertEqual(data["domains"]["sim"]["observed"]["delta_pp"], -100)


if __name__ == "__main__":
    unittest.main()
