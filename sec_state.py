"""Transactional accession ledger for Target's recent submissions."""

import hashlib
import json
import sqlite3
from pathlib import Path


def snapshot(cache, data, suffix):
    digest = hashlib.sha256(data).hexdigest()
    path = cache / (digest + suffix)
    if not path.exists():
        import tempfile

        with tempfile.NamedTemporaryFile(dir=cache, delete=False) as handle:
            handle.write(data)
            temp = Path(handle.name)
        temp.replace(path)
    return path


def companyfacts(cache, filings, cutoff, get_blob, tags):
    cache.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(cache / "accessions.sqlite", timeout=120) as db:
        db.execute("begin immediate")
        db.execute(
            "create table if not exists sec_filings(acc text primary key, source_hash text not null)"
        )
        db.execute("create table if not exists facts(acc text,tag text,body text)")
        db.execute("create index if not exists facts_by_accession on facts(acc)")
        known = {r[0] for r in db.execute("select acc from sec_filings")}
        pending = set(filings) - known
        if pending:
            blob = get_blob()
            archive = snapshot(cache, blob, ".json")
            parsed = json.loads(blob)["facts"]["us-gaap"]
            found = set()
            for tag in tags:
                for fact in parsed.get(tag, {}).get("units", {}).get("USD", []):
                    if fact.get("accn") in pending and fact.get("start"):
                        found.add(fact["accn"])
                        db.execute(
                            "insert into facts values(?,?,?)",
                            (fact["accn"], tag, json.dumps(fact, sort_keys=True)),
                        )
            db.executemany(
                "insert into sec_filings values(?,?)",
                [(a, archive.stem) for a in found],
            )
        result = {}
        for acc, tag, body in db.execute(
            "select acc,tag,body from facts order by acc,tag,body"
        ):
            if acc in filings:
                fact = json.loads(body)
                if fact["filed"] <= cutoff:
                    result.setdefault(tag, {"units": {"USD": []}})["units"][
                        "USD"
                    ].append(fact)
        return {"facts": {"us-gaap": result}}
