import unittest
from decimal import Decimal as D
from pathlib import Path
from tempfile import TemporaryDirectory

from hospital import bridge, load, run
from target import reconcile


def sample():
    rows = []
    facts = []
    for m, v in [("sales", 100000000), ("cost", 70000000), ("operating", 10000000)]:
        rows.append(
            dict(
                fiscal_year="2025",
                quarter="1",
                period_start="2025-02-02",
                period_end="2025-05-03",
                metric=m,
                tag=m,
                fact_start="2025-02-02",
                fact_end="2025-05-03",
                accession="test",
                sign="1",
                reported_component_usd=str(v),
                reported_quarter_usd=str(v),
                source_url="synthetic",
                definition="test",
            )
        )
        facts.append(
            dict(
                tag=m,
                start="2025-02-02",
                end="2025-05-03",
                accession="test",
                filed="2025-05-30",
                value=v,
            )
        )
    adj = {
        (2025, 1): dict(
            gross_profit_effect_usd="0",
            available_date="2025-05-30",
            source_url="synthetic",
            reason="reviewed zero",
        )
    }
    return rows, facts, adj


class TargetTests(unittest.TestCase):
    def test_valid(self):
        rows, facts, adj = sample()
        self.assertEqual(
            reconcile(rows, facts, adj, "2025-05-30")[0]["sales_usd"], 100000000
        )

    def test_controls(self):
        for failure in ("cutoff", "adjustment", "discrepancy", "nonfinite"):
            with self.subTest(failure=failure):
                rows, facts, adj = sample()
                cutoff = "2025-05-30"
                if failure == "cutoff":
                    cutoff = "2025-05-29"
                if failure == "adjustment":
                    adj.clear()
                if failure == "discrepancy":
                    rows[0]["reported_quarter_usd"] = "105000000"
                if failure == "nonfinite":
                    adj[(2025, 1)]["gross_profit_effect_usd"] = "NaN"
                with self.assertRaises(ValueError):
                    reconcile(rows, facts, adj, cutoff)

    def test_refund_bridge(self):
        prior = (D(25270) - 18137) / 25270
        current = (D(27067) - 18808) / 27067
        refund = D(301) / 27067
        self.assertEqual(
            [
                round(v * 10000)
                for v in (current - prior, refund, current - refund - prior)
            ],
            [229, 111, 117],
        )


class HospitalTests(unittest.TestCase):
    source = Path(__file__).resolve().parents[1] / "data/fixtures/hospital_demo.csv"

    def test_bridge(self):
        rows = bridge(*load(self.source, "DEMO", 2020))
        for field, expected in (
            ("prior_cost", 147500),
            ("current_cost", 198000),
            ("unit_cost", 13000),
            ("entering_exiting", 7500),
            ("change", 50500),
        ):
            self.assertEqual(sum(r[field] for r in rows), expected)
        self.assertEqual(round(sum(r["volume"] for r in rows), 2), D("11666.67"))
        self.assertEqual(round(sum(r["mix"] for r in rows), 2), D("18333.33"))

    def test_duplicate(self):
        with TemporaryDirectory() as temp:
            path = Path(temp) / "bad.csv"
            path.write_text(
                self.source.read_text() + self.source.read_text().splitlines()[1] + "\n"
            )
            with self.assertRaises(ValueError):
                load(path, "DEMO", 2020)

    def test_missing_period(self):
        with self.assertRaises(ValueError):
            load(self.source, "DEMO", 2019)

    def test_repeat(self):
        with TemporaryDirectory() as temp:
            out = Path(temp) / "release"
            run(self.source, "DEMO", 2020, out)
            with self.assertRaises(FileExistsError):
                run(self.source, "DEMO", 2020, out)
            self.assertTrue((out / "run.json").exists())
