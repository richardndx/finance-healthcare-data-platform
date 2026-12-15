"""Fetch Socrata records and preserve SEC filing provenance."""

import os
import re
import time
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal

import requests
from lxml import etree
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

SEC = "https://data.sec.gov"
CIK = "0000027419"
SODA = "https://health.data.ny.gov/resource/7dtz-qxmr.json"
TAGS = {
    "sales": (
        "RevenueFromContractWithCustomerExcludingAssessedTax",
        "Revenues",
        "SalesRevenueNet",
    ),
    "cost": ("CostOfRevenue", "CostOfGoodsAndServicesSold", "CostOfGoodsSold"),
    "operating": ("OperatingIncomeLoss",),
}


def client():
    session = requests.Session()
    retry = Retry(
        total=4,
        backoff_factor=1,
        status_forcelist=(429, 500, 502, 503, 504),
        allowed_methods={"GET"},
        respect_retry_after_header=True,
    )
    session.mount("https://", HTTPAdapter(max_retries=retry))
    return session


def fetch(session, url, **kwargs):
    response = session.get(url, timeout=(10, 90), **kwargs)
    response.raise_for_status()
    return response


def sparcs(session, facility, year, limit=1000):
    if not re.fullmatch(r"[0-9]+", facility) or not 2009 <= year <= 2100:
        raise ValueError("Use a numeric facility identifier and discharge year")
    params = {
        "$where": f"pfi={facility} AND year={year}",
        "$order": ":id",
        "$limit": limit,
    }
    headers = (
        {"X-App-Token": os.environ["SODA_TOKEN"]} if os.getenv("SODA_TOKEN") else {}
    )
    rows = []
    while True:
        params["$offset"] = len(rows)
        page = fetch(session, SODA, params=params, headers=headers).json()
        if not isinstance(page, list):
            raise ValueError("Invalid Socrata response")
        rows.extend(page)
        if len(page) < limit:
            break
    if not rows:
        raise ValueError(f"No discharges returned for {facility} in {year}")
    return rows


def filing_controls(html):
    """Extract visible inline facts from statement tables, excluding segmented contexts."""
    root = etree.fromstring(
        html, etree.XMLParser(recover=True, no_network=True, resolve_entities=False)
    )
    contexts, units, controls = {}, set(), defaultdict(set)
    for ctx in root.xpath("//*[local-name()='context']"):
        if ctx.xpath(".//*[local-name()='segment' or local-name()='scenario']"):
            continue
        start = ctx.xpath(".//*[local-name()='startDate']/text()")
        end = ctx.xpath(".//*[local-name()='endDate']/text()")
        if start and end:
            contexts[ctx.get("id")] = (start[0], end[0])
    for unit in root.xpath("//*[local-name()='unit']"):
        if unit.xpath(".//*[local-name()='measure']/text()") in (
            ["iso4217:USD"],
            ["USD"],
        ):
            units.add(unit.get("id"))
    for node in root.xpath("//*[local-name()='table']//*[local-name()='nonFraction']"):
        name = node.get("name", "")
        period = contexts.get(node.get("contextRef"))
        if (
            not period
            or node.get("unitRef") not in units
            or not name.startswith("us-gaap:")
        ):
            continue
        value = "".join(node.itertext()).strip().replace(",", "")
        if value in {"–", "—", "-"}:
            value = "0"
        if re.fullmatch(r"\d+(?:\.\d+)?", value):
            amount = Decimal(value).scaleb(int(node.get("scale", 0)))
            controls[(name.split(":")[1], *period)].add(
                -amount if node.get("sign") == "-" else amount
            )
    return controls


def index_facts(payload, cutoff, filings):
    """Group eligible SEC facts once per release, retaining amendments for comparison."""
    gaap = payload["facts"]["us-gaap"]
    index = {}
    for metric, tags in TAGS.items():
        spans = defaultdict(list)
        for tag in tags:
            for fact in gaap.get(tag, {}).get("units", {}).get("USD", []):
                if (
                    fact.get("accn") in filings
                    and fact.get("start")
                    and fact["filed"] <= cutoff
                ):
                    spans[fact["start"], fact["end"]].append(dict(fact, tag=tag))
        index[metric] = dict(spans)
    return index


def select_components(index, metric, start, end, quarter):
    """Prefer a direct quarter. Otherwise require exact FY and fiscal-start-matched 9M."""
    by_span = index[metric]

    def choose(span):
        candidates = by_span[span]
        newest = max(x["filed"] for x in candidates)
        latest = [x for x in candidates if x["filed"] == newest]
        if len({Decimal(str(x["val"])) for x in latest}) != 1:
            raise ValueError(f"Conflicting {metric} tags or amendments for {span}")
        return latest[0]

    if (start, end) in by_span:
        return [(1, choose((start, end)))]
    nine_end = (date.fromisoformat(start) - timedelta(days=1)).isoformat()
    pairs = [
        (s, e)
        for s, e in by_span
        if e == end
        and (s, nine_end) in by_span
        and 350 <= (date.fromisoformat(e) - date.fromisoformat(s)).days <= 375
    ]
    if quarter != 4 or len(pairs) != 1:
        raise ValueError(f"Missing or ambiguous {metric} period ending {end}")
    annual, nine = choose(pairs[0]), choose((pairs[0][0], nine_end))
    if annual["tag"] != nine["tag"]:
        raise ValueError(f"Review Q4 tag change for {metric}")
    return [(1, annual), (-1, nine)]


