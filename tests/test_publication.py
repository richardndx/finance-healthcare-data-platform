"""Check replay, quarantine and rollback against disposable PostgreSQL."""

import json
import os
import tempfile
import unittest
from pathlib import Path

import psycopg

import pipeline
from warehouse import facility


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
                    str(pipeline.ROOT / "src/warehouse/publish.py"),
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
