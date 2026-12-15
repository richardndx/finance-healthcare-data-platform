"""Compare estimated inpatient cost for one facility across adjacent years."""

import argparse
import csv
import hashlib
import json
from decimal import Decimal as D
from pathlib import Path
from tempfile import TemporaryDirectory

FIELDS = [
    "Year",
    "Facility Id",
    "APR DRG Code",
    "APR Severity of Illness Code",
    "Discharges",
    "Mean Cost",
]


def load(path, facility, year):
    periods = [{}, {}]
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        missing = set(FIELDS) - set(reader.fieldnames or [])
        if missing:
            raise ValueError(f"Missing source columns: {sorted(missing)}")
        for row in reader:
            if row["Facility Id"].strip() != facility or row["Year"].strip() not in (
                str(year),
                str(year + 1),
            ):
                continue
            groups = periods[int(row["Year"]) - year]
            key = tuple(row[field].strip() for field in FIELDS[2:4])
            count = int(row["Discharges"].replace(",", ""))
            rate = D(row["Mean Cost"].replace(",", "").replace("$", ""))
            if (
                key in groups
                or not all(key)
                or count <= 0
                or not rate.is_finite()
                or rate < 0
            ):
                raise ValueError(f"Invalid or duplicate group: {key}")
            groups[key] = count, rate
    if not all(periods):
        raise ValueError("Need data for both years at the selected facility")
    return periods


def bridge(prior, current):
    shared = prior.keys() & current.keys()
    if not shared:
        raise ValueError("No comparable groups")
    n0 = sum(prior[k][0] for k in shared)
    n1 = sum(current[k][0] for k in shared)
    rows = []
    for drg, severity in sorted(prior.keys() | current.keys()):
        key = drg, severity
        a, p = prior.get(key, (0, D(0)))
        b, q = current.get(key, (0, D(0)))
        status = "matched" if key in shared else ("entering" if b else "exiting")
        volume = D(n1 - n0) * a * p / n0 if key in shared else D(0)
        mix = (b - a) * p - volume if key in shared else D(0)
        unit = b * (q - p) if key in shared else D(0)
        delta = b * q - a * p
        scope = delta if key not in shared else D(0)
        if abs(delta - (volume + mix + unit + scope)) > D(".000001"):
            raise ValueError("Bridge did not reconcile")
        rows.append(
            dict(
                drg=drg,
                severity=severity,
                status=status,
                prior_cases=a,
                current_cases=b,
                prior_cost=a * p,
                current_cost=b * q,
                volume=volume,
                mix=mix,
                unit_cost=unit,
                entering_exiting=scope,
                change=delta,
            )
        )
    return rows


def run(path, facility, year, out):
    rows = bridge(*load(path, facility, year))
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.exists():
        raise FileExistsError("Choose a new run directory")
    with TemporaryDirectory(dir=out.parent) as tmp:
        staging = Path(tmp) / "results"
        staging.mkdir()
        with (staging / "bridge.csv").open("w", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=rows[0].keys())
            writer.writeheader()
            writer.writerows(rows)
        digest = hashlib.sha256()
        with path.open("rb") as handle:
            for block in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(block)
        info = dict(
            facility=facility,
            prior_year=year,
            current_year=year + 1,
            source=path.name,
            sha256=digest.hexdigest(),
            groups=len(rows),
        )
        (staging / "run.json").write_text(json.dumps(info, indent=2))
        staging.rename(out)
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path)
    parser.add_argument("--facility", required=True)
    parser.add_argument("--prior-year", type=int, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    result = run(args.csv, args.facility, args.prior_year, args.out)
    print(
        f"{len(result)} groups. Estimated cost change: {sum(r['change'] for r in result):,.2f}"
    )
