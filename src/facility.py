"""Validate SPARCS rows and reconcile SQL and Python cost bridges before publication."""

import hashlib
import json
import os
import uuid
from collections import Counter
from decimal import Decimal
from pathlib import Path

from jinja2 import Environment, StrictUndefined

import psycopg
from psycopg.types.json import Jsonb
from pydantic import BaseModel, Field, ValidationError

from hospital import bridge

ROOT = Path(__file__).resolve().parents[1]


class Group(BaseModel):
    year: int = Field(ge=2009, le=2100)
    pfi: str = Field(pattern=r"^[0-9]+$")
    apr_drg_code: str = Field(pattern=r"^[0-9]{1,3}$")
    apr_severity_of_illness_code: int = Field(ge=1, le=4)
    discharges: int = Field(gt=0)
    mean_cost: Decimal = Field(ge=0, allow_inf_nan=False)
    facility_name: str | None = None
    apr_drg_description: str | None = None


def classify(rows, facility, year):
    good, bad = {}, {}
    for i, row in enumerate(rows, 1):
        try:
            g = Group.model_validate(row)
            if g.pfi != facility or g.year not in (year, year + 1):
                raise ValueError("Outside requested facility or period")
            good[i] = g
        except (ValueError, ValidationError) as exc:
            bad[i] = str(exc)

    def key(g):
        return g.year, g.apr_drg_code.zfill(3), g.apr_severity_of_illness_code

    counts = Counter(key(g) for g in good.values())
    for i, g in list(good.items()):
        if counts[key(g)] > 1:
            bad[i] = "Duplicate normalized group"
            del good[i]
    return good, bad


def canonical(rows):
    return sorted(
        rows, key=lambda r: json.dumps(r, sort_keys=True, separators=(",", ":"))
    )


def check_bridge(conn, batch, groups, year):
    periods = [{}, {}]
    for g in groups:
        periods[g.year - year][
            g.apr_drg_code.zfill(3), str(g.apr_severity_of_illness_code)
        ] = g.discharges, g.mean_cost
    expected = {(r["drg"], r["severity"]): r for r in bridge(*periods)}
    fields = [
        "prior_cases",
        "current_cases",
        "prior_cost",
        "current_cost",
        "volume",
        "mix",
        "unit_cost",
        "coverage",
        "change",
    ]
    result = conn.execute(
        "select drg,severity,prior_cases,current_cases,prior_cost,current_cost,volume,mix,unit_cost,coverage,change from curated.hospital_bridge where batch_id=%s",
        (batch,),
    ).fetchall()
    if len(result) != len(expected):
        raise ValueError("SQL/Python bridge key count mismatch")
    for drg, severity, *values in result:
        row = expected.pop((drg, str(severity)))
        for field, value in zip(fields, values):
            ref = row["entering_exiting" if field == "coverage" else field]
            if value is None or abs(value - ref) > Decimal(".0001"):
                raise ValueError(f"Bridge mismatch for {drg}/{severity}/{field}")


def ingest(rows, facility, year, inject=False):
    rows = canonical(rows)
    payload = json.dumps([facility, year, rows], sort_keys=True, separators=(",", ":"))
    batch = hashlib.sha256(payload.encode()).hexdigest()
    run = uuid.uuid4()
    good, bad = classify(rows, facility, year)
    with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True) as conn:
        with conn.transaction():
            conn.execute("select pg_advisory_xact_lock(445091)")
            if not conn.execute(
                "select to_regclass('audit.hospital_schema_v1')"
            ).fetchone()[0]:
                for filename in ("schema.sql", "bridge.sql"):
                    ddl = (ROOT / "sql/hospital" / filename).read_text()
                    if filename == "bridge.sql":
                        macro = (ROOT / "dbt/macros/bridge_query.sql").read_text()
                        ddl = (
                            Environment(undefined=StrictUndefined)
                            .from_string(macro + ddl)
                            .render()
                        )
                    conn.execute(ddl)
                conn.execute(
                    "create table audit.hospital_schema_v1(installed_at timestamptz default now())"
                )
                conn.execute("insert into audit.hospital_schema_v1 default values")
            conn.execute(
                "insert into audit.hospital_runs(run_id,status,batch_id,row_count,rejected_count) values (%s,'started',%s,%s,%s)",
                (run, batch, len(rows), len(bad)),
            )
        try:
            with conn.transaction():
                conn.execute("select pg_advisory_xact_lock(445091)")
                inserted = conn.execute(
                    "insert into raw.sparcs_batches(batch_id,facility,prior_year,payload) values(%s,%s,%s,%s) on conflict do nothing returning batch_id",
                    (batch, facility, year, Jsonb(rows)),
                ).fetchone()
                if inserted:
                    with conn.cursor() as cur:
                        cur.executemany(
                            "insert into curated.sparcs_groups values(%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                            [
                                (
                                    batch,
                                    facility,
                                    g.year,
                                    g.apr_drg_code.zfill(3),
                                    g.apr_severity_of_illness_code,
                                    g.discharges,
                                    g.mean_cost,
                                    g.facility_name,
                                    g.apr_drg_description,
                                )
                                for g in good.values()
                            ],
                        )
                        cur.executemany(
                            "insert into audit.quarantined_records values(%s,%s,%s,%s)",
                            [(batch, i, run, msg) for i, msg in bad.items()],
                        )
            with conn.transaction():
                conn.execute("select pg_advisory_xact_lock(445091)")
                if bad or not good:
                    status = "held"
                else:
                    check_bridge(conn, batch, good.values(), year)
                    current = conn.execute(
                        "select batch_id from published.hospital_releases where facility=%s and prior_year=%s",
                        (facility, year),
                    ).fetchone()
                    if current == (batch,):
                        status = "replay"
                    else:
                        conn.execute(
                            "insert into published.hospital_releases values(%s,%s,%s,now()) on conflict(facility,prior_year) do update set batch_id=excluded.batch_id,published_at=now()",
                            (facility, year, batch),
                        )
                        status = "published"
                    if inject:
                        raise RuntimeError("Injected promotion failure")
                conn.execute(
                    "update audit.hospital_runs set status=%s,finished_at=now() where run_id=%s",
                    (status, run),
                )
        except Exception as exc:
            conn.execute(
                "update audit.hospital_runs set status='failed',detail=%s,finished_at=now() where run_id=%s",
                (str(exc), run),
            )
            raise
    print(
        json.dumps(
            dict(
                run_id=str(run),
                batch_id=batch,
                status=status,
                rows=len(rows),
                quarantined=len(bad),
            )
        )
    )
    return status
