"""Check the archived planning package against a completed dbt build."""

import argparse
import csv
import os
from collections import defaultdict
from decimal import Decimal
from pathlib import Path
from xml.etree import ElementTree
from zipfile import ZipFile

import psycopg
from psycopg import sql
from psycopg.rows import dict_row

ROOT = Path(__file__).resolve().parents[1]


def require(condition, message):
    if not condition:
        raise ValueError(message)


def export(name):
    with (ROOT / "data/exports" / name).open(newline="") as file:
        return list(csv.DictReader(file))


def compare(rows, filename, keys):
    expected = export(filename)

    def key(row):
        return tuple(str(row[k]) for k in keys)

    index = {key(row): row for row in rows}
    require(
        len(index) == len(rows) == len(expected),
        f"{filename} row count or duplicate key",
    )
    for ref in expected:
        row = index.pop(key(ref))
        for field, value in ref.items():
            actual = row[field]
            if isinstance(actual, Decimal):
                matches = Decimal(value) == actual
            else:
                matches = value == ("" if actual is None else str(actual))
            require(
                matches, f"{filename} {key(ref)} {field}: {actual} differs from {value}"
            )
    print(f"{filename} matched {len(rows)} rows across {len(expected[0])} fields")


def check_target(db):
    rows = db.execute("select * from finance_review").fetchall()
    compare(rows, "target_eight_quarters.csv", ["fiscal_quarter_key"])
    components = export("target_review.csv")
    require(
        len(components) == 30 and len({r["accession"] for r in components}) == 5,
        "Unexpected filing coverage",
    )
    totals = defaultdict(Decimal)
    signs = defaultdict(list)
    for item in components:
        key = (int(item["fiscal_year"]), int(item["quarter"]), item["metric"])
        sign = int(item["sign"])
        signs[key].append(sign)
        totals[key] += sign * Decimal(item["reported_component_usd"])
    for row in rows:
        for metric in ("sales", "cost", "operating"):
            key = row["fiscal_year"], row["quarter"], metric
            expected = [-1, 1] if row["quarter"] == 4 else [1]
            require(
                sorted(signs[key]) == expected and totals[key] == row[metric + "_usd"],
                f"Filing components disagree for {key}",
            )

    q3 = next(r for r in rows if (r["fiscal_year"], r["quarter"]) == (2026, 3))
    bps = q3["ex_current_adjustment_yoy_bps"]
    with ZipFile(ROOT / "docs/reports/Margin_Planning.xlsx") as book:
        sheet = ElementTree.fromstring(book.read("xl/worksheets/sheet1.xml"))
    for column, share in zip("BCD", map(Decimal, ("0", "0.5", "1"))):

        def value(number):
            return Decimal(sheet.findtext(f".//{{*}}c[@r='{column}{number}']/{{*}}v"))

        require(
            value(2) == 10**9 and value(5) == share,
            f"Check scenario inputs in {column}",
        )
        impact = value(2) * bps * share / 10000
        require(
            abs(value(8) - impact) < Decimal("0.01"), f"Check workbook cell {column}8"
        )
        print(f"{share:.0%} persistence: ${impact:,.2f} gross profit per $1B of sales")


def check_hospital(db):
    rows = db.execute("""
        select * from fct_hospital_cost_bridge where facility='4' and prior_year=2016
    """).fetchall()
    compare(rows, "albany_memorial_bridge.csv", ["drg", "severity"])
    groups = db.execute("""
        select (item->>'year')::int as year, count(*) as groups,
               sum((item->>'discharges')::int) as cases,
               sum((item->>'mean_cost')::numeric * (item->>'discharges')::int) as cost,
               sum((item->>'mean_charge')::numeric * (item->>'discharges')::int) as charges,
               count(item->>'mean_charge') as charged_groups
        from published.hospital_releases r join raw.sparcs_batches b using (batch_id)
        cross join lateral jsonb_array_elements(b.payload) item
        where r.facility='4' and r.prior_year=2016
        group by 1 order by 1
    """).fetchall()
    require([g["year"] for g in groups] == [2016, 2017], "Missing hospital period")
    for period, group in zip(("prior", "current"), groups):
        require(
            group["charged_groups"] == group["groups"] and group["charges"] > 0,
            "Incomplete charge data",
        )
        for field in ("cost", "cases"):
            require(
                sum(row[f"{period}_{field}"] for row in rows) == group[field],
                f"{period} {field} differs from SPARCS",
            )
        ratio = group["cost"] / group["charges"]
        print(
            f"{group['year']} {group['groups']} groups, {group['cases']} discharges, cost/charge {ratio:.2%}"
        )
    added = sum(r["coverage"] for r in rows if r["prior_cases"] == 0)
    removed = sum(r["coverage"] for r in rows if r["current_cases"] == 0)
    print(
        f"Entering ${added:,.2f}, exiting ${removed:,.2f}, gross ${added - removed:,.2f}, net ${added + removed:,.2f}"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--schema", choices=["dbt_ci", "dbt_demo"], default="dbt_demo")
    args = parser.parse_args()
    with psycopg.connect(os.environ["DATABASE_URL"], row_factory=dict_row) as db:
        db.execute("set transaction isolation level repeatable read, read only")
        db.execute(
            sql.SQL("set local search_path to {}").format(sql.Identifier(args.schema))
        )
        check_target(db)
        check_hospital(db)
