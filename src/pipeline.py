"""Run archived releases, live hospital imports and synthetic pipeline checks."""

import argparse
import json
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from dotenv import load_dotenv

import target
from ingestion import sources
from warehouse import facility

ROOT = Path(__file__).resolve().parents[1]


def demo_rows():
    rows = []
    for r in target.read(ROOT / "data/fixtures/hospital_demo.csv"):
        rows.append(
            dict(
                year=r["Year"],
                pfi="999999",
                facility_name="Synthetic demo hospital",
                apr_drg_code={"A": "101", "B": "102", "C": "103"}[r["APR DRG Code"]],
                apr_severity_of_illness_code=r["APR Severity of Illness Code"],
                discharges=r["Discharges"],
                mean_cost=r["Mean Cost"],
            )
        )
    return rows


def target_demo(out):
    facts, review = [], []
    for metric, value in dict(
        sales=100000000, cost=70000000, operating=10000000
    ).items():
        period = dict(start="2025-02-02", end="2025-05-03")
        facts.append(
            (
                metric,
                dict(**period, accn="demo", form="10-Q", filed="2025-05-30", val=value),
            )
        )
        review.append(
            dict(
                fiscal_year=2025,
                quarter=1,
                period_start=period["start"],
                period_end=period["end"],
                metric=metric,
                tag=metric,
                fact_start=period["start"],
                fact_end=period["end"],
                accession="demo",
                sign=1,
                reported_component_usd=value,
                reported_quarter_usd=value,
                source_url="synthetic",
                definition="demo",
            )
        )
    (out / "facts.json").write_text(
        json.dumps(
            {"facts": {"us-gaap": {k: {"units": {"USD": [v]}} for k, v in facts}}}
        )
    )
    target.write(out / "review.csv", review)
    target.write(
        out / "adjustments.csv",
        [
            dict(
                fiscal_year=2025,
                quarter=1,
                gross_profit_effect_usd=0,
                available_date="2025-05-30",
                source_url="synthetic",
                reason="fixture",
            )
        ],
    )
    certify_target(out, out / "adjustments.csv", "2025-05-30")


def certify_target(directory, adjustments, cutoff):
    approved = directory / "approved.csv"
    subprocess.run(
        [
            sys.executable,
            str(ROOT / "src/target.py"),
            str(directory / "facts.json"),
            "--review",
            str(directory / "review.csv"),
            "--adjustments",
            str(adjustments),
            "--cutoff",
            cutoff,
            "--out",
            str(approved),
        ],
        check=True,
    )
    subprocess.run(
        [
            sys.executable,
            str(ROOT / "src/warehouse/publish.py"),
            "target",
            str(approved),
        ],
        check=True,
    )


def main():
    load_dotenv(ROOT / ".env")
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("demo")
    sub.add_parser(
        "target-eight", help="Rebuild eight verified quarters from bundled SEC filings"
    )
    sub.add_parser("albany", help="Replay the included official NY snapshot offline")
    hosp = sub.add_parser("hospital")
    hosp.add_argument("--facility", required=True)
    hosp.add_argument("--prior-year", required=True, type=int)
    hosp.add_argument("--inject", action="store_true")
    sec = sub.add_parser("target")
    sec.add_argument("--controls", required=True, type=Path)
    sec.add_argument("--adjustments", required=True, type=Path)
    sec.add_argument("--cutoff", required=True)
    sec.add_argument("--out", required=True, type=Path)
    opts = parser.parse_args()
    if opts.command == "demo":
        with TemporaryDirectory() as tmp:
            target_demo(Path(tmp))
        facility.ingest(demo_rows(), "999999", 2020)
    elif opts.command == "target-eight":
        with TemporaryDirectory() as tmp:
            out = Path(tmp) / "release"
            sources.sec_draft(
                ROOT / "data/controls/quarter_controls.csv",
                "2026-12-09",
                out,
                ROOT / "data/raw/target_sec",
            )
            certify_target(
                out, ROOT / "data/controls/target_adjustments.csv", "2026-12-09"
            )
    elif opts.command == "albany":
        import gzip

        rows = json.loads(
            gzip.decompress(
                (ROOT / "data/raw/albany_memorial_source.json.gz").read_bytes()
            )
        )
        if facility.ingest(rows, "4", 2016) == "held":
            raise SystemExit("Albany release held")
    elif opts.command == "hospital":
        with sources.client() as session:
            version = sources.sparcs_revision(session)
            rows = []
            for year in (opts.prior_year, opts.prior_year + 1):
                rows.extend(sources.sparcs(session, opts.facility, year))
            if sources.sparcs_revision(session) != version:
                raise RuntimeError("SPARCS changed while paging; retry the acquisition")
        from datetime import date

        from ingestion.archive import archive

        archive(
            "ny/sparcs",
            json.dumps(facility.canonical(rows), sort_keys=True).encode(),
            "json",
            date.today().isoformat(),
        )
        if facility.ingest(rows, opts.facility, opts.prior_year, opts.inject) == "held":
            raise SystemExit("Release held. See audit.hospital_exceptions.")
    else:
        sources.sec_draft(opts.controls, opts.cutoff, opts.out)
        certify_target(opts.out, opts.adjustments, opts.cutoff)


if __name__ == "__main__":
    main()
