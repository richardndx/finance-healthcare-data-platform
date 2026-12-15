import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock

import pipeline
from ingestion import sources
from ingestion.sec_state import companyfacts
from warehouse import facility


class SourceTests(unittest.TestCase):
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
                index = sources.index_facts(filtered, cutoff, accs)
                parts = sources.select_components(
                    index, "sales", "2024-11-03", "2025-02-01", 4
                )
                self.assertEqual(sum(s * x["val"] for s, x in parts), expected)
            self.assertEqual(get.call_count, 2)

    def test_fact_index_filters_and_preserves_conflicts(self):
        start, end = "2025-02-02", "2025-05-03"
        base = dict(start=start, end=end, accn="a", filed="2025-05-20", val=50)
        rows = [
            base,
            dict(base, accn="excluded", val=75),
            dict(base, filed="2025-06-01", val=80),
        ]
        payload = {"facts": {"us-gaap": {"Revenues": {"units": {"USD": rows}}}}}
        index = sources.index_facts(payload, "2025-05-31", {"a"})
        parts = sources.select_components(index, "sales", start, end, 1)
        self.assertEqual(parts[0][1]["val"], 50)
        rows.append(dict(base, val=51))
        index = sources.index_facts(payload, "2025-05-31", {"a"})
        with self.assertRaisesRegex(ValueError, "Conflicting sales"):
            sources.select_components(index, "sales", start, end, 1)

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
