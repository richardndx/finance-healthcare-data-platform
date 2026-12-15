"""Validate and atomically publish one Target release in PostgreSQL."""

import argparse
import csv
import hashlib
import json
import os
from pathlib import Path

import psycopg
from dotenv import load_dotenv
from psycopg import sql

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")


def copy(cur, table, paths):
    cur.execute(
        sql.SQL("TRUNCATE {}.{}").format(sql.Identifier("work"), sql.Identifier(table))
    )
    expected = [
        c.name
        for c in cur.execute(
            sql.SQL("SELECT * FROM work.{} LIMIT 0").format(sql.Identifier(table))
        ).description
    ]
    n = 0
    for path in paths:
        with open(path, newline="", encoding="utf-8-sig") as f:
            reader = csv.reader(f)
            header = next(reader)
            if header != expected:
                raise ValueError(f"CSV header mismatch: {path}; expected {expected}")
            with cur.copy(
                sql.SQL("COPY work.{} ({}) FROM STDIN").format(
                    sql.Identifier(table),
                    sql.SQL(",").join(map(sql.Identifier, header)),
                )
            ) as cp:
                for row in reader:
                    if len(row) != len(header):
                        raise ValueError("Malformed CSV row")
                    cp.write_row([v if v != "" else None for v in row])
                    n += 1
    if not n:
        raise ValueError("Empty candidate")
    return n


def main():
    p = argparse.ArgumentParser()
    p.add_argument("project", choices=["target"])
    p.add_argument("files", nargs="+")
    p.add_argument("--inject", action="store_true")
    a = p.parse_args()
    # Single transaction, including replacement; exceptions roll everything back.
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        with conn.cursor() as c:
            c.execute("SELECT pg_advisory_xact_lock(771212)")
            c.execute((Path(__file__).with_name("target_schema.sql")).read_text())
            if len(a.files) != 1:
                raise ValueError("Use one complete reviewed Target candidate")
            path = Path(a.files[0])
            approval = json.loads(
                path.with_suffix(path.suffix + ".approval.json").read_text()
            )
            if (
                hashlib.sha256(path.read_bytes()).hexdigest()
                != approval["approved_csv_sha256"]
            ):
                raise ValueError("Approved CSV hash mismatch")
            run = hashlib.sha256(
                json.dumps(approval, sort_keys=True).encode()
            ).hexdigest()
            c.execute(
                "CREATE TABLE IF NOT EXISTS audit.target_versions (release_id text primary key, manifest jsonb not null, metrics jsonb not null)"
            )
            current = c.execute(
                "SELECT to_regclass('published.target_metrics')"
            ).fetchone()[0]
            if (
                current
                and not a.inject
                and c.execute(
                    "SELECT DISTINCT release_id FROM published.target_metrics"
                ).fetchall()
                == [(run,)]
            ):
                print(json.dumps(dict(status="replay", release_id=run)))
                return
            n = copy(c, "target", a.files)
            if (
                current
                and c.execute(
                    "select exists(select from published.target_metrics where definition<>'demo') and exists(select from work.target where definition='demo')"
                ).fetchone()[0]
            ):
                raise ValueError("Use a separate database for synthetic Target demos")
            if n != approval["rows"]:
                raise ValueError("Approved row count mismatch")
            c.execute((Path(__file__).with_name("target_metrics.sql")).read_text())
            views = ["target_metrics"]
            bad = c.execute(
                "SELECT count(*) FROM work.target WHERE period_end<period_start OR cutoff<period_end"
            ).fetchone()[0]
            if bad:
                raise ValueError("Invalid target period/cutoff")
            for v in views:
                c.execute(
                    sql.SQL(
                        "CREATE TABLE IF NOT EXISTS published.{} AS SELECT *, NULL::text AS release_id FROM work.{} WITH NO DATA"
                    ).format(sql.Identifier(v), sql.Identifier(v))
                )
                c.execute(sql.SQL("DELETE FROM published.{}").format(sql.Identifier(v)))
                c.execute(
                    sql.SQL(
                        "INSERT INTO published.{} SELECT *, %s::text FROM work.{}"
                    ).format(sql.Identifier(v), sql.Identifier(v)),
                    (run,),
                )
            bad = c.execute(
                "SELECT count(*) FROM published.target_metrics WHERE abs(yoy_bps - adjustment_bps - ex_current_adjustment_yoy_bps) > 0.0001"
            ).fetchone()[0]
            if bad:
                raise ValueError("Margin bridge failed before promotion")
            c.execute(
                "INSERT INTO audit.target_versions SELECT %s,%s::jsonb,jsonb_agg(to_jsonb(m) ORDER BY seq) FROM work.target_metrics m ON CONFLICT DO NOTHING",
                (run, json.dumps(approval)),
            )
            if a.inject:
                raise ValueError(
                    "Synthetic failure after candidate inserts; transaction must roll back"
                )
            c.execute(
                "INSERT INTO audit.release_log(release_id,project,row_count) VALUES (%s,%s,%s) ON CONFLICT DO NOTHING",
                (run, a.project, n),
            )
    print("Published", run, n)


if __name__ == "__main__":
    main()
