"""Select SEC facts only with an independently reviewed mapping, then calculate margins."""

import argparse
import csv
import hashlib
import json
from datetime import date, timedelta
from decimal import Decimal as D
from pathlib import Path

FIELDS = [
    "fiscal_year",
    "quarter",
    "period_start",
    "period_end",
    "metric",
    "tag",
    "fact_start",
    "fact_end",
    "accession",
    "sign",
    "reported_component_usd",
    "reported_quarter_usd",
    "source_url",
    "definition",
]


def candidates(payload):
    for tag, fact in payload["facts"]["us-gaap"].items():
        for x in fact.get("units", {}).get("USD", []):
            if (
                x.get("start")
                and x.get("filed")
                and x.get("form") in {"10-K", "10-Q", "10-K/A", "10-Q/A"}
            ):
                yield dict(
                    tag=tag,
                    start=x["start"],
                    end=x["end"],
                    accession=x["accn"],
                    filed=x["filed"],
                    value=x["val"],
                )


def finite(value):
    v = D(str(value))
    if not v.is_finite():
        raise ValueError("Nonfinite financial value")
    return v


def reconcile(rows, facts, adjustments, cutoff):
    date.fromisoformat(cutoff)
    if not rows:
        raise ValueError("Review mapping is empty")
    groups = {}
    lookup = {}
    for f in facts:
        if f["filed"] <= cutoff:
            lookup.setdefault(
                (f["tag"], f["start"], f["end"], f["accession"]), set()
            ).add(finite(f["value"]))
    for r in rows:
        if not all(r.get(k) for k in FIELDS):
            raise ValueError("Blank required review field")
        key = (int(r["fiscal_year"]), int(r["quarter"]))
        groups.setdefault(key, []).append(r)
    out = []
    for (year, q), g in sorted(groups.items()):
        if q not in (1, 2, 3, 4):
            raise ValueError("Invalid quarter")

        def unique(col, rs=g):
            v = {r[col] for r in rs}
            if len(v) != 1:
                raise ValueError("Conflicting " + col)
            return v.pop()

        start, end, definition = map(
            unique, ["period_start", "period_end", "definition"]
        )
        if date.fromisoformat(end) > date.fromisoformat(cutoff):
            raise ValueError("Quarter ends after cutoff")
        if not 83 <= (date.fromisoformat(end) - date.fromisoformat(start)).days <= 100:
            raise ValueError("Not standalone quarter")
        if set(r["metric"] for r in g) != {"sales", "cost", "operating"}:
            raise ValueError("Missing/extra metric")
        result = {}
        for metric in ("sales", "cost", "operating"):
            m = [r for r in g if r["metric"] == metric]
            if len(m) == 1:
                r = m[0]
                if (r["sign"], r["fact_start"], r["fact_end"]) != ("1", start, end):
                    raise ValueError("Quarter dates/sign")
            elif len(m) == 2 and q == 4 and {r["sign"] for r in m} == {"1", "-1"}:
                a = next(r for r in m if r["sign"] == "1")
                b = next(r for r in m if r["sign"] == "-1")
                if not (
                    a["tag"] == b["tag"]
                    and a["fact_start"] == b["fact_start"]
                    and a["fact_end"] == end
                    and date.fromisoformat(b["fact_end"]) + timedelta(days=1)
                    == date.fromisoformat(start)
                ):
                    raise ValueError("Q4 subtraction mismatch")
            else:
                raise ValueError("Unsupported component mapping")
            total = D(0)
            for r in m:
                vals = lookup.get(
                    (r["tag"], r["fact_start"], r["fact_end"], r["accession"]), set()
                )
                if len(vals) != 1:
                    raise ValueError("Missing/ambiguous SEC fact at cutoff")
                v = next(iter(vals))
                if abs(v - finite(r["reported_component_usd"])) > 500000:
                    raise ValueError("Component discrepancy")
                total += v * int(r["sign"])
            # independent displayed quarter values, rounded to USD millions
            if abs(total - finite(unique("reported_quarter_usd", m))) > 500000:
                raise ValueError("Quarter discrepancy")
            result[metric] = total
        if result["sales"] <= 0 or result["cost"] < 0:
            raise ValueError("Invalid sales/cost")
        adj = adjustments.get((year, q))
        if adj is None:
            raise ValueError(
                "Each quarter requires explicit reviewed adjustment (zero allowed)"
            )
        if (
            date.fromisoformat(adj["available_date"]) > date.fromisoformat(cutoff)
            or not adj["source_url"]
            or not adj["reason"]
        ):
            raise ValueError("Adjustment unavailable or unreviewed")
        out.append(
            dict(
                fiscal_year=year,
                quarter=q,
                period_start=start,
                period_end=end,
                definition=definition,
                sales_usd=result["sales"],
                cost_usd=result["cost"],
                operating_usd=result["operating"],
                gross_profit_effect_usd=finite(adj["gross_profit_effect_usd"]),
                cutoff=cutoff,
            )
        )
    if set(adjustments) != set(groups):
        raise ValueError("Adjustment quarters do not match review")
    if len({r["definition"] for r in out}) != 1:
        raise ValueError("Mixed metric definitions")
    seq = [r["fiscal_year"] * 4 + r["quarter"] for r in out]
    if any(b - a != 1 for a, b in zip(seq, seq[1:])):
        raise ValueError("Missing fiscal quarter")
    if any(
        date.fromisoformat(b["period_start"])
        != date.fromisoformat(a["period_end"]) + timedelta(days=1)
        for a, b in zip(out, out[1:])
    ):
        raise ValueError("Nonconsecutive quarter dates")
    return out


def read(path):
    with open(path, newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def write(path, rows):
    if not rows:
        raise ValueError("No rows")
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("facts")
    p.add_argument("--review")
    p.add_argument("--adjustments")
    p.add_argument("--cutoff")
    p.add_argument("--out", required=True)
    p.add_argument("--inject", action="store_true")
    a = p.parse_args()
    f = list(candidates(json.loads(Path(a.facts).read_text())))
    if not a.review:
        write(a.out, f)
        return
    date.fromisoformat(a.cutoff)
    rows = read(a.review)
    ads = read(a.adjustments)
    adj = {(int(r["fiscal_year"]), int(r["quarter"])): r for r in ads}
    if len(adj) != len(ads):
        raise ValueError("Duplicate adjustments")
    if a.inject:
        rows[0]["reported_quarter_usd"] = str(
            D(rows[0]["reported_quarter_usd"]) + 5000000
        )
    out = Path(a.out)
    if out.exists() or out.with_suffix(out.suffix + ".approval.json").exists():
        raise FileExistsError("Use a new candidate output path")
    approved = reconcile(rows, f, adj, a.cutoff)
    write(out, approved)
    digest = lambda path: hashlib.sha256(Path(path).read_bytes()).hexdigest()
    manifest = {
        "approved_csv_sha256": digest(out),
        "source_sha256": digest(a.facts),
        "review_sha256": digest(a.review),
        "adjustments_sha256": digest(a.adjustments),
        "cutoff": a.cutoff,
        "rows": len(approved),
    }
    control_file = Path(a.review).parent / "quarter_controls.csv"
    if control_file.exists():
        manifest["quarter_controls_sha256"] = digest(control_file)
    out.with_suffix(out.suffix + ".approval.json").write_text(
        json.dumps(manifest, indent=2)
    )


if __name__ == "__main__":
    main()