def sec_draft(controls_csv, cutoff, directory, snapshot=None):
    """Quarter controls come from a separate statement/earnings release in USD."""
    import json
    from pathlib import Path

    import target

    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=False)
    session = client()
    if snapshot is None:
        agent = os.environ["SEC_USER_AGENT"]
        if "@" not in agent or "example.com" in agent:
            raise ValueError("Set a real SEC_USER_AGENT contact in your environment")
        session.headers.update({"User-Agent": agent})

    def obtain(url, name):
        if snapshot:
            import gzip

            return gzip.decompress((snapshot / (name + ".gz")).read_bytes())
        time.sleep(0.25)
        return fetch(session, url).content

    def download(url, name):
        data = obtain(url, name)
        (directory / name).write_bytes(data)
        return data

    from ingestion.archive import archive
    from ingestion.sec_state import companyfacts

    index = json.loads(download(f"{SEC}/submissions/CIK{CIK}.json", "submissions.json"))
    recent = index["filings"]["recent"]
    filings = {
        a: doc
        for a, doc, form, filed in zip(
            recent["accessionNumber"],
            recent["primaryDocument"],
            recent["form"],
            recent["filingDate"],
        )
        if filed <= cutoff and form in {"10-Q", "10-K", "10-Q/A", "10-K/A"}
    }
    ledger = Path(os.getenv("SEC_CACHE", "raw/sec"))

    def facts_blob():
        data = obtain(f"{SEC}/api/xbrl/companyfacts/CIK{CIK}.json", "companyfacts.json")
        archive("sec/companyfacts", data, "json", cutoff)
        return data

    source = companyfacts(
        directory / "snapshot_index" if snapshot else ledger,
        filings,
        cutoff,
        facts_blob,
        {tag for tags in TAGS.values() for tag in tags},
    )
    (directory / "facts.json").write_text(json.dumps(source, sort_keys=True))
    fact_index = index_facts(source, cutoff, filings)
    cache, review = {}, []
    for period in target.read(controls_csv):
        year, q = int(period["fiscal_year"]), int(period["quarter"])
        if fiscal_window(year, q) != (period["period_start"], period["period_end"]):
            raise ValueError(f"Fiscal calendar mismatch for FY{year} Q{q}")
        if date.fromisoformat(period["control_available_date"]) < date.fromisoformat(
            period["period_end"]
        ):
            raise ValueError("Quarter control predates period end")
        if (
            not period["control_url"].startswith("https://")
            or period["control_available_date"] > cutoff
        ):
            raise ValueError("Missing source or quarter control unavailable at cutoff")
        for metric in TAGS:
            parts = select_components(
                fact_index,
                metric,
                period["period_start"],
                period["period_end"],
                q,
            )
            for sign, x in parts:
                acc = x["accn"]
                url = f"https://www.sec.gov/Archives/edgar/data/{int(CIK)}/{acc.replace('-', '')}/{filings[acc]}"
                if acc not in cache:
                    cache[acc] = filing_controls(download(url, acc + ".html"))
                amounts = cache[acc].get((x["tag"], x["start"], x["end"]), set())
                if len(amounts) != 1:
                    raise ValueError(
                        f"Missing or ambiguous inline filing control: {acc} {metric}"
                    )
                review.append(
                    {
                        **{
                            k: period[k]
                            for k in (
                                "fiscal_year",
                                "quarter",
                                "period_start",
                                "period_end",
                            )
                        },
                        "metric": metric,
                        "tag": x["tag"],
                        "fact_start": x["start"],
                        "fact_end": x["end"],
                        "accession": acc,
                        "sign": str(sign),
                        "reported_component_usd": str(next(iter(amounts))),
                        "reported_quarter_usd": period[metric],
                        "source_url": url,
                        "definition": "consolidated_us_gaap",
                    }
                )
    target.write(directory / "review.csv", review)
    (directory / "quarter_controls.csv").write_bytes(Path(controls_csv).read_bytes())


def fiscal_window(year, quarter):
    if quarter not in (1, 2, 3, 4):
        raise ValueError("Quarter must be 1 through 4")

    def closing(calendar_year):
        anchor = date(calendar_year, 1, 31)
        return anchor + timedelta(days=(5 - anchor.weekday() + 3) % 7 - 3)

    start = closing(year) + timedelta(days=1 + 91 * (quarter - 1))
    end = closing(year + 1) if quarter == 4 else start + timedelta(days=90)
    return start.isoformat(), end.isoformat()


def sparcs_revision(session):
    metadata = fetch(session, "https://health.data.ny.gov/api/views/7dtz-qxmr").json()
    return metadata["rowsUpdatedAt"]
