import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock

import psycopg

import facility
import pipeline
import sources
from sec_state import companyfacts


class AdapterTests(unittest.TestCase):
    def test_fiscal_dates_and_53_weeks(self):
        self.assertEqual(sources.fiscal_window(2024, 4), ("2024-11-03", "2025-02-01"))
        self.assertEqual(sources.fiscal_window(2023, 4), ("2023-10-29", "2024-02-03"))

    def test_pagination(self):
        session = MagicMock()
        calls = []

        def get(url, params, **kwargs):
            calls.append(dict(params))
            out = MagicMock()
            out.json.return_value = [{"pfi": "1450"}] if params["$offset"] == 0 else []
            return out

        session.get.side_effect = get
        self.assertEqual(sources.sparcs(session, "1450", 2020, 1), [{"pfi": "1450"}])
        self.assertEqual(calls[0]["$where"], "pfi=1450 AND year=2020")
        self.assertEqual(calls[1]["$offset"], 1)

    def test_restated_and_implied_q4(self):
        common = dict(start="2024-02-04", form="10-Q")
        data = [
            dict(common, end="2024-11-02", val=75, accn="a", filed="2024-11-28"),
            dict(common, end="2025-02-01", val=106, accn="b", filed="2025-03-01"),
            dict(common, end="2025-02-01", val=107, accn="c", filed="2025-04-01"),
        ]
        body = {"facts": {"us-gaap": {"Revenues": {"units": {"USD": data}}}}}
        with tempfile.TemporaryDirectory() as directory:
            get = MagicMock(return_value=json.dumps(body).encode())
            for cutoff, accs, expected in [
                ("2025-03-31", "ab", 31),
                ("2025-04-02", "abc", 32),
                ("2025-04-02", "abc", 32),
            ]:
                filtered = companyfacts(
                    Path(directory), accs, cutoff, get, ["Revenues"]
                )
                parts = sources.select_components(
                    filtered, "sales", "2024-11-03", "2025-02-01", cutoff, accs, 4
                )
                self.assertEqual(sum(s * x["val"] for s, x in parts), expected)
            self.assertEqual(get.call_count, 2)

    def test_inline_control(self):
        doc = b"""<html xmlns:ix="urn:i"><context id="c"><startDate>2024-02-04</startDate><endDate>2025-02-01</endDate></context>
        <unit id="u"><measure>iso4217:USD</measure></unit><table><tr><td>
        <ix:nonFraction name="us-gaap:Revenues" contextRef="c" unitRef="u" scale="6">1,234</ix:nonFraction>
        </td></tr></table></html>"""
        self.assertEqual(
            sources.filing_controls(doc)[("Revenues", "2024-02-04", "2025-02-01")],
            {1234000000},
        )

    def test_quarantine_duplicates_and_suppression(self):
        rows = pipeline.demo_rows()
        rows[1]["mean_cost"] = "*"
        rows.append(rows[0])
        good, bad = facility.classify(rows, "999999", 2020)
        self.assertEqual((len(good), len(bad)), (4, 3))


@unittest.skipUnless(
    os.getenv("PORTFOLIO_DB_TEST") == "1", "requires disposable Postgres database"
)
class WarehouseTests(unittest.TestCase):
    def test_replay_hold_rollback_and_scope(self):
        rows = pipeline.demo_rows()
        identifier = "900001"
        for row in rows:
            row["pfi"] = identifier
        with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True) as conn:

            def current():
                return conn.execute(
                    "select sum(change),sum(coverage),count(*),min(batch_id) from published.hospital_bridge where facility=%s",
                    (identifier,),
                ).fetchone()

            facility.ingest(rows, identifier, 2020)
            original = current()
            self.assertEqual(original[:3], (50500, 7500, 4))
            self.assertEqual(
                facility.ingest(list(reversed(rows)), identifier, 2020), "replay"
            )
            changed = [dict(r) for r in rows]
            changed[-1]["mean_cost"] = "1600"
            with self.assertRaises(RuntimeError):
                facility.ingest(changed, identifier, 2020, inject=True)
            self.assertEqual(current(), original)
            changed[-1]["mean_cost"] = "*"
            self.assertEqual(facility.ingest(changed, identifier, 2020), "held")
            self.assertEqual(current(), original)
            self.assertTrue(
                conn.execute(
                    "select exists(select from audit.hospital_exceptions where raw_payload->>'mean_cost'='*')"
                ).fetchone()[0]
            )
            changed[-1]["mean_cost"] = "1600"
            facility.ingest(changed, identifier, 2020)
            self.assertEqual(current()[0], 51500)

    def test_target_rollback(self):
        import subprocess
        import sys
        import target

        with (
            tempfile.TemporaryDirectory() as tmp,
            psycopg.connect(os.environ["DATABASE_URL"], autocommit=True) as conn,
        ):
            path = Path(tmp)
            pipeline.target_demo(path)
            before = conn.execute(
                "select release_id,sales_usd from published.target_metrics order by seq"
            ).fetchall()
            rows = target.read(path / "approved.csv")
            rows[0]["sales_usd"] = "101000000"
            target.write(path / "changed.csv", rows)
            import hashlib

            manifest = json.loads((path / "approved.csv.approval.json").read_text())
            manifest["approved_csv_sha256"] = hashlib.sha256(
                (path / "changed.csv").read_bytes()
            ).hexdigest()
            (path / "changed.csv.approval.json").write_text(json.dumps(manifest))
            result = subprocess.run(
                [
                    sys.executable,
                    str(pipeline.ROOT / "src/publish.py"),
                    "target",
                    str(path / "changed.csv"),
                    "--inject",
                ],
                capture_output=True,
                text=True,
            )
            self.assertIn("Synthetic failure", result.stderr)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(
                before,
                conn.execute(
                    "select release_id,sales_usd from published.target_metrics order by seq"
                ).fetchall(),
            )
